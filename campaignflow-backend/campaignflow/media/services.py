import structlog
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.approvals.enums import ApprovalTargetType
from campaignflow.approvals.permissions import ApprovalRequestPermission
from campaignflow.approvals.snapshots import ContentApprovalSnapshotService
from campaignflow.content.approval_services import ContentApprovalService
from campaignflow.content.models import ContentItem
from campaignflow.content.constants import EDITABLE_CONTENT_STATUSES
from campaignflow.documents.models import Document
from campaignflow.documents.selectors import DocumentVersionSelector
from campaignflow.tasks.models import Task

from .constants import MAX_BATCH_BYTES, MAX_FILES, MAX_CONTENT_MEDIA
from .enums import MediaKind, PreviewStatus, MappingStatus
from .models import (
    CreativeTaskMapping, MediaAsset, MediaAssetVersion, MediaBlob, MediaCollection,
    MediaCollectionEntry, MediaPostingPlan, MediaPostingPlanSlot, TaskMediaAttachment,
)
from .permissions import MediaPermission
from .selectors import MediaSelector as S, one
from .storage import cleanup, private_storage, storage_key, serve_version
from .validators import validate_upload, parse_mapping_name

logger = structlog.get_logger(__name__)


def queue_preview(blob_id):
    # Queue failures must not roll back a committed file. The recovery command
    # processes pending/failed jobs if Celery/the broker is unavailable.
    try:
        from .tasks import generate_media_preview
        generate_media_preview.delay(str(blob_id))
    except Exception:
        logger.exception("media_preview_enqueue_failed", blob_id=str(blob_id))


def lock_membership(workspace_id, user):
    MediaPermission.internal(workspace_id=workspace_id, user=user)
    workspace = S.lock_workspace(workspace_id)
    return workspace, MediaPermission.internal(workspace_id=workspace_id, user=user)


class MediaService:
    @staticmethod
    def _blob(workspace, upload, spec, created_keys):
        blob = S.blob(workspace.pk, spec["sha256"])
        if blob:
            if blob.size != spec["size"] or blob.mime_type != spec["mime_type"]:
                raise ValidationError({"file": "Conflicting metadata for existing file."})
            return blob
        key = storage_key(workspace.pk, "original")
        key = private_storage().save(key, upload)
        created_keys.append(key)
        blob = MediaBlob.objects.create(
            workspace=workspace, sha256=spec["sha256"], storage_key=key,
            mime_type=spec["mime_type"], kind=spec["kind"], size=spec["size"],
            preview_status=PreviewStatus.NOT_REQUIRED if spec["kind"] == MediaKind.DOCUMENT else PreviewStatus.PENDING,
        )
        if blob.preview_status == PreviewStatus.PENDING:
            transaction.on_commit(lambda pk=blob.pk: queue_preview(pk), robust=True)
        return blob

    @staticmethod
    def _validate_batch(files):
        if not files or len(files) > MAX_FILES:
            raise ValidationError({"files": "Upload between 1 and 20 files."})
        if sum(f.size for f in files) > MAX_BATCH_BYTES:
            raise ValidationError({"files": "Batch cannot exceed 500 MiB."})
        return [(file, validate_upload(file)) for file in files]

    @classmethod
    def upload(cls, *, workspace_id, user, files, campaign_id=None, task_id=None):
        MediaPermission.internal(workspace_id=workspace_id, user=user)
        prepared = cls._validate_batch(files)
        keys = []
        try:
            # Durable boundary ensures rollback cleanup also covers DB commit failures.
            with transaction.atomic(durable=True):
                workspace, member = lock_membership(workspace_id, user)
                task = None
                if task_id:
                    task = S.lock_target(Task, workspace_id=workspace_id, target_id=task_id)
                    MediaPermission.edit_task(member, task)
                    if campaign_id is not None and task.campaign_id != campaign_id:
                        raise ValidationError({"campaign_id": "Task belongs to another campaign."})
                    campaign = task.campaign
                else:
                    campaign = S.lock_campaign(workspace_id, campaign_id) if campaign_id else None
                versions = []
                attachments = []
                for upload, spec in prepared:
                    blob = cls._blob(workspace, upload, spec, keys)
                    asset = MediaAsset.objects.create(
                        workspace=workspace, campaign=campaign, client_id=campaign.client_id if campaign else None,
                        created_by=user, name=spec["filename"],
                    )
                    version = MediaAssetVersion.objects.create(
                        asset=asset, blob=blob, revision=1, original_filename=spec["filename"], uploaded_by=user,
                    )
                    versions.append(version)
                    if task:
                        attachments.append(TaskMediaService._attach(workspace, member, task, version, user))
                transaction.on_commit(lambda: logger.info("media_uploaded", workspace_id=str(workspace_id), count=len(versions)), robust=True)
            return versions, attachments
        except Exception:
            cleanup(keys)
            raise

    @classmethod
    def replace_asset(cls, *, workspace_id, user, asset_id, expected_revision, file):
        MediaPermission.internal(workspace_id=workspace_id, user=user)
        spec = validate_upload(file)
        keys = []
        try:
            with transaction.atomic(durable=True):
                workspace, member = lock_membership(workspace_id, user)
                reference = one(S.assets(workspace_id).filter(pk=asset_id))
                if reference.campaign_id:
                    S.lock_campaign(workspace_id, reference.campaign_id)
                asset = one(S.assets(workspace_id).filter(pk=asset_id), lock=True)
                MediaPermission.edit_asset(member, asset, user)
                if asset.latest_revision != expected_revision:
                    raise ValidationError({"expected_revision": "Asset has changed. Refresh and retry."})
                current = one(S.versions(workspace_id).filter(asset=asset, revision=expected_revision))
                if current.blob.sha256 == spec["sha256"] and current.original_filename == spec["filename"]:
                    return current
                blob = cls._blob(workspace, file, spec, keys)
                asset.latest_revision += 1
                asset.name = spec["filename"]
                asset.save(update_fields=["latest_revision", "name", "updated_at"])
                version = MediaAssetVersion.objects.create(
                    asset=asset, blob=blob, revision=asset.latest_revision,
                    original_filename=spec["filename"], uploaded_by=user,
                )
            return version
        except Exception:
            cleanup(keys)
            raise

    @staticmethod
    @transaction.atomic
    def set_archived(*, workspace_id, user, asset_id, archived):
        _, member = lock_membership(workspace_id, user)
        ref = one(S.assets(workspace_id, include_archived=True).filter(pk=asset_id))
        if ref.campaign_id:
            S.lock_campaign(workspace_id, ref.campaign_id)
        asset = one(S.assets(workspace_id, include_archived=True).filter(pk=asset_id), lock=True)
        MediaPermission.edit_asset(member, asset, user)
        if asset.is_archived != archived:
            asset.is_archived = archived
            asset.archived_at = timezone.now() if archived else None
            asset.save(update_fields=["is_archived", "archived_at", "updated_at"])
        return asset


