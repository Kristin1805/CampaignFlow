import logging
from contextlib import contextmanager

from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework.exceptions import NotFound

from campaignflow.documents import constants as C
from campaignflow.documents.changes import DocumentChangeEngine, _equal
from campaignflow.documents.enums import DocumentVersionOperationType as Operation, DocumentVersionStorageType as Storage
from campaignflow.documents.exceptions import DocumentVersionConflict, DocumentVersionIntegrityError, DocumentVersionLimitExceeded, DocumentVersionUnsupportedSchema
from campaignflow.documents.models import DocumentVersion, DocumentVersionChange
from campaignflow.documents.selectors import DocumentSelector, DocumentVersionSelector
from campaignflow.documents.snapshots import DocumentSnapshotService
from campaignflow.documents.validators import DocumentVersionValidator, validate_json_size
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.clients.selectors import ClientSelector
from campaignflow.organization.selectors import WorkspaceSelector


logger = logging.getLogger(__name__)


class DocumentVersionService:
    """Internal service: callers must authorize the user before invoking mutations or reads."""

    @staticmethod
    def lock_document(*, workspace, document_id):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError('Version writes require an atomic transaction.')
        # Also protect direct versioning calls, not just DocumentService.
        # All callers that already hold these locks may reacquire them.
        if WorkspaceSelector.get_for_update(workspace_id=workspace.pk) is None:
            raise NotFound('Workspace not found.')
        from campaignflow.documents.models import Document
        scope = Document.objects.filter(
            pk=document_id, campaign__workspace_id=workspace.pk,
        ).values('campaign_id', 'campaign__client_id').first()
        if scope is None:
            raise NotFound('Document not found.')
        client_id = scope['campaign__client_id']
        if client_id is not None:
            if ClientSelector.get_for_update(
                workspace=workspace, client_id=client_id,
            ) is None:
                raise NotFound('Document not found.')
        campaign = CampaignSelector.get_for_update(
            workspace=workspace, campaign_id=scope['campaign_id'],
        )
        if campaign is None or campaign.client_id != client_id:
            raise NotFound('Document not found.')
        document = DocumentSelector.get_by_id(
            workspace=workspace, document_id=document_id,
            include_archived=True, lock=True,
        )
        if document is None or document.campaign_id != campaign.pk:
            raise NotFound('Document not found.')
        document.campaign = campaign
        return document

    @staticmethod
    def check_expected(*, document, expected_revision=None, expected_version=None):
        if (expected_revision is not None and document.revision != expected_revision) or (expected_version is not None and document.latest_version != expected_version):
            raise DocumentVersionConflict(document=document, expected_revision=expected_revision, expected_version=expected_version)

    @staticmethod
    def check_schema(version):
        if version.schema_version not in C.DOCUMENT_HISTORY_SUPPORTED_SCHEMA_VERSIONS:
            raise DocumentVersionUnsupportedSchema(schema_version=version.schema_version, supported_versions=C.DOCUMENT_HISTORY_SUPPORTED_SCHEMA_VERSIONS, document_id=version.document_id, version_id=version.id)

    @classmethod
    def check_head(cls, *, workspace, document):
        head = DocumentVersionSelector.get_latest_version(workspace=workspace, document_id=document.id)
        if (head.version_number if head else 0) != document.latest_version or (head and head.document_revision > document.revision):
            raise DocumentVersionIntegrityError(document_id=document.id)
        return head

    @classmethod
    def is_approval_version_current(cls, *, workspace, document, version_id):
        """Check immutable version lineage, without loading historical payloads.

        Only explicitly non-material operations may follow a submitted version.
        Unknown operations fail closed. Call under the target lock for decisions.
        """
        if (document.campaign.workspace_id != workspace.pk
                or document.is_archived or document.campaign.is_archived
                or (document.campaign.client_id is not None
                    and (document.campaign.client.workspace_id != workspace.pk
                         or document.campaign.client.is_archived)) or not version_id):
            return False
        versions = DocumentVersionSelector.get_base_queryset(
            workspace=workspace, document_id=document.pk,
        )
        submitted = versions.filter(pk=version_id).first()
        head = cls.check_head(workspace=workspace, document=document)
        if (submitted is None or head is None
                or head.document_revision != document.revision
                or submitted.version_number > head.version_number):
            return False
        cls.check_schema(submitted)
        cls.check_schema(head)
        expected = submitted.version_number + 1
        revision = submitted.document_revision
        for number, operation, change_count, current_revision, schema in (
            versions.filter(version_number__gt=submitted.version_number,
                            version_number__lte=head.version_number)
            .order_by('version_number')
            .values_list('version_number', 'operation_type', 'change_count',
                         'document_revision', 'schema_version').iterator(chunk_size=500)
        ):
            if (number != expected or current_revision < revision
                    or schema not in C.DOCUMENT_HISTORY_SUPPORTED_SCHEMA_VERSIONS
                    or operation != Operation.CHECKPOINT or change_count != 0
                    or current_revision != revision):
                return False
            expected += 1
            revision = current_revision
        return expected == head.version_number + 1

    @staticmethod
    def is_approval_material_version(*, version):
        """Conservative policy until metadata change entities are verified."""
        return not (version.operation_type == Operation.CHECKPOINT
                    and version.change_count == 0)

    @staticmethod
    def serialize_change(change):
        result = {field: getattr(change, field) for field in C.DOCUMENT_VERSION_CHANGE_FIELDS}
        for field in ('table_id', 'row_id'):
            result[field] = str(result[field]) if result[field] is not None else None
        return result

    @classmethod
    def reconstruct(cls, *, workspace, document_id, version_id, include_archived_campaign=False):
        # Explicit opt-in for authorized historical approval reads only.
        target = DocumentVersionSelector.get_version(
            workspace=workspace, document_id=document_id, version_id=version_id,
            include_archived_campaign=include_archived_campaign,
        )
        cls.check_schema(target)
        base = DocumentVersionSelector.get_nearest_snapshot(
            workspace=workspace, document_id=document_id, version_number=target.version_number,
            include_archived_campaign=include_archived_campaign,
        )
        if base is None or target.version_number - base.version_number > C.DOCUMENT_VERSION_MAX_DELTA_CHAIN:
            raise DocumentVersionIntegrityError(document_id=document_id, version_id=version_id)
        cls.check_schema(base)
        state = DocumentSnapshotService.load(
            workspace=workspace, document_id=document_id, version_id=base.id,
            include_archived_campaign=include_archived_campaign,
        )
        scope = dict(
            workspace=workspace, document_id=document_id,
            after_version=base.version_number, through_version=target.version_number,
            include_archived_campaign=include_archived_campaign,
        )
        expected, total_bytes, total_changes = base.version_number + 1, 0, 0
        for version in DocumentVersionSelector.get_replay_versions(**scope).iterator(chunk_size=100):
            cls.check_schema(version)
            if version.version_number != expected or version.storage_type != Storage.DELTA or version.schema_version != base.schema_version or not 1 <= version.change_count <= C.MAX_DOCUMENT_VERSION_DELTA_CHANGES:
                raise DocumentVersionIntegrityError(document_id=document_id, version_id=version.id)
            changes = []
            for record in DocumentVersionSelector.get_changes(
                workspace=workspace, document_id=document_id, version_id=version.id,
                include_archived_campaign=include_archived_campaign,
            ).iterator(chunk_size=C.DOCUMENT_VERSION_CHANGE_BATCH_SIZE):
                change = cls.serialize_change(record)
                total_changes += 1
                try:
                    total_bytes += validate_json_size(change, C.MAX_DOCUMENT_VERSION_DELTA_BYTES, 'change') + 1
                except ValidationError as exc:
                    raise DocumentVersionIntegrityError(document_id=document_id, version_id=version.id) from exc
                if len(changes) >= version.change_count or total_changes > C.MAX_DOCUMENT_VERSION_REPLAY_CHANGES or total_bytes > C.MAX_DOCUMENT_VERSION_REPLAY_BYTES:
                    raise DocumentVersionIntegrityError(document_id=document_id, version_id=version.id)
                changes.append(change)
            if len(changes) != version.change_count:
                raise DocumentVersionIntegrityError(document_id=document_id, version_id=version.id)
            state = DocumentChangeEngine.apply(state=state, changes=changes)
            expected += 1
        if expected != target.version_number + 1:
            raise DocumentVersionIntegrityError(document_id=document_id, version_id=version_id)
        return state

    @classmethod
    def should_snapshot(cls, *, workspace, document, operation, changes):
        number = document.latest_version + 1
        if number == 1 or operation in C.DOCUMENT_VERSION_FORCE_SNAPSHOT_OPERATIONS or number % C.DOCUMENT_VERSION_SNAPSHOT_INTERVAL == 0:
            return True
        base = DocumentVersionSelector.get_nearest_snapshot(workspace=workspace, document_id=document.id, version_number=document.latest_version)
        if base is None:
            raise DocumentVersionIntegrityError(document_id=document.id)
        if number - base.version_number > C.DOCUMENT_VERSION_MAX_DELTA_CHAIN:
            return True
        total_bytes = sum(validate_json_size(change, C.MAX_DOCUMENT_VERSION_DELTA_BYTES, 'change') + 1 for change in changes)
        total_changes = len(changes)
        for record in DocumentVersionSelector.get_replay_changes(workspace=workspace, document_id=document.id, after_version=base.version_number, through_version=document.latest_version).iterator(chunk_size=C.DOCUMENT_VERSION_CHANGE_BATCH_SIZE):
            total_changes += 1
            total_bytes += validate_json_size(cls.serialize_change(record), C.MAX_DOCUMENT_VERSION_DELTA_BYTES, 'change') + 1
            if total_changes > C.MAX_DOCUMENT_VERSION_REPLAY_CHANGES or total_bytes > C.MAX_DOCUMENT_VERSION_REPLAY_BYTES:
                return True
        return total_changes > C.MAX_DOCUMENT_VERSION_REPLAY_CHANGES or total_bytes > C.MAX_DOCUMENT_VERSION_REPLAY_BYTES

    @classmethod
    def _persist(cls, *, workspace, document, operation, user, changes, state=None, force_snapshot=False, summary='', description='', restored_from=None, media_entries=None):
        # Private: document must have been locked by the enclosing mutation transaction.
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError('Version persistence requires an atomic transaction.')
        if operation not in Operation.values or not isinstance(summary, str) or not isinstance(description, str) or len(summary) > C.MAX_DOCUMENT_VERSION_SUMMARY_LENGTH or len(description) > C.MAX_DOCUMENT_VERSION_DESCRIPTION_LENGTH:
            raise ValidationError('Invalid version metadata.')
        previous_version = cls.check_head(workspace=workspace, document=document)
        if (operation == Operation.RESTORE_VERSION) != (restored_from is not None):
            raise ValidationError('Invalid restoration source.')
        if restored_from is not None and (restored_from.document_id != document.id or restored_from.version_number > document.latest_version):
            raise ValidationError('Invalid restoration source.')
        if changes:
            DocumentVersionValidator.validate_delta(changes)
        elif not force_snapshot and operation not in C.DOCUMENT_VERSION_ALLOW_EMPTY_CHANGE_OPERATIONS:
            return None
        snapshot = force_snapshot or not changes or cls.should_snapshot(
            workspace=workspace, document=document, operation=operation, changes=changes,
        )
        if snapshot and state is None:
            state = DocumentSnapshotService.capture(workspace=workspace, document=document)
        version = DocumentVersion.objects.create(document=document, version_number=document.latest_version + 1, document_revision=document.revision, storage_type=Storage.SNAPSHOT if snapshot else Storage.DELTA, operation_type=operation, summary=summary, description=description, change_count=len(changes), schema_version=C.DOCUMENT_HISTORY_SCHEMA_VERSION, created_by=user, restored_from=restored_from)
        if snapshot:
            DocumentSnapshotService.create(workspace=workspace, document=document, version=version, state=state)
        for start in range(0, len(changes), C.DOCUMENT_VERSION_CHANGE_BATCH_SIZE):
            batch = [DocumentVersionChange(version=version, **change) for change in changes[start:start + C.DOCUMENT_VERSION_CHANGE_BATCH_SIZE]]
            DocumentVersionChange.objects.bulk_create(batch, batch_size=C.DOCUMENT_VERSION_CHANGE_BATCH_SIZE)
        document.latest_version = version.version_number
        document.save(update_fields=['latest_version'])

        # CF-068: immutable attachment lineage follows document history.
        # Explicit media edits create a material revision; ordinary edits carry
        # exact versions forward; restoration copies the restored version's set.
        from campaignflow.media.document_history import record_document_media
        record_document_media(
            workspace=workspace, document=document, version=version,
            previous_version=previous_version, restored_from=restored_from,
            media_entries=media_entries, user=user,
        )

        # The immutable version is recorded before approval invalidation.
        # Run in the same transaction, including direct restore/version paths.
        if version.version_number > 1:
            from campaignflow.documents.approval_services import DocumentApprovalService
            if document.is_archived:
                DocumentApprovalService.handle_document_archived(
                    workspace=workspace, document=document, user=user,
                )
            else:
                DocumentApprovalService.handle_document_mutation(
                    workspace=workspace, document=document, user=user,
                )

        transaction.on_commit(lambda: logger.info('Document version committed', extra={'document_id': str(document.id), 'version_id': str(version.id), 'version_number': version.version_number, 'storage_type': str(version.storage_type)}))
        return version

    @classmethod
    def _initialize_locked(cls, *, workspace, document, user=None, operation=Operation.INITIALIZE):
        head = cls.check_head(workspace=workspace, document=document)
        if head is not None:
            return head
        return cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=[], force_snapshot=True)

    @classmethod
    @transaction.atomic
    def initialize(cls, *, workspace, document_id, user=None, operation=Operation.INITIALIZE):
        if operation not in {Operation.INITIALIZE, Operation.CREATE_DOCUMENT, Operation.GENERATE_DOCUMENT, Operation.DUPLICATE_DOCUMENT}:
            raise ValidationError('Invalid initial version operation.')
        document = cls.lock_document(workspace=workspace, document_id=document_id)
        return cls._initialize_locked(workspace=workspace, document=document, user=user, operation=operation)

    @classmethod
    @contextmanager
    def mutation(cls, *, workspace, document_id, user, operation, expected_revision=None, expected_version=None, summary='', description='', restored_from=None):
        """Full-state mutation path. Caller mutates yielded locked document inside this context."""
        with transaction.atomic():
            document = cls.lock_document(workspace=workspace, document_id=document_id)
            cls.check_expected(document=document, expected_revision=expected_revision, expected_version=expected_version)
            cls._initialize_locked(workspace=workspace, document=document)
            previous_revision = document.revision
            previous = DocumentSnapshotService.capture(workspace=workspace, document=document)
            yield document
            document.refresh_from_db()
            state = DocumentSnapshotService.capture(workspace=workspace, document=document)
            if _equal(previous, state):
                if operation == Operation.RESTORE_VERSION or document.revision != previous_revision:
                    cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=[], state=state, force_snapshot=True, summary=summary, description=description, restored_from=restored_from)
                return
            try:
                changes = DocumentChangeEngine.diff(document_id=document.id, previous=previous, new=state)
            except DocumentVersionLimitExceeded:
                cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=[], state=state, force_snapshot=True, summary=summary, description=description, restored_from=restored_from)
            else:
                cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=changes, state=state, summary=summary, description=description, restored_from=restored_from)

    @classmethod
    @contextmanager
    def targeted_mutation(cls, *, workspace, document_id, user, operation, build_changes, expected_revision=None, expected_version=None, summary=''):
        """Caller captures affected entities before/after yield; callback returns validated builder changes."""
        with transaction.atomic():
            document = cls.lock_document(workspace=workspace, document_id=document_id)
            cls.check_expected(document=document, expected_revision=expected_revision, expected_version=expected_version)
            cls._initialize_locked(workspace=workspace, document=document)
            previous_revision = document.revision
            yield document
            document.refresh_from_db()
            try:
                changes = build_changes()
            except DocumentVersionLimitExceeded:
                cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=[], force_snapshot=True, summary=summary)
            else:
                if changes:
                    cls._persist(workspace=workspace, document=document, operation=operation, user=user, changes=changes, summary=summary)
                elif document.revision != previous_revision:
                    cls._persist(
                        workspace=workspace, document=document, operation=operation,
                        user=user, changes=[], force_snapshot=True, summary=summary,
                    )

    @classmethod
    @transaction.atomic
    def checkpoint(cls, *, workspace, document_id, user, expected_revision=None, expected_version=None, summary='', description=''):
        document = cls.lock_document(workspace=workspace, document_id=document_id)
        cls.check_expected(document=document, expected_revision=expected_revision, expected_version=expected_version)
        if document.is_archived:
            raise ValidationError("Archived documents cannot receive checkpoints.")
        head = cls._initialize_locked(workspace=workspace, document=document)
        if head.document_revision != document.revision:
            raise DocumentVersionIntegrityError(document_id=document.id)
        # A non-material checkpoint must be a faithful copy of the head,
        # not a way to hide an unversioned change under an existing approval.
        state = DocumentSnapshotService.capture(workspace=workspace, document=document)
        previous = cls.reconstruct(
            workspace=workspace, document_id=document.id, version_id=head.pk,
        )
        if not _equal(previous, state):
            raise DocumentVersionIntegrityError(document_id=document.id, version_id=head.pk)
        return cls._persist(
            workspace=workspace, document=document, operation=Operation.CHECKPOINT,
            user=user, changes=[], state=state, force_snapshot=True,
            summary=summary, description=description,
        )
