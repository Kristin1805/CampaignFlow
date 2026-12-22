import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .enums import MediaKind, PreviewStatus, MappingStatus


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class ImmutableQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Media history is immutable.")

    def delete(self):
        raise TypeError("Media history cannot be deleted.")

    def bulk_update(self, *args, **kwargs):
        raise TypeError("Media history is immutable.")

    def bulk_create(self, objs, **kwargs):
        if kwargs.get("ignore_conflicts") or kwargs.get("update_conflicts"):
            raise TypeError("Conflicting history writes are not supported.")
        return super().bulk_create(objs, **kwargs)


class ImmutableModel(UUIDModel):
    objects = ImmutableQuerySet.as_manager()

    class Meta:
        abstract = True
        base_manager_name = "objects"

    def save(self, *args, **kwargs):
        if not self._state.adding or kwargs.get("force_update") or kwargs.get("update_fields"):
            raise TypeError("Media history is immutable.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Media history cannot be deleted.")


PREVIEW_MUTABLE_FIELDS = frozenset({
    "preview_status", "thumbnail_key", "preview_key", "preview_attempts",
    "preview_token", "preview_started_at", "preview_error",
})


class MediaBlobQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if set(kwargs) - PREVIEW_MUTABLE_FIELDS:
            raise TypeError("Media blob content is immutable.")
        return super().update(**kwargs)

    def bulk_update(self, objs, fields, batch_size=None):
        if set(fields) - PREVIEW_MUTABLE_FIELDS:
            raise TypeError("Media blob content is immutable.")
        return super().bulk_update(objs, fields, batch_size=batch_size)

    def delete(self):
        raise TypeError("Media blobs cannot be deleted.")


class MediaBlob(UUIDModel):
    objects = MediaBlobQuerySet.as_manager()

    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT)
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=500, unique=True)
    mime_type = models.CharField(max_length=100)
    kind = models.CharField(max_length=20, choices=MediaKind.choices)
    size = models.PositiveBigIntegerField()
    preview_status = models.CharField(max_length=20, choices=PreviewStatus.choices)
    thumbnail_key = models.CharField(max_length=500, blank=True, default="")
    preview_key = models.CharField(max_length=500, blank=True, default="")
    preview_attempts = models.PositiveSmallIntegerField(default=0)
    preview_token = models.UUIDField(null=True, blank=True)
    preview_started_at = models.DateTimeField(null=True, blank=True)
    preview_error = models.CharField(max_length=255, blank=True, default="")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            fields = kwargs.get("update_fields")
            if fields is None or set(fields) - PREVIEW_MUTABLE_FIELDS:
                raise TypeError("Only preview metadata may change.")
        else:
            kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Media blobs cannot be deleted.")

    class Meta:
        base_manager_name = "objects"
        constraints = [
            models.UniqueConstraint(fields=["workspace", "sha256"], name="media_blob_ws_hash_uniq"),
            models.CheckConstraint(condition=Q(size__gt=0), name="media_blob_size_positive"),
            models.CheckConstraint(condition=Q(kind__in=MediaKind.values), name="media_blob_kind_valid"),
            models.CheckConstraint(condition=Q(preview_status__in=PreviewStatus.values), name="media_blob_preview_valid"),
        ]
        indexes = [models.Index(fields=["preview_status", "preview_started_at"], name="media_preview_queue_idx")]


class MediaAsset(UUIDModel):
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT)
    campaign = models.ForeignKey("campaigns.Campaign", null=True, blank=True, on_delete=models.PROTECT)
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    name = models.CharField(max_length=255)
    latest_revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["workspace", "is_archived", "-created_at", "-id"], name="media_asset_workspace_idx"),
            models.Index(fields=["campaign", "is_archived", "-created_at"], name="media_asset_campaign_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(latest_revision__gte=1), name="media_asset_revision_positive"),
            models.CheckConstraint(condition=Q(campaign__isnull=False) | Q(client__isnull=True), name="media_asset_client_scope"),
            models.CheckConstraint(condition=Q(is_archived=True, archived_at__isnull=False) | Q(is_archived=False, archived_at__isnull=True), name="media_asset_archive_valid"),
        ]


