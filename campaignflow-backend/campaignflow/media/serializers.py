from collections.abc import Mapping

from rest_framework import serializers as s

from .constants import MAX_CONTENT_MEDIA, MAX_SLOT, MAX_PAGE_SIZE
from .enums import MediaKind
from .models import MediaAsset, MediaAssetVersion, MediaPostingPlan, MediaPostingPlanSlot, CreativeTaskMapping, TaskMediaAttachment


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class PageQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, required=False)


class AssetQuerySerializer(PageQuerySerializer):
    campaign_id = s.UUIDField(required=False)
    kind = s.ChoiceField(choices=MediaKind.choices, required=False)
    search = s.CharField(max_length=255, required=False)
    include_archived = s.BooleanField(default=False)


class CampaignQuerySerializer(PageQuerySerializer):
    campaign_id = s.UUIDField(required=False)


class UploadMetadataSerializer(StrictSerializer):
    campaign_id = s.UUIDField(required=False)


class ReplaceVersionSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1)


class ArchiveSerializer(StrictSerializer):
    archived = s.BooleanField()


class EntrySerializer(StrictSerializer):
    position = s.IntegerField(min_value=1, max_value=MAX_CONTENT_MEDIA)
    version_id = s.UUIDField()


class MediaEntriesSerializer(StrictSerializer):
    entries = EntrySerializer(many=True, max_length=MAX_CONTENT_MEDIA)


class ReplaceContentMediaSerializer(MediaEntriesSerializer):
    expected_revision = s.IntegerField(min_value=1)


class AttachTaskMediaSerializer(StrictSerializer):
    version_id = s.UUIDField()


class PlanCreateSerializer(StrictSerializer):
    campaign_id = s.UUIDField()
    name = s.CharField(max_length=150)


class SlotCreateSerializer(StrictSerializer):
    number = s.IntegerField(min_value=1, max_value=MAX_SLOT)
    content_id = s.UUIDField()


class TaskMappingSerializer(StrictSerializer):
    plan_id = s.UUIDField()


class MediaVersionOutputSerializer(s.ModelSerializer):
    asset_id = s.UUIDField()
    mime_type = s.CharField(source="blob.mime_type")
    kind = s.CharField(source="blob.kind")
    size = s.IntegerField(source="blob.size")
    sha256 = s.CharField(source="blob.sha256")
    preview_status = s.CharField(source="blob.preview_status")
    has_thumbnail = s.SerializerMethodField()
    has_preview = s.SerializerMethodField()
    uploaded_by_id = s.ReadOnlyField()

    class Meta:
        model = MediaAssetVersion
        fields = ("id", "asset_id", "revision", "original_filename", "mime_type", "kind", "size",
                  "sha256", "preview_status", "has_thumbnail", "has_preview", "uploaded_by_id", "created_at")

    def get_has_thumbnail(self, obj):
        return bool(obj.blob.thumbnail_key)

    def get_has_preview(self, obj):
        return bool(obj.blob.preview_key or obj.blob.thumbnail_key)


class MediaAssetOutputSerializer(s.ModelSerializer):
    campaign_id = s.UUIDField(allow_null=True)
    client_id = s.UUIDField(allow_null=True)
    created_by_id = s.ReadOnlyField()
    current_version = s.SerializerMethodField()

    class Meta:
        model = MediaAsset
        fields = ("id", "name", "campaign_id", "client_id", "created_by_id", "latest_revision",
                  "current_version", "is_archived", "archived_at", "created_at", "updated_at")

    def get_current_version(self, obj):
        head = obj.head_versions
        return MediaVersionOutputSerializer(head[0]).data if head else None


class MediaEntryOutputSerializer(s.Serializer):
    position = s.IntegerField()
    version = MediaVersionOutputSerializer()


class TaskMediaOutputSerializer(s.ModelSerializer):
    task_id = s.UUIDField()
    version = MediaVersionOutputSerializer()
    mapped_content_id = s.UUIDField(allow_null=True)
    uploaded_by_id = s.ReadOnlyField()

    class Meta:
        model = TaskMediaAttachment
        fields = ("id", "task_id", "version", "uploaded_by_id", "created_at", "is_archived", "archived_at",
                  "mapping_status", "mapping_reason", "mapped_content_id", "mapped_position")


class PlanOutputSerializer(s.ModelSerializer):
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)

    class Meta:
        model = MediaPostingPlan
        fields = ("id", "campaign_id", "client_id", "name", "created_at")


class SlotOutputSerializer(s.ModelSerializer):
    plan_id = s.UUIDField()
    content_item_id = s.UUIDField()

    class Meta:
        model = MediaPostingPlanSlot
        fields = ("id", "plan_id", "number", "content_item_id", "created_at")


class MappingOutputSerializer(s.ModelSerializer):
    task_id = s.UUIDField()
    plan_id = s.UUIDField()

    class Meta:
        model = CreativeTaskMapping
        fields = ("id", "task_id", "plan_id", "created_at")


class ContentMediaSummaryOutputSerializer(s.Serializer):
    id = s.UUIDField()
    campaign_id = s.UUIDField()
    title = s.CharField()
    publication_at = s.DateTimeField(allow_null=True)
    approval_revision = s.IntegerField()
    media_count = s.SerializerMethodField()
    primary_version_id = s.UUIDField(allow_null=True)
    primary_kind = s.CharField(allow_null=True)
    primary_preview_status = s.CharField(allow_null=True)

    def get_media_count(self, obj):
        return obj["media_count"] or 0
