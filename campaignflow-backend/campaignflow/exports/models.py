import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .enums import ExportFormat, ExportStatus


class ExportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="export_jobs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="export_jobs")
    # Retain historical scoping identifiers without protecting source records from deletion.
    campaign_id = models.UUIDField(null=True, blank=True)
    client_id = models.UUIDField(null=True, blank=True)
    request_key = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    format = models.CharField(max_length=10, choices=ExportFormat.choices)
    status = models.CharField(max_length=20, choices=ExportStatus.choices, default=ExportStatus.PENDING)
    config = models.JSONField(default=dict)
    timezone_name = models.CharField(max_length=64)
    expiry_hours = models.PositiveSmallIntegerField()
    attempts = models.PositiveSmallIntegerField(default=0)
    run_token = models.UUIDField(null=True, blank=True, editable=False)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    rows_processed = models.PositiveIntegerField(default=0)
    rows_estimated = models.PositiveIntegerField(default=0)
    sheets_completed = models.PositiveSmallIntegerField(default=0)
    summary = models.JSONField(default=dict)
    # Maps every included campaign UUID to its client UUID (or null).
    scope_manifest = models.JSONField(default=dict)
    error = models.CharField(max_length=1000, blank=True, default="")
    storage_key = models.CharField(max_length=500, null=True, blank=True, unique=True)
    filename = models.CharField(max_length=255, blank=True, default="")
    file_size = models.PositiveBigIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True, default="")
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workspace", "requested_by", "-created_at", "-id"], name="exp_owner_history_idx"),
            models.Index(fields=["status", "heartbeat_at", "created_at"], name="exp_job_queue_idx"),
            models.Index(fields=["status", "expires_at"], name="exp_job_expire_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "requested_by", "request_key"], name="exp_request_key_uniq"),
            models.CheckConstraint(condition=Q(format__in=ExportFormat.values), name="exp_format_valid"),
            models.CheckConstraint(condition=Q(status__in=ExportStatus.values), name="exp_status_valid"),
            models.CheckConstraint(condition=Q(expiry_hours__gte=1, expiry_hours__lte=720), name="exp_expiry_valid"),
            models.CheckConstraint(
                condition=Q(status=ExportStatus.PROCESSING, run_token__isnull=False, heartbeat_at__isnull=False)
                | (~Q(status=ExportStatus.PROCESSING) & Q(run_token__isnull=True)), name="exp_run_token_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status=ExportStatus.COMPLETED)
                | Q(storage_key__isnull=False, file_size__gt=0, expires_at__isnull=False, finished_at__isnull=False),
                name="exp_completed_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=[ExportStatus.COMPLETED, ExportStatus.FAILED, ExportStatus.CANCELLED, ExportStatus.EXPIRED])
                | Q(finished_at__isnull=False), name="exp_terminal_valid",
            ),
        ]