class MediaAssetVersion(ImmutableModel):
    asset = models.ForeignKey(MediaAsset, on_delete=models.PROTECT, related_name="versions")
    blob = models.ForeignKey(MediaBlob, on_delete=models.PROTECT, related_name="versions")
    revision = models.PositiveBigIntegerField()
    original_filename = models.CharField(max_length=255)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ["-revision", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["asset", "revision"], name="media_version_revision_uniq"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="media_version_positive"),
        ]


class MediaCollection(ImmutableModel):
    # Content: material approval_revision. Document: immutable material document_revision.
    content_item = models.ForeignKey("content.ContentItem", null=True, blank=True, on_delete=models.PROTECT)
    document = models.ForeignKey("documents.Document", null=True, blank=True, on_delete=models.PROTECT)
    document_version = models.ForeignKey("documents.DocumentVersion", null=True, blank=True, on_delete=models.PROTECT)
    target_revision = models.PositiveBigIntegerField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(content_item__isnull=False, document__isnull=True, document_version__isnull=True) | Q(content_item__isnull=True, document__isnull=False, document_version__isnull=False), name="media_collection_target_xor"),
            models.UniqueConstraint(fields=["content_item", "target_revision"], condition=Q(content_item__isnull=False), name="media_content_revision_uniq"),
            models.UniqueConstraint(fields=["document", "target_revision"], condition=Q(document__isnull=False), name="media_document_revision_uniq"),
            models.CheckConstraint(condition=Q(target_revision__gte=1), name="media_collection_rev_positive"),
        ]


class MediaCollectionEntry(ImmutableModel):
    collection = models.ForeignKey(MediaCollection, on_delete=models.PROTECT, related_name="entries")
    version = models.ForeignKey(MediaAssetVersion, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["collection", "position"], name="media_collection_position_uniq"),
            models.UniqueConstraint(fields=["collection", "version"], name="media_collection_version_uniq"),
            models.CheckConstraint(condition=Q(position__gte=1, position__lte=30), name="media_entry_position_valid"),
        ]


class MediaPostingPlan(UUIDModel):
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT)
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=150)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["campaign", "name"], name="media_plan_campaign_name_uniq")]


class MediaPostingPlanSlot(UUIDModel):
    plan = models.ForeignKey(MediaPostingPlan, on_delete=models.PROTECT, related_name="slots")
    content_item = models.ForeignKey("content.ContentItem", on_delete=models.PROTECT)
    number = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["plan", "number"], name="media_plan_number_uniq"),
            models.UniqueConstraint(fields=["plan", "content_item"], name="media_plan_content_uniq"),
            models.CheckConstraint(condition=Q(number__gte=1, number__lte=10000), name="media_plan_number_valid"),
        ]


class CreativeTaskMapping(UUIDModel):
    task = models.OneToOneField("tasks.Task", on_delete=models.PROTECT, related_name="creative_media_mapping")
    plan = models.ForeignKey(MediaPostingPlan, on_delete=models.PROTECT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)


class TaskMediaAttachment(UUIDModel):
    task = models.ForeignKey("tasks.Task", on_delete=models.PROTECT, related_name="media_attachments")
    version = models.ForeignKey(MediaAssetVersion, on_delete=models.PROTECT)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    mapping_status = models.CharField(max_length=20, choices=MappingStatus.choices, default=MappingStatus.UNMATCHED)
    mapping_reason = models.CharField(max_length=255, blank=True, default="")
    mapped_content = models.ForeignKey("content.ContentItem", null=True, blank=True, on_delete=models.PROTECT)
    mapped_position = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["task", "version"], condition=Q(is_archived=False), name="media_task_active_version_uniq"),
            models.CheckConstraint(condition=Q(is_archived=True, archived_at__isnull=False) | Q(is_archived=False, archived_at__isnull=True), name="media_task_archive_valid"),
        ]
        indexes = [models.Index(fields=["task", "is_archived", "-created_at"], name="media_task_attachments_idx")]
