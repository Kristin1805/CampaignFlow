from collections.abc import Mapping
from datetime import date
from rest_framework import serializers as s
from .constants import MAX_RECIPIENTS, MAX_PAGE_SIZE, MAX_REPORT_DAYS
from .enums import ReportType, ReportAudience, ReportFormat, ReportFrequency, ReportSection, PeriodMode, ReportStatus


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class TemplateOptionsSerializer(StrictSerializer):
    sections = s.ListField(child=s.ChoiceField(choices=ReportSection.choices), min_length=1, max_length=8, required=False)
    grouping = s.ChoiceField(choices=("day", "week", "month"), required=False)
    performance_grain = s.ChoiceField(choices=("campaign", "platform"), required=False)
    platform_id = s.UUIDField(required=False, allow_null=True)
    member_id = s.UUIDField(required=False, allow_null=True)
    brand_name = s.CharField(max_length=150, required=False, allow_blank=True)
    primary_color = s.RegexField(regex=r"^#[0-9a-fA-F]{6}$", required=False)
    logo_version_id = s.UUIDField(required=False, allow_null=True)


class TemplateCreateSerializer(StrictSerializer):
    name = s.CharField(max_length=150)
    report_type = s.ChoiceField(choices=ReportType.choices)
    audience = s.ChoiceField(choices=ReportAudience.choices, default=ReportAudience.INTERNAL)
    client_id = s.UUIDField(required=False, allow_null=True)
    campaign_id = s.UUIDField(required=False, allow_null=True)
    config = TemplateOptionsSerializer(required=False, default=dict)


class TemplateUpdateSerializer(StrictSerializer):
    name = s.CharField(max_length=150, required=False)
    config = TemplateOptionsSerializer(required=False)
    is_active = s.BooleanField(required=False)


class DateRangeSerializer(StrictSerializer):
    date_from = s.DateField()
    date_to = s.DateField()

    def validate(self, attrs):
        start, end = attrs["date_from"], attrs["date_to"]
        if not date(1900, 1, 1) <= start <= end <= date(9998, 12, 31) or (end - start).days + 1 > MAX_REPORT_DAYS:
            raise s.ValidationError({"date_to": "Select a valid range of at most 366 days."})
        return attrs


class RecipientInputSerializer(StrictSerializer):
    recipient_ids = s.ListField(child=s.UUIDField(), max_length=MAX_RECIPIENTS)

    def validate_recipient_ids(self, values):
        if len(set(values)) != len(values):
            raise s.ValidationError("Duplicate recipients are not allowed.")
        return values


class GenerateInputSerializer(DateRangeSerializer):
    template_id = s.UUIDField()
    format = s.ChoiceField(choices=ReportFormat.choices)
    request_id = s.UUIDField()
    recipient_ids = s.ListField(child=s.UUIDField(), required=False, default=list, max_length=MAX_RECIPIENTS)

    def validate_recipient_ids(self, values):
        if len(set(values)) != len(values):
            raise s.ValidationError("Duplicate recipients are not allowed.")
        return values


class ScheduleFieldsSerializer(StrictSerializer):
    name = s.CharField(max_length=150, required=False)
    format = s.ChoiceField(choices=ReportFormat.choices, required=False)
    frequency = s.ChoiceField(choices=ReportFrequency.choices, required=False)
    local_time = s.TimeField(required=False)
    weekday = s.IntegerField(min_value=0, max_value=6, required=False)
    month_day = s.IntegerField(min_value=1, max_value=28, required=False)
    period_mode = s.ChoiceField(choices=PeriodMode.choices, required=False)
    rolling_days = s.IntegerField(min_value=1, max_value=366, required=False, allow_null=True)
    is_active = s.BooleanField(required=False)
    recipient_ids = s.ListField(child=s.UUIDField(), max_length=MAX_RECIPIENTS, required=False)

    def validate_recipient_ids(self, values):
        if len(set(values)) != len(values):
            raise s.ValidationError("Duplicate recipients are not allowed.")
        return values


