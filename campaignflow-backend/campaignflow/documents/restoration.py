from copy import deepcopy
from datetime import date
from uuid import UUID

from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound

from campaignflow.documents import constants as C
from campaignflow.documents.changes import _equal
from campaignflow.documents.comparison import DocumentVersionComparisonService
from campaignflow.documents.enums import DocumentFieldType, DocumentVersionOperationType as Operation
from campaignflow.documents.exceptions import DocumentVersionRestoreValidationError, DocumentVersionRestoreConfirmationRequired, DocumentVersionRestoreConflict, DocumentVersionRestorePreviewRequired, DocumentVersionRestorePreviewInvalid, DocumentVersionRestorePreviewExpired, DocumentVersionLimitExceeded
from campaignflow.documents.formulas import TableFormulaEngine
from campaignflow.documents.models import DocumentTable, DocumentTableRow, DocumentTablePreference, DocumentTemplateVersion
from campaignflow.documents.permissions import DocumentPermission
from campaignflow.documents.selectors import DocumentSelector, DocumentReferenceSelector, DocumentVersionSelector
from campaignflow.documents.snapshots import DocumentSnapshotService
from campaignflow.documents.validators import DocumentVersionValidator, DocumentTableValidator, validate_json_size
from campaignflow.documents.versioning import DocumentVersionService


