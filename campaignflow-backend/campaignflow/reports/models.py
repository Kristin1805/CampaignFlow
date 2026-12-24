import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q, F
from django.utils import timezone
from .enums import ReportType, ReportAudience, ReportFormat, ReportStatus, ReportFrequency, PeriodMode, AttemptStatus


class ReportTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="report_templates", db_index=False)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, null=True, blank=True, related_name="report_templates")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, null=True, blank=True, related_name="report_templates")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_report_templates")
    name = models.CharField(max_length=150)
    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    audience = models.CharField(max_length=12, choices=ReportAudience.choices)
    config = models.JSONField(default=dict)
    revision = models.PositiveBigIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["workspace", "is_active", "name", "id"], name="rpt_template_scope_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(report_type__in=ReportType.values), name="rpt_template_type_valid"),
            models.CheckConstraint(condition=Q(audience__in=ReportAudience.values), name="rpt_template_audience_valid"),
            models.CheckConstraint(condition=Q(audience="internal") | Q(client__isnull=False), name="rpt_template_client_needed"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="rpt_template_revision_valid"),
        ]


class ReportSchedule(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey("reports.ReportTemplate", on_delete=models.PROTECT, related_name="schedules")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_report_schedules")
    name = models.CharField(max_length=150)
    format = models.CharField(max_length=8, choices=ReportFormat.choices)
    frequency = models.CharField(max_length=12, choices=ReportFrequency.choices)
    timezone_name = models.CharField(max_length=64)
    local_time = models.TimeField()
    weekday = models.PositiveSmallIntegerField(default=0)
    month_day = models.PositiveSmallIntegerField(default=1)
    period_mode = models.CharField(max_length=20, choices=PeriodMode.choices, default=PeriodMode.PREVIOUS_PERIOD)
    rolling_days = models.PositiveSmallIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    next_run_at = models.DateTimeField(null=True, blank=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["next_run_at", "id"], condition=Q(is_active=True), name="rpt_sched_due_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(format__in=ReportFormat.values), name="rpt_sched_format_valid"),
            models.CheckConstraint(condition=Q(frequency__in=ReportFrequency.values), name="rpt_sched_freq_valid"),
            models.CheckConstraint(condition=Q(weekday__lte=6, month_day__gte=1, month_day__lte=28), name="rpt_sched_day_valid"),
            models.CheckConstraint(condition=Q(period_mode="previous_period", rolling_days__isnull=True) | Q(period_mode="rolling_days", rolling_days__gte=1, rolling_days__lte=366, rolling_days__isnull=False), name="rpt_sched_period_valid"),
            models.CheckConstraint(condition=Q(is_active=True, next_run_at__isnull=False) | Q(is_active=False, next_run_at__isnull=True), name="rpt_sched_next_valid"),
        ]


class ReportScheduleRecipient(models.Model):
    id = models.BigAutoField(primary_key=True)
    schedule = models.ForeignKey("reports.ReportSchedule", on_delete=models.CASCADE, related_name="recipients")
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="report_schedule_recipients")
    granted_as_guest = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["schedule", "member"], name="rpt_sched_recipient_uniq")]


