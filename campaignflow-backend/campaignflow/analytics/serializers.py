from collections.abc import Mapping
from datetime import timedelta

from rest_framework import serializers as s

from .constants import CURRENCY_CODES, MONEY_DIGITS, MONEY_PLACES, RATE_DIGITS, MAX_METRIC_COUNT, MAX_REPORT_DAYS, MAX_PAGE_SIZE
from .enums import ExpenseKind, PerformanceGrain
from .models import FinanceSettings, ExpenseCategory, Expense, MemberHourlyRate, TaskLaborCost, PerformanceRecord, FinanceRevision
from .utils import performance_kpis, json_safe


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


def money_field(**kwargs):
    return s.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, min_value=0, **kwargs)


def count_field():
    return s.IntegerField(min_value=0, max_value=MAX_METRIC_COUNT, required=False, allow_null=True)


class ConfigureFinanceSerializer(StrictSerializer):
    currency = s.ChoiceField(choices=CURRENCY_CODES)
    confirm_existing_budgets = s.BooleanField(default=False)


class CategoryCreateSerializer(StrictSerializer):
    code = s.SlugField(max_length=80)
    name = s.CharField(max_length=150)
    kind = s.ChoiceField(choices=ExpenseKind.choices)


class CategoryUpdateSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1)
    name = s.CharField(max_length=150)


class ArchiveSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=1)


class BudgetUpdateSerializer(StrictSerializer):
    expected_revision = s.IntegerField(min_value=0)
    budget_total = s.DecimalField(max_digits=12, decimal_places=2, min_value=0, allow_null=True)


class ExpenseFieldsSerializer(StrictSerializer):
    category_id = s.UUIDField(required=False)
    task_id = s.UUIDField(required=False, allow_null=True)
    content_item_id = s.UUIDField(required=False, allow_null=True)
    external_reference = s.CharField(max_length=150, required=False, allow_blank=True)
    title = s.CharField(max_length=255, required=False)
    description = s.CharField(max_length=10000, required=False, allow_blank=True)
    planned_amount = money_field(required=False, allow_null=True)
    actual_amount = money_field(required=False, allow_null=True)
    planned_on = s.DateField(required=False, allow_null=True)
    incurred_on = s.DateField(required=False, allow_null=True)


class ExpenseCreateSerializer(ExpenseFieldsSerializer):
    campaign_id = s.UUIDField()
    request_key = s.UUIDField()
    category_id = s.UUIDField()
    title = s.CharField(max_length=255)


class ExpenseUpdateSerializer(ExpenseFieldsSerializer):
    expected_revision = s.IntegerField(min_value=1)


class HourlyRateInputSerializer(StrictSerializer):
    member_id = s.UUIDField()
    expected_revision = s.IntegerField(min_value=0)
    hourly_rate = s.DecimalField(max_digits=RATE_DIGITS, decimal_places=MONEY_PLACES, min_value=0, allow_null=True)
    effective_from = s.DateField(required=False)


class CaptureLaborSerializer(StrictSerializer):
    task_id = s.UUIDField()
    confirm_existing_hours = s.BooleanField(default=False)


class PerformanceFieldsSerializer(StrictSerializer):
    impressions = count_field()
    reach = count_field()
    clicks = count_field()
    engagements = count_field()
    conversions = count_field()
    ad_spend = money_field(required=False, allow_null=True)
    revenue = money_field(required=False, allow_null=True)
    attributed_cost = money_field(required=False, allow_null=True)


class PerformanceCreateSerializer(PerformanceFieldsSerializer):
    campaign_id = s.UUIDField()
    grain = s.ChoiceField(choices=PerformanceGrain.choices)
    date = s.DateField()
    platform_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)
    utm_version_id = s.UUIDField(required=False)

    def validate(self, attrs):
        required = {PerformanceGrain.CAMPAIGN: set(), PerformanceGrain.PLATFORM: {"platform_id"}, PerformanceGrain.CONTENT: {"content_item_id"}, PerformanceGrain.UTM: {"utm_version_id"}}[attrs["grain"]]
        present = set(attrs) & {"platform_id", "content_item_id", "utm_version_id"}
        if present != required:
            raise s.ValidationError("Provide only the dimension ID required by the selected grain.")
        return attrs


class PerformanceUpdateSerializer(PerformanceFieldsSerializer):
    expected_revision = s.IntegerField(min_value=1)


class PageQuerySerializer(StrictSerializer):
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=MAX_PAGE_SIZE, required=False)


class ScopeQuerySerializer(PageQuerySerializer):
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)


class DateQuerySerializer(ScopeQuerySerializer):
    date_from = s.DateField(required=False)
    date_to = s.DateField(required=False)

    def validate(self, attrs):
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if start is not None and end is not None and end < start:
            raise s.ValidationError({"date_to": "End date must be on or after start date."})
        return attrs


class CategoryListSerializer(PageQuerySerializer):
    is_archived = s.BooleanField(default=False)
    search = s.CharField(max_length=150, required=False, allow_blank=True)


class ExpenseListSerializer(DateQuerySerializer):
    category_id = s.UUIDField(required=False)
    task_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)
    kind = s.ChoiceField(choices=ExpenseKind.choices, required=False)
    date_basis = s.ChoiceField(choices=("planned", "actual"), default="actual")
    is_archived = s.BooleanField(default=False)
    search = s.CharField(max_length=255, required=False, allow_blank=True)
    ordering = s.ChoiceField(choices=("created_at", "-created_at", "planned_on", "-planned_on", "incurred_on", "-incurred_on", "title", "-title"), default="-created_at")


class RateListSerializer(PageQuerySerializer):
    member_id = s.UUIDField(required=False)


