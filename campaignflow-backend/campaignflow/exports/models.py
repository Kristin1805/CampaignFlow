import uuid

from django.conf import settings
from django.db import models

from campaignflow.exports.enums import ExportFormat, ExportStatus, ExportType


class ExportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="export_jobs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_exports")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="export_jobs", null=True, blank=True)
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="export_jobs", null=True, blank=True)

    export_type = models.CharField(max_length=30, choices=ExportType.choices)
    export_format = models.CharField(max_length=10, choices=ExportFormat.choices)
    status = models.CharField(max_length=20, choices=ExportStatus.choices, default=ExportStatus.PENDING)

    columns = models.JSONField(default=list, blank=True)
    filters = models.JSONField(default=dict, blank=True)
    selected_ids = models.JSONField(default=list, blank=True)
    worksheets = models.JSONField(default=list, blank=True)
    search = models.CharField(max_length=255, blank=True, default="")
    ordering = models.JSONField(default=list, blank=True)
    timezone_name = models.CharField(max_length=64, default="UTC")

    progress = models.PositiveSmallIntegerField(default=0)
    total_records = models.PositiveBigIntegerField(default=0)
    processed_records = models.PositiveBigIntegerField(default=0)

    storage_key = models.CharField(max_length=500, blank=True, default="")
    filename = models.CharField(max_length=255, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)

    error_code = models.CharField(max_length=100, blank=True, default="")
    error_message = models.CharField(max_length=500, blank=True, default="")

    execution_token = models.UUIDField(null=True, blank=True, editable=False)
    celery_task_id = models.CharField(max_length=255, blank=True, default="")
    attempts = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(fields=["workspace", "-created_at"], name="export_workspace_created_idx"),
            models.Index(fields=["workspace", "status"], name="export_workspace_status_idx"),
            models.Index(fields=["status", "expires_at"], name="export_status_expiry_idx"),
            models.Index(fields=["requested_by", "-created_at"], name="export_user_created_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(progress__gte=0, progress__lte=100), name="export_valid_progress"),
            models.CheckConstraint(condition=models.Q(processed_records__lte=models.F("total_records")), name="export_valid_record_count"),
        ]

    def __str__(self):
        return f"{self.export_type} - {self.export_format} - {self.status}"