def resolve_entries(workspace, campaign_id, entries):
    if len(entries) > MAX_CONTENT_MEDIA:
        raise ValidationError({"entries": "At most 30 media entries are supported."})
    positions = [item["position"] for item in entries]
    ids = [item["version_id"] for item in entries]
    if len(set(ids)) != len(ids) or len(set(positions)) != len(positions) or any(type(pos) is not int or not 1 <= pos <= MAX_CONTENT_MEDIA for pos in positions):
        raise ValidationError({"entries": "Positions and version IDs must be unique and valid."})
    versions = {v.pk: v for v in S.attachable_versions(workspace.pk, campaign_id, ids)}
    if set(versions) != set(ids):
        raise ValidationError({"entries": "A media version is unavailable in this campaign."})
    return [(position, versions[version_id]) for position, version_id in sorted(zip(positions, ids))]


def persist_entries(collection, resolved):
    MediaCollectionEntry.objects.bulk_create([
        MediaCollectionEntry(collection=collection, position=position, version=version)
        for position, version in resolved
    ])


class ContentMediaService:
    @classmethod
    def _replace(cls, *, workspace, member, content, user, entries, expected_revision, creative_task=None):
        # A manager-configured mapping authorizes the assigned designer to add
        # visuals to a draft, even when the copywriter owns the content item.
        delegated = (
            creative_task is not None
            and creative_task.campaign_id == content.campaign_id
            and creative_task.assignee_id == member.pk
            and content.status in EDITABLE_CONTENT_STATUSES
        )
        if not delegated:
            MediaPermission.edit_content(member, content, user)
        if content.approval_revision != expected_revision:
            raise ValidationError({"expected_revision": "Content has changed. Refresh and retry."})
        previous = S.content_collection(workspace.pk, content.pk, content.approval_revision)
        previous_entries = list(S.entries(previous))
        old = [(entry.position, entry.version_id) for entry in previous_entries]
        new = sorted((entry["position"], entry["version_id"]) for entry in entries)
        if old == new:
            return previous
        # Archived versions may remain in an existing collection and be reordered;
        # new references must be active. A replacement must never change scope.
        existing = {entry.version_id: entry.version for entry in previous_entries}
        if len(new) > MAX_CONTENT_MEDIA or len({p for p, _ in new}) != len(new) or len({v for _, v in new}) != len(new) or any(type(p) is not int or not 1 <= p <= MAX_CONTENT_MEDIA for p, _ in new):
            raise ValidationError({"entries": "Positions and version IDs must be unique and valid."})
        added = [{"position": p, "version_id": v} for p, v in new if v not in existing]
        existing.update({v.pk: v for _, v in resolve_entries(workspace, content.campaign_id, added)})
        resolved = [(p, existing[v]) for p, v in new]
        for _, version in resolved:
            if version.asset.workspace_id != workspace.pk or version.blob.workspace_id != workspace.pk or (
                version.asset.campaign_id is not None and (
                    version.asset.campaign_id != content.campaign_id or version.asset.client_id != content.campaign.client_id
                )
            ):
                raise ValidationError({"entries": "Media scope mismatch."})
            if version.blob.kind == MediaKind.DOCUMENT:
                raise ValidationError({"entries": "Content visuals must be images or videos."})
        content.approval_revision += 1
        content.updated_by = user
        content.save(update_fields=["approval_revision", "updated_by", "updated_at"])
        collection = MediaCollection.objects.create(
            content_item=content, target_revision=content.approval_revision, created_by=user,
        )
        persist_entries(collection, resolved)
        ContentApprovalService.handle_content_mutation(workspace=workspace, content_item=content, user=user)
        transaction.on_commit(lambda: logger.info("content_media_changed", workspace_id=str(workspace.pk), content_id=str(content.pk), revision=collection.target_revision), robust=True)
        return collection

    @classmethod
    @transaction.atomic
    def replace(cls, *, workspace_id, user, content_id, entries, expected_revision):
        workspace, member = lock_membership(workspace_id, user)
        content = S.lock_target(ContentItem, workspace_id=workspace_id, target_id=content_id)
        collection = cls._replace(workspace=workspace, member=member, content=content, user=user, entries=entries, expected_revision=expected_revision)
        return content, collection


