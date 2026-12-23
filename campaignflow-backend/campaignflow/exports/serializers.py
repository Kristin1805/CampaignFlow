import json
from collections.abc import Mapping
from uuid import uuid4

from rest_framework import serializers as s

from campaignflow.campaigns.models import Campaign
from campaignflow.tasks.enums import TaskPriority, TaskStatus
from campaignflow.content.serializers import ContentListFilterSerializer, CalendarFilterSerializer, PostingPlanFilterSerializer
from campaignflow.documents.serializers import DocumentTableQuerySerializer

from .constants import MAX_SHEETS, MAX_COLUMNS, MAX_SELECTED_IDS, MAX_REQUEST_BYTES, DEFAULT_EXPIRY_HOURS, MAX_EXPIRY_HOURS, MAX_PAGE_SIZE, CSV_DELIMITERS
from .enums import ExportFormat, ExportType, ExportStatus
from .models import ExportJob


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        if set(data) - set(self.fields):
            raise s.ValidationError({key: "Unknown field." for key in sorted(set(data) - set(self.fields))})
        return super().to_internal_value(data)


def order_choices(fields):
    return [value for field in fields for value in (field, "-" + field)]


class DatedFilters(StrictSerializer):
    date_from = s.DateField(required=False)
    date_to = s.DateField(required=False)
    search = s.CharField(max_length=255, required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("date_from") and attrs.get("date_to") and attrs["date_from"] > attrs["date_to"]:
            raise s.ValidationError({"date_to": "End date must be on or after start date."})
        return attrs


class CampaignFilters(DatedFilters):
    status = s.ChoiceField(choices=Campaign.Status.choices, required=False)
    ordering = s.ChoiceField(choices=order_choices(("name", "created_at", "updated_at", "starts_on", "ends_on", "status", "budget_total")), default="-created_at")


class TaskFilters(DatedFilters):
    status = s.ChoiceField(choices=TaskStatus.choices, required=False)
    priority = s.ChoiceField(choices=TaskPriority.choices, required=False)
    assignee_id = s.UUIDField(required=False)
    required_skill_id = s.UUIDField(required=False)
    is_critical = s.BooleanField(required=False)
    ordering = s.ChoiceField(choices=order_choices(("title", "created_at", "updated_at", "due_at", "status", "priority", "estimated_hours")), default="created_at")


FILTER_SERIALIZERS = {ExportType.CAMPAIGNS: CampaignFilters, ExportType.TASKS: TaskFilters, ExportType.CONTENT: ContentListFilterSerializer, ExportType.POSTING_PLAN: PostingPlanFilterSerializer, ExportType.CONTENT_CALENDAR: CalendarFilterSerializer, ExportType.DOCUMENT_TABLE: DocumentTableQuerySerializer}


def validate_filters(export_type, values):
    if not isinstance(values, dict):
        raise s.ValidationError({"filters": "Expected an object."})
    if set(values) & {"page", "page_size", "grouping"}:
        raise s.ValidationError({"filters": "Pagination and grouping do not apply to exports."})
    if values.get("is_archived"):
        raise s.ValidationError({"filters": "Only active records can be exported."})
    serializer = FILTER_SERIALIZERS[export_type](data=values)
    serializer.is_valid(raise_exception=True)
    filters = dict(serializer.validated_data)
    filters.pop("grouping", None)
    filters.pop("page", None)
    filters.pop("page_size", None)
    return filters


class ExportSheetSerializer(StrictSerializer):
    export_type = s.ChoiceField(choices=ExportType.choices)
    name = s.CharField(max_length=100, required=False)
    columns = s.ListField(child=s.CharField(max_length=160), required=False, allow_empty=False, max_length=MAX_COLUMNS)
    selected_ids = s.ListField(child=s.UUIDField(), required=False, allow_empty=False, max_length=MAX_SELECTED_IDS)
    filters = s.JSONField(required=False, default=dict)
    document_id = s.UUIDField(required=False)
    table_id = s.UUIDField(required=False)

    def validate(self, attrs):
        document = attrs["export_type"] == ExportType.DOCUMENT_TABLE
        if document and not all(key in attrs for key in ("document_id", "table_id")):
            raise s.ValidationError("Both document_id and table_id are required.")
        if not document and ({"document_id", "table_id"} & set(attrs)):
            raise s.ValidationError("Document IDs apply only to document tables.")
        for key in ("columns", "selected_ids"):
            if key in attrs and len(attrs[key]) != len(set(attrs[key])):
                raise s.ValidationError({key: "Duplicate values are not allowed."})
        attrs["filters"] = validate_filters(attrs["export_type"], attrs["filters"])
        return attrs


class ExportCreateSerializer(StrictSerializer):
    request_key = s.UUIDField(required=False, default=uuid4)
    format = s.ChoiceField(choices=ExportFormat.choices)
    campaign_id = s.UUIDField(required=False, allow_null=True)
    client_id = s.UUIDField(required=False, allow_null=True)
    worksheets = ExportSheetSerializer(many=True, allow_empty=False, max_length=MAX_SHEETS)
    expiry_hours = s.IntegerField(min_value=1, max_value=MAX_EXPIRY_HOURS, default=DEFAULT_EXPIRY_HOURS)
    delimiter = s.ChoiceField(choices=CSV_DELIMITERS, default=",")
    background = s.BooleanField(default=True)

    def to_internal_value(self, data):
        if len(json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")) > MAX_REQUEST_BYTES:
            raise s.ValidationError("Export configuration is too large.")
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["format"] == ExportFormat.CSV and len(attrs["worksheets"]) != 1:
            raise s.ValidationError({"worksheets": "CSV supports exactly one worksheet."})
        if attrs["format"] == ExportFormat.XLSX and attrs["delimiter"] != ",":
            raise s.ValidationError({"delimiter": "Delimiter applies only to CSV."})
        return attrs


class ExportListQuerySerializer(StrictSerializer):
    status = s.ChoiceField(choices=ExportStatus.choices, required=False)
    format = s.ChoiceField(choices=ExportFormat.choices, required=False)
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, required=False)


class ExportJobOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    requested_by_id = s.ReadOnlyField()
    progress = s.SerializerMethodField()
    can_download = s.SerializerMethodField()

    class Meta:
        model = ExportJob
        fields = ("id", "workspace_id", "requested_by_id", "request_key", "campaign_id", "client_id", "format", "status", "timezone_name", "rows_processed", "rows_estimated", "sheets_completed", "progress", "summary", "error", "filename", "file_size", "sha256", "can_download", "started_at", "finished_at", "expires_at", "created_at", "updated_at")
        read_only_fields = fields

    def get_progress(self, obj):
        if obj.status == ExportStatus.COMPLETED:
            return 100
        return min(99, int(obj.rows_processed * 100 / obj.rows_estimated)) if obj.rows_estimated else 0

    def get_can_download(self, obj):
        from django.utils import timezone
        return obj.status == ExportStatus.COMPLETED and obj.expires_at is not None and obj.expires_at > timezone.now()


class ExportColumnQuerySerializer(StrictSerializer):
    export_type = s.ChoiceField(choices=ExportType.choices)
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)
    document_id = s.UUIDField(required=False)
    table_id = s.UUIDField(required=False)

    def validate(self, attrs):
        if attrs["export_type"] == ExportType.DOCUMENT_TABLE and not all(key in attrs for key in ("document_id", "table_id")):
            raise s.ValidationError("Both document_id and table_id are required.")
        if attrs["export_type"] != ExportType.DOCUMENT_TABLE and ({"document_id", "table_id"} & set(attrs)):
            raise s.ValidationError("Document IDs apply only to document tables.")
        return attrs


class ExportJobDetailSerializer(ExportJobOutputSerializer):
    class Meta(ExportJobOutputSerializer.Meta):
        fields = ExportJobOutputSerializer.Meta.fields + ("config", "expiry_hours", "attempts")
        read_only_fields = fields