class LaborListSerializer(ScopeQuerySerializer):
    task_id = s.UUIDField(required=False)
    member_id = s.UUIDField(required=False)


class PerformanceListSerializer(DateQuerySerializer):
    grain = s.ChoiceField(choices=PerformanceGrain.choices, required=False)
    platform_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)
    utm_version_id = s.UUIDField(required=False)
    is_archived = s.BooleanField(default=False)


class PerformanceSummarySerializer(DateQuerySerializer):
    grain = s.ChoiceField(choices=PerformanceGrain.choices, default=PerformanceGrain.CAMPAIGN)
    platform_id = s.UUIDField(required=False)
    content_item_id = s.UUIDField(required=False)
    utm_version_id = s.UUIDField(required=False)
    grouping = s.ChoiceField(choices=("day", "week", "month"), default="day")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if bool(start) != bool(end):
            raise s.ValidationError("Provide both date_from and date_to or omit both.")
        if start and (end - start).days + 1 > MAX_REPORT_DAYS:
            raise s.ValidationError("Maximum report range is 366 days.")
        if attrs["grain"] == PerformanceGrain.CAMPAIGN and set(attrs) & {"platform_id", "content_item_id", "utm_version_id"}:
            raise s.ValidationError("Campaign-grain summaries cannot filter lower-level dimensions.")
        if attrs["grain"] == PerformanceGrain.PLATFORM and set(attrs) & {"content_item_id", "utm_version_id"}:
            raise s.ValidationError("Platform-grain summaries cannot filter content or UTM versions.")
        if attrs["grain"] == PerformanceGrain.CONTENT and "utm_version_id" in attrs:
            raise s.ValidationError("Content-grain summaries cannot filter UTM versions.")
        return attrs


class BudgetListSerializer(ScopeQuerySerializer):
    search = s.CharField(max_length=255, required=False, allow_blank=True)


class SettingsOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    created_by_id = s.ReadOnlyField()
    class Meta:
        model = FinanceSettings
        fields = ("id", "workspace_id", "currency", "created_by_id", "created_at")
        read_only_fields = fields


class CategoryOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    class Meta:
        model = ExpenseCategory
        fields = ("id", "workspace_id", "code", "name", "kind", "revision", "is_archived", "archived_at", "created_at", "updated_at")
        read_only_fields = fields


class ExpenseOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    category_id = s.UUIDField()
    task_id = s.UUIDField(allow_null=True)
    content_item_id = s.UUIDField(allow_null=True)
    created_by_id = s.ReadOnlyField()
    updated_by_id = s.ReadOnlyField()
    class Meta:
        model = Expense
        fields = ("id", "workspace_id", "campaign_id", "client_id", "category_id", "task_id", "content_item_id", "request_key", "external_reference", "title", "description", "currency", "planned_amount", "actual_amount", "planned_on", "incurred_on", "revision", "is_archived", "archived_at", "created_by_id", "updated_by_id", "created_at", "updated_at")
        read_only_fields = fields


class RateOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    class Meta:
        model = MemberHourlyRate
        fields = ("id", "workspace_id", "member_id", "member_user_id", "currency", "hourly_rate", "effective_from", "revision", "created_at")
        read_only_fields = fields


class LaborOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    task_id = s.UUIDField()
    rate_id = s.UUIDField()
    pinned_member_id = s.UUIDField(source="rate.member_id")
    is_current = s.SerializerMethodField()
    class Meta:
        model = TaskLaborCost
        fields = ("id", "workspace_id", "campaign_id", "client_id", "task_id", "rate_id", "pinned_member_id", "assignee_id_snapshot", "currency", "hourly_rate", "estimated_hours", "actual_hours", "estimated_cost", "actual_cost", "revision", "baseline_confirmed", "is_current", "created_at", "updated_at")
        read_only_fields = fields

    def get_is_current(self, obj):
        return obj.task.estimated_hours == obj.estimated_hours and obj.task.actual_hours == obj.actual_hours


class PerformanceOutputSerializer(s.ModelSerializer):
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    platform_id = s.UUIDField(allow_null=True)
    content_item_id = s.UUIDField(allow_null=True)
    utm_version_id = s.UUIDField(allow_null=True)
    kpis = s.SerializerMethodField()
    class Meta:
        model = PerformanceRecord
        fields = ("id", "workspace_id", "campaign_id", "client_id", "platform_id", "content_item_id", "utm_version_id", "grain", "date", "currency", "impressions", "reach", "clicks", "engagements", "conversions", "ad_spend", "revenue", "attributed_cost", "kpis", "revision", "is_archived", "archived_at", "created_at", "updated_at")
        read_only_fields = fields

    def get_kpis(self, obj):
        return json_safe(performance_kpis({key: getattr(obj, key) for key in ("impressions", "clicks", "engagements", "conversions", "ad_spend", "revenue", "attributed_cost")}))


class FinanceRevisionOutputSerializer(s.ModelSerializer):
    campaign_id = s.UUIDField(allow_null=True)
    client_id = s.UUIDField(allow_null=True)
    created_by_id = s.ReadOnlyField()
    class Meta:
        model = FinanceRevision
        fields = ("id", "campaign_id", "client_id", "target_type", "resource_id", "revision", "action", "payload", "created_by_id", "created_at")
        read_only_fields = fields


class ExpenseSummarySerializer(DateQuerySerializer):
    category_id = s.UUIDField(required=False)
    grouping = s.ChoiceField(choices=("day", "week", "month"), default="month")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if bool(start) != bool(end):
            raise s.ValidationError("Provide both date_from and date_to or omit both.")
        if start and (end - start).days + 1 > MAX_REPORT_DAYS:
            raise s.ValidationError("Maximum report range is 366 days.")
        return attrs