class ScheduleCreateSerializer(ScheduleFieldsSerializer):
    template_id = s.UUIDField()
    name = s.CharField(max_length=150)
    format = s.ChoiceField(choices=ReportFormat.choices)
    frequency = s.ChoiceField(choices=ReportFrequency.choices)
    local_time = s.TimeField()
    recipient_ids = s.ListField(child=s.UUIDField(), max_length=MAX_RECIPIENTS, default=list)


class PaginationQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, required=False)


class TemplateQuerySerializer(PaginationQuerySerializer):
    is_active = s.BooleanField(required=False)
    report_type = s.ChoiceField(choices=ReportType.choices, required=False)
    audience = s.ChoiceField(choices=ReportAudience.choices, required=False)
    client_id = s.UUIDField(required=False)


class ScheduleQuerySerializer(PaginationQuerySerializer):
    template_id = s.UUIDField(required=False)
    is_active = s.BooleanField(required=False)


class RunQuerySerializer(PaginationQuerySerializer):
    status = s.ChoiceField(choices=ReportStatus.choices, required=False)
    report_type = s.ChoiceField(choices=ReportType.choices, required=False)
    client_id = s.UUIDField(required=False)
    campaign_id = s.UUIDField(required=False)
    template_id = s.UUIDField(required=False)
    schedule_id = s.UUIDField(required=False)


class EmptySerializer(StrictSerializer):
    pass


class TemplateOutputSerializer(s.Serializer):
    id = s.UUIDField()
    name = s.CharField()
    report_type = s.CharField()
    audience = s.CharField()
    client_id = s.UUIDField(allow_null=True)
    campaign_id = s.UUIDField(allow_null=True)
    config = s.JSONField()
    revision = s.IntegerField()
    is_active = s.BooleanField()
    created_at = s.DateTimeField()
    updated_at = s.DateTimeField()


class RunOutputSerializer(s.Serializer):
    id = s.UUIDField()
    name = s.CharField()
    report_type = s.CharField()
    audience = s.CharField()
    client_id = s.UUIDField(allow_null=True)
    campaign_id = s.UUIDField(allow_null=True)
    date_from = s.DateField()
    date_to = s.DateField()
    format = s.CharField()
    status = s.CharField()
    progress = s.IntegerField()
    file_size = s.IntegerField()
    file_sha256 = s.CharField()
    expires_at = s.DateTimeField(allow_null=True)
    created_at = s.DateTimeField()
    finished_at = s.DateTimeField(allow_null=True)


class InternalRunOutputSerializer(RunOutputSerializer):
    template_id = s.UUIDField()
    template_revision = s.IntegerField()
    schedule_id = s.UUIDField(allow_null=True)
    scheduled_for = s.DateTimeField(allow_null=True)
    attempts = s.IntegerField()
    manual_retries = s.IntegerField()
    error_code = s.CharField()


class ScheduleOutputSerializer(s.Serializer):
    id = s.UUIDField()
    template_id = s.UUIDField()
    name = s.CharField()
    format = s.CharField()
    frequency = s.CharField()
    timezone_name = s.CharField()
    local_time = s.TimeField()
    weekday = s.IntegerField()
    month_day = s.IntegerField()
    period_mode = s.CharField()
    rolling_days = s.IntegerField(allow_null=True)
    is_active = s.BooleanField()
    next_run_at = s.DateTimeField(allow_null=True)
    last_run_at = s.DateTimeField(allow_null=True)
    last_error = s.CharField()
    created_at = s.DateTimeField()
    updated_at = s.DateTimeField()


class AttemptOutputSerializer(s.Serializer):
    number = s.IntegerField()
    status = s.CharField()
    started_at = s.DateTimeField()
    finished_at = s.DateTimeField(allow_null=True)
    error_code = s.CharField()