class ReportRun(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="report_runs", db_index=False)
    template = models.ForeignKey("reports.ReportTemplate", on_delete=models.PROTECT, related_name="runs")
    template_revision = models.PositiveBigIntegerField()
    schedule = models.ForeignKey("reports.ReportSchedule", on_delete=models.PROTECT, null=True, blank=True, related_name="runs")
    scheduled_for = models.DateTimeField(null=True, blank=True)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, null=True, blank=True, related_name="report_runs")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, null=True, blank=True, related_name="report_runs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_reports")
    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    audience = models.CharField(max_length=12, choices=ReportAudience.choices)
    name = models.CharField(max_length=150)
    config = models.JSONField(default=dict)
    date_from = models.DateField()
    date_to = models.DateField()
    format = models.CharField(max_length=8, choices=ReportFormat.choices)
    request_id = models.UUIDField()
    request_hash = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=ReportStatus.choices, default=ReportStatus.QUEUED)
    progress = models.PositiveSmallIntegerField(default=0)
    attempts = models.PositiveSmallIntegerField(default=0)
    cycle_attempts = models.PositiveSmallIntegerField(default=0)
    manual_retries = models.PositiveSmallIntegerField(default=0)
    available_at = models.DateTimeField(default=timezone.now)
    claim_id = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    storage_key = models.CharField(max_length=500, default="", blank=True, editable=False)
    file_sha256 = models.CharField(max_length=64, default="", blank=True, editable=False)
    file_size = models.PositiveBigIntegerField(default=0)
    expires_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workspace", "-created_at", "-id"], name="rpt_run_ws_date_idx"),
            models.Index(fields=["workspace", "status", "-created_at"], name="rpt_run_ws_status_idx"),
            models.Index(fields=["available_at", "id"], condition=Q(status="queued"), name="rpt_run_queue_idx"),
            models.Index(fields=["lease_until", "id"], condition=Q(status="running"), name="rpt_run_lease_idx"),
            models.Index(fields=["expires_at", "id"], condition=Q(status="ready"), name="rpt_run_expiry_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "request_id"], name="rpt_workspace_request_uniq"),
            models.UniqueConstraint(fields=["schedule", "scheduled_for"], condition=Q(schedule__isnull=False), name="rpt_schedule_slot_uniq"),
            models.CheckConstraint(condition=Q(schedule__isnull=True, scheduled_for__isnull=True) | Q(schedule__isnull=False, scheduled_for__isnull=False), name="rpt_run_schedule_pair"),
            models.CheckConstraint(condition=Q(date_from__lte=F("date_to")), name="rpt_run_date_valid"),
            models.CheckConstraint(condition=Q(report_type__in=ReportType.values, audience__in=ReportAudience.values, format__in=ReportFormat.values, status__in=ReportStatus.values), name="rpt_run_choices_valid"),
            models.CheckConstraint(condition=Q(audience="internal") | Q(client__isnull=False), name="rpt_run_client_needed"),
            models.CheckConstraint(condition=Q(progress__lte=100), name="rpt_run_progress_valid"),
            models.CheckConstraint(condition=Q(status="running", claim_id__isnull=False, lease_until__isnull=False) | (~Q(status="running") & Q(claim_id__isnull=True, lease_until__isnull=True)), name="rpt_run_claim_valid"),
            models.CheckConstraint(condition=Q(status__in=["ready", "failed", "cancelled", "expired"], finished_at__isnull=False) | Q(status__in=["queued", "running"], finished_at__isnull=True), name="rpt_run_finished_valid"),
            models.CheckConstraint(condition=~Q(status="ready") | (Q(progress=100, file_size__gt=0, expires_at__isnull=False) & ~Q(storage_key="") & ~Q(file_sha256="")), name="rpt_run_file_valid"),
        ]


class ReportRecipient(models.Model):
    id = models.BigAutoField(primary_key=True)
    run = models.ForeignKey("reports.ReportRun", on_delete=models.CASCADE, related_name="recipients")
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="report_recipients")
    granted_as_guest = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "member"], name="rpt_run_recipient_uniq")]
        indexes = [models.Index(fields=["member", "run"], name="rpt_recipient_member_idx")]


class ReportRunCampaign(models.Model):
    id = models.BigAutoField(primary_key=True)
    run = models.ForeignKey("reports.ReportRun", on_delete=models.CASCADE, related_name="scope_campaigns")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="reported_in_runs")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "campaign"], name="rpt_scope_campaign_uniq")]


class ReportSnapshot(models.Model):
    run = models.OneToOneField("reports.ReportRun", on_delete=models.CASCADE, primary_key=True, related_name="snapshot")
    payload = models.JSONField()
    sha256 = models.CharField(max_length=64)
    schema_version = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(default=timezone.now)

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Report snapshots cannot be modified.")
        return super().save(*args, **kwargs)


class ReportAttempt(models.Model):
    id = models.BigAutoField(primary_key=True)
    run = models.ForeignKey("reports.ReportRun", on_delete=models.CASCADE, related_name="attempt_history")
    claim_id = models.UUIDField(unique=True)
    number = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=16, choices=AttemptStatus.choices, default=AttemptStatus.RUNNING)
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["run", "number"], name="rpt_attempt_number_uniq"),
            models.CheckConstraint(condition=Q(status__in=AttemptStatus.values), name="rpt_attempt_status_valid"),
            models.CheckConstraint(condition=Q(status="running", finished_at__isnull=True) | (~Q(status="running") & Q(finished_at__isnull=False)), name="rpt_attempt_finished_valid"),
        ]