class DocumentMediaService:
    @staticmethod
    @transaction.atomic
    def attach(*, workspace_id, user, document_id, version_id, entries):
        from campaignflow.documents.versioning import DocumentVersionService
        from campaignflow.documents.enums import DocumentVersionOperationType

        workspace, member = lock_membership(workspace_id, user)
        document = S.lock_target(Document, workspace_id=workspace_id, target_id=document_id)
        MediaPermission.edit_document(member, document)
        head = DocumentVersionSelector.get_current_approval_version(workspace=workspace, document=document)
        if head.pk != version_id:
            raise ValidationError({"version_id": "Use the current document version."})
        existing = S.document_collection(workspace_id, document_id, head.document_revision)
        previous = list(S.entries(existing))
        old = [(e.position, e.version_id) for e in previous]
        new = sorted((e["position"], e["version_id"]) for e in entries)
        if old == new:
            return document, head, existing
        resolved = resolve_entries(workspace, document.campaign_id, entries)
        # UPDATE_METADATA with a forced snapshot and an advanced revision is
        # material in CF-066 even if ordinary document text is unchanged.
        document.revision += 1
        document.updated_by = user
        document.save(update_fields=["revision", "updated_by", "updated_at"])
        new_version = DocumentVersionService._persist(
            workspace=workspace, document=document, operation=DocumentVersionOperationType.UPDATE_METADATA,
            user=user, changes=[], force_snapshot=True, summary="Document media changed.",
            media_entries=resolved,
        )
        collection = S.document_collection(workspace_id, document_id, new_version.document_revision)
        return document, new_version, collection


