import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError, ObjectDoesNotExist
from django.core.validators import MinValueValidator
from django.db import models

from campaignflow.tasks.enums import TaskPriority, TaskStatus


class Task(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.CASCADE, related_name="tasks", db_index=False)
    assignee = models.ForeignKey("organization.WorkspaceMember", on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_tasks", db_index=False)
    required_skill = models.ForeignKey("organization.Skill", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks", db_index=False)

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=TaskStatus.choices, default=TaskStatus.BACKLOG)
    priority = models.CharField(max_length=20, choices=TaskPriority.choices, default=TaskPriority.MEDIUM)

    estimated_hours = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])
    actual_hours = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])

    planned_start = models.DateTimeField(null=True, blank=True)
    planned_end = models.DateTimeField(null=True, blank=True)
    latest_start_at = models.DateTimeField(null=True, blank=True)
    is_critical = models.BooleanField(default=False)
    slack_hours = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]

        indexes = [
            models.Index(fields=['campaign', 'due_at', 'id'], name='task_campaign_due_idx'),
            models.Index(fields=["campaign", "status"], name="task_campaign_status_idx"),
            models.Index(fields=["campaign", "created_at", "id"], name="task_campaign_created_idx"),
            models.Index(fields=["assignee", "status"], name="task_assignee_status_idx"),
            models.Index(fields=["required_skill", "status"], name="task_skill_status_idx"),
            models.Index(fields=["planned_start", "planned_end"], name="task_planned_range_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(estimated_hours__gte=0), name="task_estimated_nonnegative"),
            models.CheckConstraint(condition=models.Q(actual_hours__gte=0), name="task_actual_nonnegative"),
            models.CheckConstraint(condition=models.Q(planned_start__isnull=True) | models.Q(planned_end__isnull=True) | models.Q(planned_end__gte=models.F("planned_start")), name="task_valid_planned_range"),
            models.CheckConstraint(condition=models.Q(status__in=TaskStatus.values), name="task_valid_status"),
            models.CheckConstraint(condition=models.Q(priority__in=TaskPriority.values), name="task_valid_priority"),
        ]

    def validate_planned_dates(self, errors):
        if self.planned_start is not None and self.planned_end is not None:
            if self.planned_start > self.planned_end:
                errors["planned_end"] = "End date must be on or after start date."

    def validate_assignee_workspace(self, errors):
        if not self.assignee_id or not self.campaign_id:
            return

        try:
            assignee = self.assignee
            campaign = self.campaign
        except ObjectDoesNotExist:
            return

        if assignee.workspace_id != campaign.workspace_id:
            errors["assignee"] = "Assignee must belong to the campaign workspace."

    def clean(self):
        super().clean()

        errors = {}

        self.validate_planned_dates(errors)
        self.validate_assignee_workspace(errors)

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class TaskDependency(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="dependencies", db_index=False)
    depends_on_task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="dependents")
    lag_hours = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0.00"))])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["task", "depends_on_task"], name="unique_task_dependency"),
            models.CheckConstraint(condition=~models.Q(task_id=models.F("depends_on_task_id")), name="prevent_task_self_dependency"),
            models.CheckConstraint(condition=models.Q(lag_hours__gte=0), name="task_dependency_lag_nonnegative"),
        ]

    def clean(self):
        super().clean()

        if not self.task_id or not self.depends_on_task_id:
            return

        if self.task_id == self.depends_on_task_id:
            raise ValidationError({"depends_on_task": "A task cannot depend on itself."})

        try:
            task = self.task
            depends_on_task = self.depends_on_task
        except ObjectDoesNotExist:
            return

        if task.campaign_id != depends_on_task.campaign_id:
            raise ValidationError({"depends_on_task": "Both tasks must belong to the same campaign."})

    def __str__(self):
        return f"{self.task_id} depends on {self.depends_on_task_id}"


class TaskStatusHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="status_history", db_index=False)
    previous_status = models.CharField(max_length=30, choices=TaskStatus.choices)
    new_status = models.CharField(max_length=30, choices=TaskStatus.choices)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="task_status_changes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

        indexes = [
            models.Index(fields=["task", "created_at", "id"], name="task_status_history_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(previous_status__in=TaskStatus.values), name="task_history_valid_previous"),
            models.CheckConstraint(condition=models.Q(new_status__in=TaskStatus.values), name="task_history_valid_new"),
        ]

    def __str__(self):
        return f"{self.task_id}: {self.previous_status} -> {self.new_status}"


class TaskActivityType(models.TextChoices):
    CREATED = "task_created", "Task Created"
    UPDATED = "task_updated", "Task Updated"
    ASSIGNED = "task_assigned", "Task Assigned"
    STATUS_CHANGED = "status_changed", "Status Changed"

    DEPENDENCY_ADDED = "dependency_added", "Dependency Added"
    DEPENDENCY_REMOVED = "dependency_removed", "Dependency Removed"

    COMMENT_ADDED = "comment_added", "Comment Added"
    COMMENT_UPDATED = "comment_updated", "Comment Updated"
    COMMENT_DELETED = "comment_deleted", "Comment Deleted"

    ATTACHMENT_UPLOADED = "attachment_uploaded", "Attachment Uploaded"
    ATTACHMENT_DELETED = "attachment_deleted", "Attachment Deleted"

    APPROVAL_REQUESTED = "approval_requested", "Approval Requested"
    APPROVAL_APPROVED = "approval_approved", "Approval Approved"
    APPROVAL_CHANGES_REQUESTED = "approval_changes_requested", "Approval Changes Requested"
    APPROVAL_CANCELLED = "approval_cancelled", "Approval Cancelled"

class TaskComment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="comments", db_index=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="task_comments")
    content = models.TextField(max_length=5000)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]

        indexes = [
            models.Index(fields=["task", "created_at", "id"], name="task_comment_history_idx"),
            models.Index(fields=["task", "created_at", "id"], condition=models.Q(is_deleted=False), name="task_active_comments_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(is_deleted=False, deleted_at__isnull=True) | models.Q(is_deleted=True, deleted_at__isnull=False), name="task_comment_delete_state"),
        ]

    def __str__(self):
        return f"Comment {self.id} on task {self.task_id}"


class TaskActivity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="activities", db_index=False)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="task_activities")
    action = models.CharField(max_length=40, choices=TaskActivityType.choices)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

        indexes = [
            models.Index(fields=["task", "created_at", "id"], name="task_activity_history_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(action__in=TaskActivityType.values), name="task_activity_valid_action"),
        ]

    def __str__(self):
        return f"{self.action} on task {self.task_id}"

