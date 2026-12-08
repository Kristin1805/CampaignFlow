import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from django.db.models import Q


class ApprovalStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    CHANGES_REQUESTED = "changes_requested", "Changes Requested"
    CANCELLED = "cancelled", "Cancelled"


class TaskApproval(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="approvals", db_index=False)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_task_approvals")
    reviewer = models.ForeignKey("organization.WorkspaceMember", on_delete=models.PROTECT, related_name="assigned_task_approvals", db_index=False)
    status = models.CharField(max_length=30, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING)
    submission_message = models.TextField(blank=True, default="")
    decision_comment = models.TextField(blank=True, default="")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="decided_task_approvals")
    created_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["task", "-created_at", "-id"], name="approval_task_history_idx"),
            models.Index(fields=["reviewer", "status"], name="approval_reviewer_status_idx"),
            models.Index(fields=["status", "-created_at", "-id"], name="approval_status_history_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["task"], condition=Q(status=ApprovalStatus.PENDING), name="unique_pending_approval_per_task"),
            models.CheckConstraint(condition=Q(status__in=ApprovalStatus.values), name="approval_valid_status"),
            models.CheckConstraint(condition=Q(decided_at__isnull=True) | Q(decided_at__gte=models.F("created_at")), name="approval_valid_decision_date"),
            models.CheckConstraint(condition=Q(cancelled_at__isnull=True) | Q(cancelled_at__gte=models.F("created_at")), name="approval_valid_cancel_date"),
            models.CheckConstraint(condition=Q(decided_at__isnull=True) | Q(cancelled_at__isnull=True), name="approval_exclusive_end_dates"),
        ]

    def __str__(self):
        return f"{self.task_id} - {self.status}"

    def clean(self):
        super().clean()
        self.validate_reviewer_workspace()
        self.validate_lifecycle_dates()

    def validate_reviewer_workspace(self):
        if not self.task_id or not self.reviewer_id:
            return

        try:
            workspace_id = self.task.campaign.workspace_id
            reviewer_workspace_id = self.reviewer.workspace_id
        except ObjectDoesNotExist:
            return

        if reviewer_workspace_id != workspace_id:
            raise ValidationError({"reviewer": "The reviewer must belong to the task workspace."})

    def validate_lifecycle_dates(self):
        errors = {}

        if self.decided_at is not None and self.cancelled_at is not None:
            errors["cancelled_at"] = "An approval cannot be both decided and cancelled."

        if self.created_at is not None:
            if self.decided_at is not None and self.decided_at < self.created_at:
                errors["decided_at"] = "Decision date cannot be earlier than creation date."

            if self.cancelled_at is not None and self.cancelled_at < self.created_at:
                errors["cancelled_at"] = "Cancellation date cannot be earlier than creation date."

        if errors:
            raise ValidationError(errors)