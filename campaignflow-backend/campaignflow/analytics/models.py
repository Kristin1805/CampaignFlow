import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.db.models.functions import Lower

from .constants import CURRENCY_CODES, MONEY_DIGITS, MONEY_PLACES, RATE_DIGITS, HOUR_DIGITS, LABOR_COST_DIGITS, MAX_METRIC_COUNT
from .enums import ExpenseKind, PerformanceGrain, RevisionTarget, RevisionAction


class ImmutableQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise TypeError("Financial history is append-only.")

    def delete(self):
        raise TypeError("Financial history is append-only.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise TypeError("Financial history is append-only.")


class ImmutableRecord(models.Model):
    objects = ImmutableQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Financial history is append-only.")
        kwargs["force_insert"] = True
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Financial history is append-only.")


class FinanceSettings(ImmutableRecord):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.OneToOneField("organization.Workspace", on_delete=models.PROTECT, related_name="finance_settings")
    currency = models.CharField(max_length=3, choices=[(code, code) for code in CURRENCY_CODES])
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_finance_settings")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(currency__in=CURRENCY_CODES), name="fin_settings_currency_valid")]


class ExpenseCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="expense_categories")
    code = models.SlugField(max_length=80)
    name = models.CharField(max_length=150)
    kind = models.CharField(max_length=20, choices=ExpenseKind.choices)
    revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_expense_categories")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_expense_categories")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "code"], name="fin_category_code_uniq"),
            models.UniqueConstraint(Lower("name"), "workspace", name="fin_category_name_uniq"),
            models.CheckConstraint(condition=Q(kind__in=ExpenseKind.values), name="fin_category_kind_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_category_rev_positive"),
            models.CheckConstraint(condition=Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False), name="fin_category_archive_valid"),
        ]
        indexes = [models.Index(fields=["workspace", "is_archived", "name"], name="fin_category_ws_idx")]


class Expense(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="campaign_expenses")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="expenses")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="expenses", null=True, blank=True)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.PROTECT, related_name="expenses")
    task = models.ForeignKey("tasks.Task", on_delete=models.PROTECT, related_name="expenses", null=True, blank=True)
    content_item = models.ForeignKey("content.ContentItem", on_delete=models.PROTECT, related_name="expenses", null=True, blank=True)
    request_key = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    external_reference = models.CharField(max_length=150, blank=True, default="")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    currency = models.CharField(max_length=3)
    planned_amount = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    actual_amount = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    planned_on = models.DateField(null=True, blank=True)
    incurred_on = models.DateField(null=True, blank=True)
    revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_expenses")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_expenses")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "request_key"], name="fin_exp_request_uniq"),
            models.UniqueConstraint(Lower("external_reference"), "campaign", condition=~Q(external_reference=""), name="fin_exp_reference_uniq"),
            models.CheckConstraint(condition=Q(task__isnull=True) | Q(content_item__isnull=True), name="fin_exp_target_valid"),
            models.CheckConstraint(condition=Q(currency__in=CURRENCY_CODES), name="fin_exp_currency_valid"),
            models.CheckConstraint(condition=Q(planned_amount__isnull=False) | Q(actual_amount__isnull=False), name="fin_exp_amount_required"),
            models.CheckConstraint(condition=Q(planned_amount__isnull=True, planned_on__isnull=True) | Q(planned_amount__gte=0, planned_amount__isnull=False, planned_on__isnull=False), name="fin_exp_planned_valid"),
            models.CheckConstraint(condition=Q(actual_amount__isnull=True, incurred_on__isnull=True) | Q(actual_amount__gte=0, actual_amount__isnull=False, incurred_on__isnull=False), name="fin_exp_actual_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_exp_rev_positive"),
            models.CheckConstraint(condition=Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False), name="fin_exp_archive_valid"),
        ]
        indexes = [
            models.Index(fields=["workspace", "is_archived", "-created_at", "-id"], name="fin_exp_ws_history_idx"),
            models.Index(fields=["campaign", "is_archived", "incurred_on"], name="fin_exp_actual_idx"),
            models.Index(fields=["campaign", "is_archived", "planned_on"], name="fin_exp_planned_idx"),
        ]


