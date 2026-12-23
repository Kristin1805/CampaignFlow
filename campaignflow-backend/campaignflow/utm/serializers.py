import json
from collections.abc import Mapping

from rest_framework import serializers as s

from .constants import UTM_MAX_NAME_LENGTH, UTM_MAX_DESCRIPTION_LENGTH, UTM_MAX_URL_LENGTH, UTM_MAX_BULK_ITEMS, UTM_MAX_PAGE_SIZE, UTM_MAX_PAYLOAD_BYTES
from .enums import UTMNamingConvention
from .models import UTMTemplate, UTMLink, UTMLinkVersion
from .utils import validate_parameter_mapping, UTMValueError


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


def check_size(data):
    if len(json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")) > UTM_MAX_PAYLOAD_BYTES:
        raise s.ValidationError("UTM request exceeds the maximum payload size.")


class ParameterField(s.JSONField):
    def __init__(self, *, template=False, **kwargs):
        self.template = template
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        try:
            return validate_parameter_mapping(data, template=self.template)
        except UTMValueError as exc:
            raise s.ValidationError({exc.field: str(exc)}) from exc


class UTMTemplateInputSerializer(StrictSerializer):
    name = s.CharField(max_length=UTM_MAX_NAME_LENGTH)
    description = s.CharField(max_length=UTM_MAX_DESCRIPTION_LENGTH, allow_blank=True, default="")
    parameters = ParameterField(template=True, default=dict)
    naming_convention = s.ChoiceField(choices=UTMNamingConvention.choices, default=UTMNamingConvention.SLUG)


class UTMTemplateUpdateSerializer(UTMTemplateInputSerializer):
    expected_revision = s.IntegerField(min_value=1)


class UTMArchiveSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1)


class UTMGenerationFieldsSerializer(StrictSerializer):
    name = s.CharField(max_length=UTM_MAX_NAME_LENGTH, required=False)
    destination_url = s.CharField(max_length=UTM_MAX_URL_LENGTH, required=False, trim_whitespace=False)
    template_id = s.UUIDField(required=False, allow_null=True)
    parameters = ParameterField(required=False)
    naming_convention = s.ChoiceField(choices=UTMNamingConvention.choices, required=False)


class UTMTargetSerializer(UTMGenerationFieldsSerializer):
    campaign_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)

    def validate(self, attrs):
        if bool(attrs.get("campaign_id")) == bool(attrs.get("content_item_id")):
            raise s.ValidationError("Provide exactly one of campaign_id or content_item_id.")
        if attrs.get("campaign_id") and (not attrs.get("name") or not attrs.get("destination_url")):
            raise s.ValidationError("Campaign links require name and destination_url.")
        return attrs


class UTMLinkCreateSerializer(UTMTargetSerializer):
    expected_content_revision = s.IntegerField(min_value=1, required=False)
    apply_to_content = s.BooleanField(required=False, default=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs.get("campaign_id"):
            attrs["apply_to_content"] = False
        return attrs


class UTMLinkUpdateSerializer(UTMGenerationFieldsSerializer):
    expected_revision = s.IntegerField(min_value=1)
    apply_to_content = s.BooleanField(default=True)
    expected_content_revision = s.IntegerField(min_value=1, required=False)


class UTMApplySerializer(UTMArchiveSerializer):
    expected_content_revision = s.IntegerField(min_value=1, required=False)


class UTMBulkItemSerializer(UTMGenerationFieldsSerializer):
    content_item_id = s.UUIDField()
    expected_content_revision = s.IntegerField(min_value=1, required=False)
    expected_link_revision = s.IntegerField(min_value=1, required=False)


class UTMBulkSerializer(StrictSerializer):
    request_key = s.UUIDField()
    template_id = s.UUIDField(required=False, allow_null=True)
    naming_convention = s.ChoiceField(choices=UTMNamingConvention.choices, required=False)
    parameters = ParameterField(required=False)
    apply_to_content = s.BooleanField(default=True)
    items = UTMBulkItemSerializer(many=True, allow_empty=False, max_length=UTM_MAX_BULK_ITEMS)

    def to_internal_value(self, data):
        check_size(data)
        return super().to_internal_value(data)

    def validate_items(self, items):
        ids = [item["content_item_id"] for item in items]
        if len(set(ids)) != len(ids):
            raise s.ValidationError("Duplicate content item IDs.")
        return items


class UTMListQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=UTM_MAX_PAGE_SIZE, required=False)
    is_archived = s.BooleanField(default=False)
    search = s.CharField(max_length=255, required=False, allow_blank=True)
    ordering = s.ChoiceField(choices=("name", "-name", "created_at", "-created_at", "updated_at", "-updated_at"), required=False)


class UTMLinkListQuerySerializer(UTMListQuerySerializer):
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)
    template_id = s.UUIDField(required=False)
    target_type = s.ChoiceField(choices=("campaign", "content"), required=False)
    matches_content = s.BooleanField(required=False)


class UTMHistoryQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=UTM_MAX_PAGE_SIZE, required=False)


class UTMTemplateOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    created_by_id = s.ReadOnlyField()
    updated_by_id = s.ReadOnlyField()

    class Meta:
        model = UTMTemplate
        fields = ("id", "workspace_id", "name", "description", "parameters", "naming_convention", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "created_at", "updated_at")
        read_only_fields = fields


class UTMLinkOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    content_item_id = s.UUIDField(allow_null=True)
    template_id = s.UUIDField(allow_null=True)
    matches_content = s.BooleanField()
    source_archived = s.BooleanField()
    created_by_id = s.ReadOnlyField()
    updated_by_id = s.ReadOnlyField()

    class Meta:
        model = UTMLink
        fields = ("id", "workspace_id", "campaign_id", "client_id", "content_item_id", "template_id", "template_revision", "name", "destination_url", "tracking_url", "parameters", "naming_convention", "revision", "matches_content", "source_archived", "is_archived", "archived_at", "created_by_id", "updated_by_id", "created_at", "updated_at")
        read_only_fields = fields


class UTMLinkVersionOutputSerializer(s.ModelSerializer):
    link_id = s.UUIDField()
    campaign_id = s.UUIDField(source="link.campaign_id")
    content_item_id = s.UUIDField(source="link.content_item_id", allow_null=True)
    created_by_id = s.ReadOnlyField()

    class Meta:
        model = UTMLinkVersion
        fields = ("id", "link_id", "campaign_id", "content_item_id", "revision", "action", "name", "destination_url", "tracking_url", "parameters", "naming_convention", "template_id_snapshot", "template_revision", "is_archived", "applied_content_revision", "created_by_id", "created_at")
        read_only_fields = fields