class DocumentVersionRestorationService:
    """Restore a complete historical state under the document write lock."""

    @staticmethod
    def authorize(*, workspace, document, user):
        membership = DocumentPermission.get_membership(workspace_id=workspace.id, user=user)
        DocumentPermission.require_management(membership=membership)
        DocumentPermission.require_edit(membership=membership, document=document)

    @staticmethod
    def token_data(*, workspace, document, version, user):
        return {'workspace_id': str(workspace.id), 'document_id': str(document.id), 'version_id': str(version.id), 'user_id': str(user.id), 'revision': document.revision, 'latest_version': document.latest_version}

    @classmethod
    def validate_token(cls, *, workspace, document, version, user, token, expected_revision, expected_version):
        scope = {'document_id': document.id, 'version_id': version.id}
        if not isinstance(token, str) or not token:
            raise DocumentVersionRestorePreviewRequired(**scope)
        if len(token) > 8192:
            raise DocumentVersionRestorePreviewInvalid(**scope)
        try:
            payload = signing.loads(token, salt=C.DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_SALT, max_age=C.DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_MAX_AGE)
        except signing.SignatureExpired as exc:
            raise DocumentVersionRestorePreviewExpired(**scope) from exc
        except (signing.BadSignature, ValueError, TypeError) as exc:
            raise DocumentVersionRestorePreviewInvalid(**scope) from exc
        expected = cls.token_data(workspace=workspace, document=document, version=version, user=user)
        if not isinstance(payload, dict) or set(payload) != set(expected) or any(payload[key] != expected[key] for key in ('workspace_id', 'document_id', 'version_id', 'user_id')):
            raise DocumentVersionRestorePreviewInvalid(**scope)
        if type(expected_revision) is not int or type(expected_version) is not int or payload != expected or expected_revision != document.revision or expected_version != document.latest_version:
            raise DocumentVersionRestoreConflict(document=document, version_id=version.id, expected_revision=expected_revision, expected_version=expected_version)

    @staticmethod
    def prepare_state(*, current, target):
        state = deepcopy(target)
        for field in ('is_archived', 'archived_at'):
            state['metadata'][field] = current['metadata'][field]
        return state

    @staticmethod
    def validate_references(*, workspace, state):
        errors, invalid = [], []
        metadata = state['metadata']
        if metadata['owner_id'] and DocumentSelector.get_eligible_owner(workspace=workspace, owner_id=metadata['owner_id']) is None:
            invalid.append({'path': 'metadata.owner_id', 'id': metadata['owner_id']})
        if metadata['template_version_id'] and not DocumentTemplateVersion.objects.filter(id=metadata['template_version_id'], template__workspace=workspace).exists():
            invalid.append({'path': 'metadata.template_version_id', 'id': metadata['template_version_id']})
        grouped = {}
        for table in state['tables'].values():
            for column in table['columns']:
                if column['type'] != DocumentFieldType.REFERENCE:
                    continue
                for row in table['rows'].values():
                    value = row['values'].get(column['id'])
                    if value is not None:
                        grouped.setdefault(column['reference_type'], set()).add(str(UUID(value)))
        for reference_type, ids in grouped.items():
            ordered = sorted(ids)
            for start in range(0, len(ordered), 500):
                batch = set(ordered[start:start + 500])
                existing = DocumentReferenceSelector.get_existing_ids(workspace=workspace, reference_type=reference_type, reference_ids=batch)
                for missing in sorted(batch - existing):
                    if len(invalid) < C.MAX_DOCUMENT_VERSION_VALIDATION_ERRORS:
                        invalid.append({'reference_type': str(reference_type), 'id': missing})
        # Non-table reference fields have no reference_type in the current schema.
        # Fail closed rather than guessing which model a UUID belongs to.
        for section in state['structure']['sections']:
            value = state['content']['sections'][section['id']]
            if section['type'] == 'reference' and value is not None:
                errors.append(f"Section {section['id']} has an untyped reference.")
            for field in section.get('fields', []):
                if field['type'] == DocumentFieldType.REFERENCE and value.get(field['id']) is not None:
                    errors.append(f"Field {section['id']}.{field['id']} has an untyped reference.")
        return errors[:C.MAX_DOCUMENT_VERSION_VALIDATION_ERRORS], invalid[:C.MAX_DOCUMENT_VERSION_VALIDATION_ERRORS]

    @classmethod
    def validate_target(cls, *, workspace, document, version, state):
        try:
            DocumentVersionValidator.validate_state(state, for_restore=True)
            for table in state['tables'].values():
                engine = TableFormulaEngine(columns=table['columns'], formulas=DocumentTableValidator.get_formulas(columns=table['columns'], settings=table['settings']))
                for row in table['rows'].values():
                    calculated = engine.recalculate(deepcopy(row['values']))
                    DocumentTableValidator.validate_row(columns=table['columns'], values=calculated)
                    if not _equal(calculated, row['values']):
                        raise ValidationError('Historical calculated values do not match the current formula engine.')
            errors, invalid = cls.validate_references(workspace=workspace, state=state)
        except ValidationError as exc:
            errors, invalid = exc.messages[:C.MAX_DOCUMENT_VERSION_VALIDATION_ERRORS], []
        if errors or invalid:
            raise DocumentVersionRestoreValidationError(document_id=document.id, version_id=version.id, errors=errors, invalid_references=invalid)

    @classmethod
    @transaction.atomic
    def preview(cls, *, workspace, document_id, version_id, user):
        document = DocumentVersionService.lock_document(workspace=workspace, document_id=document_id)
        cls.authorize(workspace=workspace, document=document, user=user)
        DocumentVersionService.check_head(workspace=workspace, document=document)
        version = DocumentVersionSelector.get_version(workspace=workspace, document_id=document_id, version_id=version_id)
        current = DocumentSnapshotService.capture(workspace=workspace, document=document)
        target = cls.prepare_state(current=current, target=DocumentVersionService.reconstruct(workspace=workspace, document_id=document_id, version_id=version_id))
        errors, invalid = [], []
        try:
            cls.validate_target(workspace=workspace, document=document, version=version, state=target)
        except DocumentVersionRestoreValidationError as exc:
            errors, invalid = exc.detail['errors'], exc.detail['invalid_references']
        comparison = None
        truncated = False
        try:
            result = DocumentVersionComparisonService.compare_states(document_id=document.id, previous=current, new=target)
            comparison = {**result, 'changes': result['changes'][:C.MAX_DOCUMENT_VERSION_PREVIEW_CHANGES]}
            truncated = len(comparison['changes']) < result['change_count']
            validate_json_size(comparison, C.MAX_DOCUMENT_VERSION_PREVIEW_RESPONSE_BYTES, 'preview.comparison')
        except (DocumentVersionLimitExceeded, ValidationError):
            comparison, truncated = None, True
        can_restore = not errors and not invalid
        token = signing.dumps(cls.token_data(workspace=workspace, document=document, version=version, user=user), salt=C.DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_SALT) if can_restore else None
        return {'document_id': str(document.id), 'target_version': DocumentVersionComparisonService.serialize_version(version), 'expected_revision': document.revision, 'expected_version': document.latest_version, 'can_restore': can_restore, 'errors': errors, 'invalid_references': invalid, 'comparison': comparison, 'comparison_truncated': truncated, 'target_table_count': len(target['tables']), 'target_row_count': sum(len(table['rows']) for table in target['tables'].values()), 'preview_token': token, 'expires_in': C.DOCUMENT_VERSION_RESTORE_PREVIEW_TOKEN_MAX_AGE}

    @staticmethod
    def persist_state(*, document, state, user):
        # All existing table/row revisions are bounded by the new revision floor.
        # Recreated IDs receive the same floor to invalidate stale clients.
        tables = state['tables']
        live_tables = list(DocumentTable.objects.filter(document=document).select_for_update().order_by('id'))
        live_rows = DocumentTableRow.objects.filter(table__document=document)
        from django.db.models import Max
        floor = max(document.revision, document.latest_version, max((table.schema_revision for table in live_tables), default=0), live_rows.aggregate(value=Max('revision'))['value'] or 0, max((table['schema_revision'] for table in tables.values()), default=0), max((row['revision'] for table in tables.values() for row in table['rows'].values()), default=0)) + 1
        DocumentVersionValidator.validate_integer(floor, 'restore.revision', minimum=1)
        table_ids = [UUID(key) for key in tables]
        row_ids = [UUID(key) for table in tables.values() for key in table['rows']]
        if DocumentTable.objects.filter(id__in=table_ids).exclude(document=document).exists() or DocumentTableRow.objects.filter(id__in=row_ids).exclude(table__document=document).exists():
            raise ValidationError('Historical identifiers conflict with existing records.')
        # Preserve preferences only for surviving tables whose settings remain valid.
        preferences = list(DocumentTablePreference.objects.filter(table__document=document).select_for_update())
        valid_preferences = []
        for preference in preferences:
            target = tables.get(str(preference.table_id))
            if target is None:
                continue
            data = {field: getattr(preference, field) for field in C.DOCUMENT_VERSION_EXCLUDED_PREFERENCE_FIELDS}
            try:
                DocumentTableValidator.validate_preferences(columns=target['columns'], preferences=data)
            except ValidationError:
                continue
            valid_preferences.append(preference)
        # Rebuild under the document lock to avoid transient unique section conflicts.
        DocumentTable.objects.filter(document=document).delete()
        new_tables = [DocumentTable(id=key, document=document, section_id=table['section_id'], columns=table['columns'], settings=table['settings'], schema_revision=floor) for key, table in tables.items()]
        DocumentTable.objects.bulk_create(new_tables, batch_size=C.DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE)
        batch = []
        for table_id, table in tables.items():
            for row in table['rows'].values():
                batch.append(DocumentTableRow(id=row['id'], table_id=table_id, position=row['position'], values=row['values'], revision=floor))
                if len(batch) >= C.DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE:
                    DocumentTableRow.objects.bulk_create(batch, batch_size=C.DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE)
                    batch.clear()
        if batch:
            DocumentTableRow.objects.bulk_create(batch, batch_size=C.DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE)
        DocumentTablePreference.objects.bulk_create(valid_preferences, batch_size=C.DOCUMENT_VERSION_RESTORE_ROW_BATCH_SIZE)
        for field in C.DOCUMENT_VERSION_RESTORABLE_METADATA_FIELDS:
            value = state['metadata'][field]
            if field in C.DOCUMENT_VERSION_METADATA_DATE_FIELDS and value is not None:
                value = date.fromisoformat(value)
            setattr(document, field, value)
        document.structure_snapshot = state['structure']
        document.content = state['content']
        document.revision = floor
        document.updated_by = user
        document.updated_at = timezone.now()
        document.full_clean()
        document.save(update_fields=[*C.DOCUMENT_VERSION_RESTORABLE_METADATA_FIELDS, 'structure_snapshot', 'content', 'revision', 'updated_by', 'updated_at'])

    @classmethod
    @transaction.atomic
    def restore(cls, *, workspace, document_id, version_id, user, preview_token, expected_revision, expected_version, confirm=False, summary='', description=''):
        document = DocumentVersionService.lock_document(workspace=workspace, document_id=document_id)
        cls.authorize(workspace=workspace, document=document, user=user)
        version = DocumentVersionSelector.get_version(workspace=workspace, document_id=document_id, version_id=version_id)
        if confirm is not True:
            raise DocumentVersionRestoreConfirmationRequired(document_id=document_id, version_id=version_id)
        cls.validate_token(workspace=workspace, document=document, version=version, user=user, token=preview_token, expected_revision=expected_revision, expected_version=expected_version)
        DocumentVersionService.check_head(workspace=workspace, document=document)
        current = DocumentSnapshotService.capture(workspace=workspace, document=document)
        target = cls.prepare_state(current=current, target=DocumentVersionService.reconstruct(workspace=workspace, document_id=document_id, version_id=version_id))
        cls.validate_target(workspace=workspace, document=document, version=version, state=target)
        try:
            cls.persist_state(document=document, state=target, user=user)
        except ValidationError as exc:
            raise DocumentVersionRestoreValidationError(document_id=document_id, version_id=version_id, errors=exc.messages[:C.MAX_DOCUMENT_VERSION_VALIDATION_ERRORS]) from exc
        state = DocumentSnapshotService.capture(workspace=workspace, document=document)
        return DocumentVersionService._persist(workspace=workspace, document=document, operation=Operation.RESTORE_VERSION, user=user, changes=[], state=state, force_snapshot=True, summary=summary or f'Restored version {version.version_number}', description=description, restored_from=version)