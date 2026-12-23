from collections.abc import Mapping
from datetime import time

from rest_framework import serializers as s

from .constants import (
    MAX_PAGE_SIZE, MAX_HEADER_SCAN, MAX_HEADER_LENGTH, MAX_COLUMNS,
    DATE_FORMATS, CSV_ENCODINGS, CSV_DELIMITERS,
)
from .enums import ImportTarget, ImportStatus, ImportAction, DuplicatePolicy, MatchMode
from .models import ImportJob, ImportRow


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class ImportCreateSerializer(StrictSerializer):
    campaign_id = s.UUIDField()
    target = s.ChoiceField(choices=ImportTarget.choices)
    document_id = s.UUIDField(required=False)
    table_id = s.UUIDField(required=False)

    def validate(self, attrs):
        supplied = {"document_id", "table_id"} & set(attrs)
        if attrs["target"] == ImportTarget.DOCUMENT_ROWS and len(supplied) != 2:
            raise s.ValidationError("Document and table IDs are both required.")
        if attrs["target"] != ImportTarget.DOCUMENT_ROWS and supplied:
            raise s.ValidationError("Document and table IDs are only valid for document row imports.")
        return attrs


class SheetInputSerializer(StrictSerializer):
    sheet = s.CharField(max_length=100, required=False)
    header_row = s.IntegerField(min_value=1, max_value=MAX_HEADER_SCAN, required=False)
    encoding = s.ChoiceField(choices=CSV_ENCODINGS, default="utf-8-sig")
    delimiter = s.ChoiceField(choices=CSV_DELIMITERS, default=",")


class ImportValidateSerializer(SheetInputSerializer):
    expected_revision = s.IntegerField(min_value=0)
    mapping = s.DictField(child=s.CharField(max_length=MAX_HEADER_LENGTH), required=False, allow_empty=False)
    duplicate_policy = s.ChoiceField(choices=DuplicatePolicy.choices, default=DuplicatePolicy.REJECT)
    match_mode = s.ChoiceField(choices=MatchMode.choices, default=MatchMode.RECORD_ID)
    match_column = s.CharField(max_length=MAX_HEADER_LENGTH, required=False)
    date_format = s.ChoiceField(choices=tuple(DATE_FORMATS), default="iso")
    default_time = s.CharField(max_length=5, default="09:00")
    reopen_approved = s.BooleanField(default=False)

    def validate_mapping(self, value):
        if len(value) > MAX_COLUMNS or any(not key.strip() or len(key) > MAX_HEADER_LENGTH for key in value):
            raise s.ValidationError("Invalid column mapping.")
        return value

    def validate_default_time(self, value):
        try:
            if len(value) != 5 or time.fromisoformat(value).strftime("%H:%M") != value:
                raise ValueError
        except ValueError as exc:
            raise s.ValidationError("Expected HH:MM.") from exc
        return value

    def validate(self, attrs):
        if attrs["match_mode"] != MatchMode.TABLE_COLUMN and "match_column" in attrs:
            raise s.ValidationError({"match_column": "Only supported for table_column matching."})
        return attrs


class ExecuteInputSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1)
    background = s.BooleanField(default=False)


class CancelInputSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=0)


class PageQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, required=False)


class JobListQuerySerializer(PageQuerySerializer):
    campaign_id = s.UUIDField(required=False)
    target = s.ChoiceField(choices=ImportTarget.choices, required=False)
    status = s.ChoiceField(choices=ImportStatus.choices, required=False)


class RowListQuerySerializer(PageQuerySerializer):
    revision = s.IntegerField(min_value=1, required=False)
    action = s.ChoiceField(choices=ImportAction.choices, required=False)


class ReportQuerySerializer(StrictSerializer):
    revision = s.IntegerField(min_value=1, required=False)


class ImportJobOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    created_by_id = s.ReadOnlyField()
    executed_by_id = s.ReadOnlyField()
    cancelled_by_id = s.ReadOnlyField()

    class Meta:
        model = ImportJob
        fields = (
            "id", "workspace_id", "campaign_id", "client_id", "document_id", "table_id",
            "target", "status", "source_filename", "source_size", "source_sha256",
            "file_type", "sheets", "config", "preview_revision", "target_schema_revision",
            "summary", "error", "created_by_id", "executed_by_id", "cancelled_by_id",
            "queued_at", "finished_at", "created_at", "updated_at",
        )
        read_only_fields = fields


class ImportRowOutputSerializer(s.ModelSerializer):
    class Meta:
        model = ImportRow
        fields = ("id", "preview_revision", "row_number", "raw_values", "payload", "action",
                  "target_id", "expected_version", "errors", "result_id", "created_at")
        read_only_fields = fields