class SmartMappingService:
    @staticmethod
    def map_attachment(workspace, member, task, attachment, user):
        parsed = parse_mapping_name(attachment.version.original_filename)
        binding = S.mapping(workspace.pk, task.pk)
        if not binding:
            return MappingStatus.UNMATCHED, "Task is not connected to a posting plan.", None, None
        if not MediaPermission.can_manage(member) and task.assignee_id != member.pk:
            return MappingStatus.CONFLICT, "Only the assigned designer or management can auto-map this task.", None, None
        if not parsed:
            return MappingStatus.UNMATCHED, "Filename does not match the mapping convention.", None, None
        slot = S.slots(binding.plan).filter(number=parsed["number"]).first()
        if not slot:
            return MappingStatus.UNMATCHED, "No posting plan slot with this number.", None, None
        try:
            with transaction.atomic():
                content = S.target(ContentItem, workspace_id=workspace.pk, target_id=slot.content_item_id, lock=True)
                if content.campaign_id != task.campaign_id:
                    raise ValidationError("Campaign mismatch.")
                if content.content_format.code != parsed["format"]:
                    raise ValidationError("File naming format does not match the content format.")
                kind = attachment.version.blob.kind
                if kind not in (MediaKind.IMAGE, MediaKind.VIDEO) or (parsed["format"] == "reel" and kind != MediaKind.VIDEO):
                    raise ValidationError("Media kind does not match the content format.")
                position = parsed["position"]
                collection = S.content_collection(workspace.pk, content.pk, content.approval_revision)
                current = list(S.entries(collection))
                for entry in current:
                    if entry.position == position and entry.version_id == attachment.version_id:
                        return MappingStatus.ALREADY_MAPPED, "", content.pk, position
                    if entry.position == position or entry.version_id == attachment.version_id:
                        raise ValidationError("Position or media version already exists; no files were overwritten.")
                entries = [{"position": e.position, "version_id": e.version_id} for e in current]
                entries.append({"position": position, "version_id": attachment.version_id})
                ContentMediaService._replace(workspace=workspace, member=member, content=content, user=user,
                                             entries=entries, expected_revision=content.approval_revision, creative_task=task)
                return MappingStatus.MAPPED, "", content.pk, position
        except (ValidationError, PermissionDenied, NotFound) as exc:
            # The savepoint rolls back mapping only; the task upload remains available.
            return MappingStatus.CONFLICT, str(exc.detail)[:255], None, None


class TaskMediaService:
    @staticmethod
    def _attach(workspace, member, task, version, user):
        previous = S.task_attachments(workspace.pk, task.pk).filter(version=version).first()
        if previous is not None:
            return previous
        attachment = TaskMediaAttachment.objects.create(task=task, version=version, uploaded_by=user)
        status, reason, content_id, position = SmartMappingService.map_attachment(workspace, member, task, attachment, user)
        attachment.mapping_status = status
        attachment.mapping_reason = reason
        attachment.mapped_content_id = content_id
        attachment.mapped_position = position
        attachment.save(update_fields=["mapping_status", "mapping_reason", "mapped_content", "mapped_position"])
        return attachment

    @classmethod
    @transaction.atomic
    def attach(cls, *, workspace_id, user, task_id, version_id):
        workspace, member = lock_membership(workspace_id, user)
        task = S.lock_target(Task, workspace_id=workspace_id, target_id=task_id)
        MediaPermission.edit_task(member, task)
        version = one(S.attachable_versions(workspace_id, task.campaign_id, [version_id]))
        return cls._attach(workspace, member, task, version, user)

    @staticmethod
    @transaction.atomic
    def archive(*, workspace_id, user, task_id, attachment_id):
        _, member = lock_membership(workspace_id, user)
        task = S.lock_target(Task, workspace_id=workspace_id, target_id=task_id)
        MediaPermission.edit_task(member, task)
        attachment = one(S.task_attachments(workspace_id, task_id, include_archived=True).filter(pk=attachment_id), lock=True)
        if attachment.uploaded_by_id != user.pk and not MediaPermission.can_manage(member):
            raise PermissionDenied("Only the uploader or management can remove attachments.")
        if not attachment.is_archived:
            attachment.is_archived = True
            attachment.archived_at = timezone.now()
            attachment.save(update_fields=["is_archived", "archived_at"])
        return attachment

    @staticmethod
    @transaction.atomic
    def retry_mapping(*, workspace_id, user, task_id, attachment_id):
        workspace, member = lock_membership(workspace_id, user)
        task = S.lock_target(Task, workspace_id=workspace_id, target_id=task_id)
        MediaPermission.edit_task(member, task)
        attachment = one(S.task_attachments(workspace_id, task_id).filter(pk=attachment_id), lock=True)
        one(S.attachable_versions(workspace_id, task.campaign_id, [attachment.version_id]))
        result, reason, content_id, position = SmartMappingService.map_attachment(workspace, member, task, attachment, user)
        attachment.mapping_status, attachment.mapping_reason = result, reason
        attachment.mapped_content_id, attachment.mapped_position = content_id, position
        attachment.save(update_fields=["mapping_status", "mapping_reason", "mapped_content", "mapped_position"])
        return attachment