class MemberHourlyRate(ImmutableRecord):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="member_hourly_rates")
    # Keep historical identity after membership removal without blocking removal.
    member_id = models.UUIDField()
    member_user_id = models.UUIDField()
    currency = models.CharField(max_length=3)
    hourly_rate = models.DecimalField(max_digits=RATE_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    effective_from = models.DateField()
    revision = models.PositiveBigIntegerField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_member_hourly_rates")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-effective_from", "-revision"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "member_id", "revision"], name="fin_rate_member_rev_uniq"),
            models.CheckConstraint(condition=Q(hourly_rate__isnull=True) | Q(hourly_rate__gte=0), name="fin_rate_nonnegative"),
            models.CheckConstraint(condition=Q(currency__in=CURRENCY_CODES), name="fin_rate_currency_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_rate_rev_positive"),
        ]
        indexes = [models.Index(fields=["workspace", "member_id", "-effective_from", "-revision"], name="fin_rate_effective_idx")]


class TaskLaborCost(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="task_labor_costs")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="labor_costs")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="labor_costs", null=True, blank=True)
    task = models.OneToOneField("tasks.Task", on_delete=models.PROTECT, related_name="labor_cost")
    rate = models.ForeignKey(MemberHourlyRate, on_delete=models.PROTECT, related_name="task_costs")
    currency = models.CharField(max_length=3)
    hourly_rate = models.DecimalField(max_digits=RATE_DIGITS, decimal_places=MONEY_PLACES)
    assignee_id_snapshot = models.UUIDField(null=True, blank=True)
    estimated_hours = models.DecimalField(max_digits=HOUR_DIGITS, decimal_places=2)
    actual_hours = models.DecimalField(max_digits=HOUR_DIGITS, decimal_places=2)
    estimated_cost = models.DecimalField(max_digits=LABOR_COST_DIGITS, decimal_places=MONEY_PLACES)
    actual_cost = models.DecimalField(max_digits=LABOR_COST_DIGITS, decimal_places=MONEY_PLACES)
    revision = models.PositiveBigIntegerField(default=1)
    baseline_confirmed = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_labor_costs")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_labor_costs")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(hourly_rate__gte=0, estimated_hours__gte=0, actual_hours__gte=0, estimated_cost__gte=0, actual_cost__gte=0), name="fin_labor_nonnegative"),
            models.CheckConstraint(condition=Q(currency__in=CURRENCY_CODES), name="fin_labor_currency_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_labor_rev_positive"),
        ]
        indexes = [models.Index(fields=["workspace", "campaign", "-updated_at"], name="fin_labor_campaign_idx")]


class PerformanceRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="performance_records")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="performance_records")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="performance_records", null=True, blank=True)
    platform = models.ForeignKey("content.ContentPlatform", on_delete=models.PROTECT, related_name="performance_records", null=True, blank=True)
    content_item = models.ForeignKey("content.ContentItem", on_delete=models.PROTECT, related_name="performance_records", null=True, blank=True)
    utm_version = models.ForeignKey("utm.UTMLinkVersion", on_delete=models.PROTECT, related_name="performance_records", null=True, blank=True)
    grain = models.CharField(max_length=20, choices=PerformanceGrain.choices)
    dimension_key = models.UUIDField(editable=False)
    date = models.DateField()
    currency = models.CharField(max_length=3)
    impressions = models.PositiveBigIntegerField(null=True, blank=True)
    reach = models.PositiveBigIntegerField(null=True, blank=True)
    clicks = models.PositiveBigIntegerField(null=True, blank=True)
    engagements = models.PositiveBigIntegerField(null=True, blank=True)
    conversions = models.PositiveBigIntegerField(null=True, blank=True)
    ad_spend = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    revenue = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    attributed_cost = models.DecimalField(max_digits=MONEY_DIGITS, decimal_places=MONEY_PLACES, null=True, blank=True)
    revision = models.PositiveBigIntegerField(default=1)
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_performance_records")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_performance_records")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["campaign", "date", "grain", "dimension_key"], name="fin_perf_dimension_day_uniq"),
            models.CheckConstraint(condition=Q(grain=PerformanceGrain.CAMPAIGN, dimension_key=F("campaign_id"), platform__isnull=True, content_item__isnull=True, utm_version__isnull=True) | Q(grain=PerformanceGrain.PLATFORM, dimension_key=F("platform_id"), platform__isnull=False, content_item__isnull=True, utm_version__isnull=True) | Q(grain=PerformanceGrain.CONTENT, dimension_key=F("content_item_id"), platform__isnull=False, content_item__isnull=False, utm_version__isnull=True) | Q(grain=PerformanceGrain.UTM, dimension_key=F("utm_version_id"), utm_version__isnull=False), name="fin_perf_dimension_valid"),
            models.CheckConstraint(condition=Q(currency__in=CURRENCY_CODES), name="fin_perf_currency_valid"),
            models.CheckConstraint(condition=Q(impressions__isnull=True) | Q(impressions__lte=MAX_METRIC_COUNT), name="fin_perf_impressions_limit"),
            models.CheckConstraint(condition=Q(reach__isnull=True) | Q(reach__lte=MAX_METRIC_COUNT), name="fin_perf_reach_limit"),
            models.CheckConstraint(condition=Q(clicks__isnull=True) | Q(clicks__lte=MAX_METRIC_COUNT), name="fin_perf_clicks_limit"),
            models.CheckConstraint(condition=Q(engagements__isnull=True) | Q(engagements__lte=MAX_METRIC_COUNT), name="fin_perf_engagements_limit"),
            models.CheckConstraint(condition=Q(conversions__isnull=True) | Q(conversions__lte=MAX_METRIC_COUNT), name="fin_perf_conversions_limit"),
            models.CheckConstraint(condition=Q(ad_spend__isnull=True) | Q(ad_spend__gte=0), name="fin_perf_spend_nonnegative"),
            models.CheckConstraint(condition=Q(revenue__isnull=True) | Q(revenue__gte=0), name="fin_perf_revenue_nonnegative"),
            models.CheckConstraint(condition=Q(attributed_cost__isnull=True) | Q(attributed_cost__gte=0), name="fin_perf_cost_nonnegative"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_perf_rev_positive"),
            models.CheckConstraint(condition=Q(is_archived=False, archived_at__isnull=True) | Q(is_archived=True, archived_at__isnull=False), name="fin_perf_archive_valid"),
        ]
        indexes = [
            models.Index(fields=["workspace", "grain", "is_archived", "-date"], name="fin_perf_ws_grain_idx"),
            models.Index(fields=["campaign", "grain", "date"], name="fin_perf_campaign_idx"),
        ]


class FinanceRevision(ImmutableRecord):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="finance_revisions")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="finance_revisions", null=True, blank=True)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="finance_revisions", null=True, blank=True)
    target_type = models.CharField(max_length=20, choices=RevisionTarget.choices)
    resource_id = models.UUIDField()
    revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=20, choices=RevisionAction.choices)
    payload = models.JSONField(default=dict)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_finance_revisions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-revision"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "target_type", "resource_id", "revision"], name="fin_revision_resource_uniq"),
            models.CheckConstraint(condition=Q(target_type__in=RevisionTarget.values), name="fin_revision_target_valid"),
            models.CheckConstraint(condition=Q(action__in=RevisionAction.values), name="fin_revision_action_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fin_revision_positive"),
            models.CheckConstraint(condition=Q(campaign__isnull=True, client__isnull=True, target_type=RevisionTarget.CATEGORY) | Q(campaign__isnull=False) & ~Q(target_type=RevisionTarget.CATEGORY), name="fin_revision_scope_valid"),
        ]
        indexes = [models.Index(fields=["workspace", "campaign", "-created_at"], name="fin_revision_campaign_idx")]
