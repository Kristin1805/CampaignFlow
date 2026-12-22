import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .enums import ImportTarget, ImportStatus, ImportAction


class ImportJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="import_jobs")
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="import_jobs")
    client = models.ForeignKey("clients.Client", null=True, blank=True, on_delete=models.PROTECT, related_name="import_jobs")
    # Keep historical identifiers even if a document table is legitimately removed.
    document_id = models.UUIDField(null=True, blank=True)
    table_id = models.UUIDField(null=True, blank=True)
    target = models.CharField(max_length=30, choices=ImportTarget.choices)
    status = models.CharField(max_length=20, choices=ImportStatus.choices, default=ImportStatus.DRAFT)
    source_filename = models.CharField(max_length=255)
    source_key = models.CharField(max_length=500, unique=True)
    source_sha256 = models.CharField(max_length=64)
    source_size = models.PositiveBigIntegerField()
    file_type = models.CharField(max_length=5)
    sheets = models.JSONField(default=list)
    config = models.JSONField(default=dict)
    preview_revision = models.PositiveBigIntegerField(default=0)
    # Digest of the executable plan (including target versions), verified on commit.
    plan_digest = models.CharField(max_length=64, blank=True, default="")
    target_schema_revision = models.PositiveBigIntegerField(null=True, blank=True)
    summary = models.JSONField(default=dict)
    error = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_import_jobs")
    executed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="executed_import_jobs")
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cancelled_import_jobs")
    queued_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workspace", "-created_at", "-id"], name="imp_ws_history_idx"),
            models.Index(fields=["workspace", "campaign", "-created_at"], name="imp_campaign_history_idx"),
            models.Index(fields=["status", "queued_at", "id"], name="imp_queue_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(target__in=ImportTarget.values), name="imp_target_valid"),
            models.CheckConstraint(condition=Q(status__in=ImportStatus.values), name="imp_status_valid"),
            models.CheckConstraint(condition=Q(source_size__gt=0), name="imp_size_positive"),
            models.CheckConstraint(condition=Q(file_type__in=["xlsx", "csv"]), name="imp_file_type_valid"),
            models.CheckConstraint(
                condition=Q(target=ImportTarget.DOCUMENT_ROWS, document_id__isnull=False, table_id__isnull=False)
                | (~Q(target=ImportTarget.DOCUMENT_ROWS) & Q(document_id__isnull=True, table_id__isnull=True)),
                name="imp_document_target_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status=ImportStatus.QUEUED) | Q(queued_at__isnull=False, executed_by__isnull=False),
                name="imp_queue_valid",
            ),
            models.CheckConstraint(
                condition=~Q(status__in=[ImportStatus.COMPLETED, ImportStatus.FAILED, ImportStatus.CANCELLED]) | Q(finished_at__isnull=False),
                name="imp_finished_valid",
            ),
        ]


class ImportRow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    preview_revision = models.PositiveBigIntegerField()
    row_number = models.PositiveIntegerField()
    raw_values = models.JSONField(default=dict)
    payload = models.JSONField(default=dict)
    action = models.CharField(max_length=20, choices=ImportAction.choices)
    match_key = models.CharField(max_length=64, blank=True, default="")
    target_id = models.UUIDField(null=True, blank=True)
    expected_version = models.CharField(max_length=100, blank=True, default="")
    errors = models.JSONField(default=dict)
    result_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["row_number", "id"]
        constraints = [
            models.UniqueConstraint(fields=["job", "preview_revision", "row_number"], name="imp_row_revision_unique"),
            models.CheckConstraint(condition=Q(row_number__gte=1, preview_revision__gte=1), name="imp_row_number_valid"),
            models.CheckConstraint(condition=Q(action__in=ImportAction.values), name="imp_row_action_valid"),
            models.CheckConstraint(condition=~Q(action=ImportAction.UPDATE) | Q(target_id__isnull=False), name="imp_update_target_valid"),
        ]
        indexes = [
            models.Index(fields=["job", "preview_revision", "action", "row_number"], name="imp_row_action_idx"),
        ]