class PostingPlanMediaService:
    @staticmethod
    @transaction.atomic
    def create(*, workspace_id, user, campaign_id, name):
        _, member = lock_membership(workspace_id, user)
        MediaPermission.manage(member, user)
        campaign = S.lock_campaign(workspace_id, campaign_id)
        if S.plan_queryset(workspace_id).filter(campaign=campaign, name=name).exists():
            raise ValidationError({"name": "A plan with this name already exists."})
        return MediaPostingPlan.objects.create(campaign=campaign, client_id=campaign.client_id, name=name, created_by=user)

    @staticmethod
    @transaction.atomic
    def set_slot(*, workspace_id, user, plan_id, number, content_id):
        _, member = lock_membership(workspace_id, user)
        MediaPermission.manage(member, user)
        plan = S.plan(workspace_id, plan_id)
        S.lock_campaign(workspace_id, plan.campaign_id)
        content = S.target(ContentItem, workspace_id=workspace_id, target_id=content_id, lock=True)
        if content.campaign_id != plan.campaign_id:
            raise ValidationError({"content_id": "Content belongs to another campaign."})
        slots = S.slots(plan)
        current = slots.filter(number=number).first()
        if current:
            if current.content_item_id == content_id:
                return current
            raise ValidationError({"number": "Slot is already assigned and cannot be renumbered."})
        if slots.filter(content_item_id=content_id).exists():
            raise ValidationError({"content_id": "This content is already in the plan."})
        return MediaPostingPlanSlot.objects.create(plan=plan, number=number, content_item=content)

    @staticmethod
    @transaction.atomic
    def bind_task(*, workspace_id, user, task_id, plan_id):
        _, member = lock_membership(workspace_id, user)
        MediaPermission.manage(member, user)
        task = S.lock_target(Task, workspace_id=workspace_id, target_id=task_id)
        plan = S.plan(workspace_id, plan_id)
        if plan.campaign_id != task.campaign_id:
            raise ValidationError({"plan_id": "Plan belongs to another campaign."})
        mapping = S.mapping(workspace_id, task_id)
        if mapping is not None:
            if mapping.plan_id == plan_id:
                return mapping
            raise ValidationError({"plan_id": "Task already has a posting plan."})
        return CreativeTaskMapping.objects.create(task=task, plan=plan, created_by=user)


class MediaDownloadService:
    @staticmethod
    def internal(*, workspace_id, user, version_id, mode):
        MediaPermission.internal(workspace_id=workspace_id, user=user)
        return serve_version(S.version(workspace_id, version_id), mode)

    @staticmethod
    def submitted(*, workspace_id, user, request_id, version_id, mode):
        membership = MediaPermission.get_membership(workspace_id=workspace_id, user=user)
        approval = S.approval(workspace_id, request_id)
        ApprovalRequestPermission.require_view_submitted_material(
            membership=membership, approval_request=approval, user=user,
        )
        if approval.target_type == ApprovalTargetType.CONTENT:
            snapshot = ContentApprovalSnapshotService.validate_request_snapshot(approval_request=approval)
            matching = next((e for e in snapshot.get("media", []) if e["version_id"] == str(version_id)), None)
            if matching is None:
                raise NotFound("Submitted media not found.")
            version = S.version(workspace_id, version_id)
            if version.blob.sha256 != matching["sha256"]:
                raise NotFound("Submitted media not found.")
        elif approval.target_type == ApprovalTargetType.DOCUMENT:
            MediaPermission.require_internal_member(membership=membership, workspace_id=workspace_id, user=user)
            version_record = S.document_version(workspace_id, approval.document_id, approval.document_version_id)
            collection = S.document_collection(workspace_id, approval.document_id, version_record.document_revision)
            entry = S.entries(collection).filter(version_id=version_id).first()
            if entry is None:
                raise NotFound("Submitted media not found.")
            version = S.version(workspace_id, version_id)
        else:
            raise NotFound("Submitted media not found.")
        if version.asset.campaign_id is not None and (
            version.asset.campaign_id != approval.campaign_id or version.asset.client_id != approval.client_id
        ):
            raise NotFound("Submitted media not found.")
        return serve_version(version, mode)
