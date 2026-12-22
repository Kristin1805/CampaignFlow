import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models, transaction
from django.db.models import Q, F
from django.utils import timezone

from .enums import ApprovalTargetType, ApprovalStageType, ApprovalPolicy, ApprovalRequestStatus, ApprovalStageStatus, ApprovalDecisionType, ApprovalReviewerStatus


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
            models.CheckConstraint(condition=Q(decided_at__isnull=True) | Q(decided_at__gte=F("created_at")), name="approval_valid_decision_date"),
            models.CheckConstraint(condition=Q(cancelled_at__isnull=True) | Q(cancelled_at__gte=F("created_at")), name="approval_valid_cancel_date"),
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


class ClientReviewerAccess(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, related_name="reviewer_access", db_index=False)
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.PROTECT, related_name="client_reviewer_access", db_index=False)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="granted_client_reviewer_access")
    is_active = models.BooleanField(default=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["client", "is_active"], name="appr_access_client_idx"),
            models.Index(fields=["member", "is_active"], name="appr_access_member_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["client", "member"], name="appr_unique_client_member"),
            models.CheckConstraint(condition=Q(is_active=True, revoked_at__isnull=True) | Q(is_active=False, revoked_at__isnull=False), name="appr_access_valid_state"),
        ]

    def __str__(self):
        return f"{self.client_id} - {self.member_id}"

    def clean(self):
        super().clean()

        if not self.client_id or not self.member_id:
            return

        try:
            if self.client.workspace_id != self.member.workspace_id:
                raise ValidationError({"member": "The reviewer must belong to the client workspace."})
        except ObjectDoesNotExist:
            return


class ApprovalWorkflow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="approval_workflows", db_index=False)
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, null=True, blank=True, related_name="approval_workflows")
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    target_type = models.CharField(max_length=20, choices=ApprovalTargetType.choices)
    revision = models.PositiveBigIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_approval_workflows")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [
            models.Index(fields=["workspace", "target_type", "is_active"], name="appr_workflow_scope_idx"),
            models.Index(fields=["workspace", "name", "id"], name="appr_workflow_name_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(target_type__in=ApprovalTargetType.values), name="appr_workflow_target_valid"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="appr_workflow_revision_valid"),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()

        if not self.client_id or not self.workspace_id:
            return

        try:
            if self.client.workspace_id != self.workspace_id:
                raise ValidationError({"client": "The client must belong to the workflow workspace."})
        except ObjectDoesNotExist:
            return


class ApprovalWorkflowStage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workflow = models.ForeignKey("approvals.ApprovalWorkflow", on_delete=models.CASCADE, related_name="stages", db_index=False)
    name = models.CharField(max_length=150)
    position = models.PositiveIntegerField()
    stage_type = models.CharField(max_length=20, choices=ApprovalStageType.choices, default=ApprovalStageType.INTERNAL)
    policy = models.CharField(max_length=10, choices=ApprovalPolicy.choices, default=ApprovalPolicy.ALL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["workflow", "position"], name="appr_workflow_stage_position"),
            models.CheckConstraint(condition=Q(position__gte=1), name="appr_wf_stage_position_valid"),
            models.CheckConstraint(condition=Q(stage_type__in=ApprovalStageType.values), name="appr_wf_stage_type_valid"),
            models.CheckConstraint(condition=Q(policy__in=ApprovalPolicy.values), name="appr_wf_stage_policy_valid"),
        ]

    def __str__(self):
        return f"{self.workflow_id} - {self.position} - {self.name}"


class ApprovalWorkflowStageReviewer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stage = models.ForeignKey("approvals.ApprovalWorkflowStage", on_delete=models.CASCADE, related_name="reviewers", db_index=False)
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.PROTECT, related_name="workflow_review_assignments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["stage", "member"], name="appr_unique_wf_stage_reviewer"),
        ]

    def __str__(self):
        return f"{self.stage_id} - {self.member_id}"

    def clean(self):
        super().clean()

        if not self.stage_id or not self.member_id:
            return

        try:
            if self.stage.workflow.workspace_id != self.member.workspace_id:
                raise ValidationError({"member": "The reviewer must belong to the workflow workspace."})
        except ObjectDoesNotExist:
            return


class ImmutableApprovalRequestQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Approval requests must be transitioned by the approval service.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Approval requests must be transitioned by the approval service.")

    def delete(self):
        raise ValidationError("Approval request history cannot be deleted.")

    def bulk_create(self, objs, batch_size=None, ignore_conflicts=False,
                    update_conflicts=False, update_fields=None, unique_fields=None):
        raise ValidationError("Approval requests must be created by the approval service.")


class ApprovalRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.PROTECT, related_name="approval_requests", db_index=False)
    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.PROTECT, related_name="approval_requests")
    client = models.ForeignKey("clients.Client", on_delete=models.PROTECT, null=True, blank=True, related_name="approval_requests")
    workflow = models.ForeignKey("approvals.ApprovalWorkflow", on_delete=models.PROTECT, related_name="requests")
    workflow_name = models.CharField(max_length=150)
    workflow_revision = models.PositiveBigIntegerField()
    target_type = models.CharField(max_length=20, choices=ApprovalTargetType.choices)

    content_item = models.ForeignKey("content.ContentItem", on_delete=models.PROTECT, null=True, blank=True, related_name="approval_requests", db_index=False)
    content_snapshot = models.JSONField(null=True, blank=True)
    content_snapshot_hash = models.CharField(max_length=64, blank=True, default="")
    content_snapshot_schema_version = models.PositiveSmallIntegerField(null=True, blank=True)
    # NULL is permitted only for document requests and historical content
    # requests created before revision tracking was introduced.
    content_revision = models.PositiveBigIntegerField(null=True, blank=True, editable=False)

    document = models.ForeignKey("documents.Document", on_delete=models.PROTECT, null=True, blank=True, related_name="approval_requests", db_index=False)
    document_version = models.ForeignKey("documents.DocumentVersion", on_delete=models.PROTECT, null=True, blank=True, related_name="approval_requests")

    previous_request = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="resubmissions")

    status = models.CharField(max_length=30, choices=ApprovalRequestStatus.choices, default=ApprovalRequestStatus.PENDING)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="submitted_approval_requests")
    submission_message = models.TextField(blank=True, default="")
    cancellation_reason = models.TextField(blank=True, default="")
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="cancelled_approval_requests")

    created_at = models.DateTimeField(default=timezone.now, editable=False)
    completed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ImmutableApprovalRequestQuerySet.as_manager()

    RUNTIME_UPDATE_FIELDS = frozenset({
        "status", "completed_at", "cancelled_by", "cancelled_by_id",
        "cancellation_reason", "updated_at",
    })

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workspace", "status", "-created_at", "-id"], name="appr_request_status_idx"),
            models.Index(fields=["workspace", "-created_at", "-id"], name="appr_request_history_idx"),
            models.Index(fields=["content_item", "-created_at", "-id"], name="appr_request_content_idx"),
            models.Index(fields=["document", "-created_at", "-id"], name="appr_request_document_idx"),
            models.Index(fields=["client", "status"], name="appr_request_client_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(target_type__in=ApprovalTargetType.values), name="appr_request_target_valid"),
            models.CheckConstraint(condition=Q(status__in=ApprovalRequestStatus.values), name="appr_request_status_valid"),
            models.CheckConstraint(condition=Q(workflow_revision__gte=1), name="appr_request_wf_rev_valid"),
            models.CheckConstraint(
                condition=(
                    Q(target_type=ApprovalTargetType.CONTENT, content_item__isnull=False, content_snapshot__isnull=False, content_snapshot_schema_version__gte=1, document__isnull=True, document_version__isnull=True)
                    & Q(content_snapshot_schema_version__isnull=False)
                    & ~Q(content_snapshot_hash="")
                ) | Q(target_type=ApprovalTargetType.DOCUMENT, content_item__isnull=True, content_snapshot__isnull=True, content_snapshot_hash="", content_snapshot_schema_version__isnull=True, document__isnull=False, document_version__isnull=False),
                name="appr_request_target_exclusive",
            ),
            models.CheckConstraint(
                condition=Q(content_revision__isnull=True) | Q(
                    target_type=ApprovalTargetType.CONTENT, content_revision__gte=1,
                ),
                name="appr_request_content_revision_valid",
            ),
            models.UniqueConstraint(fields=["content_item"], condition=Q(content_item__isnull=False, status__in=[ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS]), name="appr_unique_active_content"),
            models.UniqueConstraint(fields=["document"], condition=Q(document__isnull=False, status__in=[ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS]), name="appr_unique_active_document"),
            models.CheckConstraint(
                condition=Q(status__in=[ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS], completed_at__isnull=True) | Q(status__in=[ApprovalRequestStatus.APPROVED, ApprovalRequestStatus.CHANGES_REQUESTED, ApprovalRequestStatus.CANCELLED, ApprovalRequestStatus.SUPERSEDED], completed_at__isnull=False),
                name="appr_request_completion_valid",
            ),
            models.CheckConstraint(condition=Q(completed_at__isnull=True) | Q(completed_at__gte=F("created_at")), name="appr_request_end_date_valid"),
            models.CheckConstraint(condition=Q(status=ApprovalRequestStatus.CANCELLED, cancelled_by__isnull=False) | (~Q(status=ApprovalRequestStatus.CANCELLED) & Q(cancelled_by__isnull=True)), name="appr_request_cancel_actor"),
            models.CheckConstraint(condition=Q(previous_request__isnull=True) | ~Q(previous_request=F("id")), name="appr_request_not_self"),
        ]

    def __str__(self):
        return f"{self.target_type} - {self.id} - {self.status}"

    @property
    def is_active(self):
        return self.status in (ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS)

    def clean(self):
        super().clean()
        self.validate_scope()
        self.validate_target()
        self.validate_previous_request()

    def save(self, *args, **kwargs):
        if self._state.adding:
            if self.target_type == ApprovalTargetType.CONTENT:
                if type(self.content_revision) is not int or self.content_revision < 1:
                    raise ValidationError({"content_revision": "A submitted content revision is required."})
            elif self.content_revision is not None:
                raise ValidationError({"content_revision": "Document requests cannot have a content revision."})
            kwargs["force_insert"] = True
        else:
            fields = kwargs.get("update_fields")
            if fields is None or not set(fields) <= self.RUNTIME_UPDATE_FIELDS:
                raise ValidationError("Submitted approval data is immutable.")
            with transaction.atomic():
                previous = type(self).objects.select_for_update(of=("self",)).filter(
                    pk=self.pk,
                ).values_list("status", flat=True).first()
                if previous not in (ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS):
                    raise ValidationError("Completed approval requests are immutable.")
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Approval request history cannot be deleted.")

    def validate_scope(self):
        errors = {}

        try:
            if self.campaign_id and self.campaign.workspace_id != self.workspace_id:
                errors["campaign"] = "The campaign must belong to the approval workspace."

            if self.client_id and self.client.workspace_id != self.workspace_id:
                errors["client"] = "The client must belong to the approval workspace."

            if self.campaign_id and self.campaign.client_id != self.client_id:
                errors["client"] = "The client must match the campaign client."

            if self.workflow_id:
                if self.workflow.workspace_id != self.workspace_id:
                    errors["workflow"] = "The workflow must belong to the approval workspace."

                elif self.workflow.client_id and self.workflow.client_id != self.client_id:
                    errors["workflow"] = "The workflow does not belong to this client."

                elif self.workflow.target_type != self.target_type:
                    errors["workflow"] = "The workflow target type does not match the approval target."
        except ObjectDoesNotExist:
            pass

        if errors:
            raise ValidationError(errors)

    def validate_target(self):
        errors = {}

        try:
            if self.target_type == ApprovalTargetType.CONTENT:
                if not self.content_item_id:
                    errors["content_item"] = "A content item is required."
                elif self.content_item.campaign_id != self.campaign_id:
                    errors["content_item"] = "The content item must belong to the approval campaign."

                if not isinstance(self.content_snapshot, dict) or not self.content_snapshot:
                    errors["content_snapshot"] = "A valid content snapshot is required."

            elif self.target_type == ApprovalTargetType.DOCUMENT:
                if not self.document_id:
                    errors["document"] = "A document is required."
                elif self.document.campaign_id != self.campaign_id:
                    errors["document"] = "The document must belong to the approval campaign."

                if not self.document_version_id:
                    errors["document_version"] = "A document version is required."
                elif self.document_version.document_id != self.document_id:
                    errors["document_version"] = "The version must belong to the submitted document."
        except ObjectDoesNotExist:
            pass

        if errors:
            raise ValidationError(errors)

    def validate_previous_request(self):
        if not self.previous_request_id:
            return

        if self.previous_request_id == self.id:
            raise ValidationError({"previous_request": "An approval cannot reference itself."})

        try:
            previous = self.previous_request

            if previous.workspace_id != self.workspace_id or previous.campaign_id != self.campaign_id:
                raise ValidationError({"previous_request": "The previous approval belongs to a different scope."})

            if previous.target_type != self.target_type or previous.content_item_id != self.content_item_id or previous.document_id != self.document_id:
                raise ValidationError({"previous_request": "The previous approval must reference the same target."})
        except ObjectDoesNotExist:
            return


class ApprovalRequestStage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey("approvals.ApprovalRequest", on_delete=models.PROTECT, related_name="stages", db_index=False)
    source_stage_id = models.UUIDField()
    name = models.CharField(max_length=150)
    position = models.PositiveIntegerField()
    stage_type = models.CharField(max_length=20, choices=ApprovalStageType.choices)
    policy = models.CharField(max_length=10, choices=ApprovalPolicy.choices)
    status = models.CharField(max_length=30, choices=ApprovalStageStatus.choices, default=ApprovalStageStatus.WAITING)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        indexes = [
            models.Index(fields=["request", "status"], name="appr_runtime_stage_status_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["request", "position"], name="appr_unique_runtime_position"),
            models.UniqueConstraint(fields=["request", "source_stage_id"], name="appr_unique_source_stage"),
            models.UniqueConstraint(fields=["request"], condition=Q(status=ApprovalStageStatus.PENDING), name="appr_unique_pending_stage"),
            models.CheckConstraint(condition=Q(position__gte=1), name="appr_rt_stage_position_valid"),
            models.CheckConstraint(condition=Q(stage_type__in=ApprovalStageType.values), name="appr_rt_stage_type_valid"),
            models.CheckConstraint(condition=Q(policy__in=ApprovalPolicy.values), name="appr_rt_stage_policy_valid"),
            models.CheckConstraint(condition=Q(status__in=ApprovalStageStatus.values), name="appr_rt_stage_status_valid"),
            models.CheckConstraint(
                condition=Q(status=ApprovalStageStatus.WAITING, started_at__isnull=True, completed_at__isnull=True)
                | Q(status=ApprovalStageStatus.PENDING, started_at__isnull=False, completed_at__isnull=True)
                | Q(status__in=[ApprovalStageStatus.APPROVED, ApprovalStageStatus.CHANGES_REQUESTED], started_at__isnull=False, completed_at__isnull=False)
                | Q(status__in=[ApprovalStageStatus.CANCELLED, ApprovalStageStatus.SKIPPED], completed_at__isnull=False),
                name="appr_rt_stage_lifecycle",
            ),
            models.CheckConstraint(condition=Q(started_at__isnull=True) | Q(started_at__gte=F("created_at")), name="appr_rt_stage_start_valid"),
            models.CheckConstraint(condition=Q(completed_at__isnull=True) | Q(completed_at__gte=F("created_at")), name="appr_rt_stage_end_valid"),
            models.CheckConstraint(condition=Q(started_at__isnull=True) | Q(completed_at__isnull=True) | Q(completed_at__gte=F("started_at")), name="appr_rt_stage_date_order"),
        ]

    def __str__(self):
        return f"{self.request_id} - {self.position} - {self.status}"


class ApprovalRequestReviewer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stage = models.ForeignKey("approvals.ApprovalRequestStage", on_delete=models.PROTECT, related_name="reviewers", db_index=False)
    member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.PROTECT, related_name="approval_review_assignments", db_index=False)
    status = models.CharField(max_length=30, choices=ApprovalReviewerStatus.choices, default=ApprovalReviewerStatus.WAITING)
    activated_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["member", "status", "activated_at", "id"], name="appr_reviewer_queue_idx"),
            models.Index(fields=["stage", "status"], name="appr_reviewer_stage_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["stage", "member"], name="appr_unique_runtime_reviewer"),
            models.CheckConstraint(condition=Q(status__in=ApprovalReviewerStatus.values), name="appr_reviewer_status_valid"),
            models.CheckConstraint(
                condition=Q(status=ApprovalReviewerStatus.WAITING, activated_at__isnull=True, completed_at__isnull=True)
                | Q(status=ApprovalReviewerStatus.PENDING, activated_at__isnull=False, completed_at__isnull=True)
                | Q(status__in=[ApprovalReviewerStatus.APPROVED, ApprovalReviewerStatus.CHANGES_REQUESTED], activated_at__isnull=False, completed_at__isnull=False)
                | Q(status__in=[ApprovalReviewerStatus.CANCELLED, ApprovalReviewerStatus.SKIPPED], completed_at__isnull=False),
                name="appr_reviewer_lifecycle",
            ),
            models.CheckConstraint(condition=Q(activated_at__isnull=True) | Q(activated_at__gte=F("created_at")), name="appr_reviewer_start_valid"),
            models.CheckConstraint(condition=Q(completed_at__isnull=True) | Q(completed_at__gte=F("created_at")), name="appr_reviewer_end_valid"),
            models.CheckConstraint(condition=Q(activated_at__isnull=True) | Q(completed_at__isnull=True) | Q(completed_at__gte=F("activated_at")), name="appr_reviewer_date_order"),
        ]

    def __str__(self):
        return f"{self.stage_id} - {self.member_id} - {self.status}"

    def clean(self):
        super().clean()

        if not self.stage_id or not self.member_id:
            return

        try:
            if self.stage.request.workspace_id != self.member.workspace_id:
                raise ValidationError({"member": "The reviewer must belong to the approval workspace."})
        except ObjectDoesNotExist:
            return


class ImmutableApprovalDecisionQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Approval decisions cannot be updated.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Approval decisions cannot be updated.")

    def delete(self):
        raise ValidationError("Approval decisions cannot be deleted.")

    def bulk_create(self, objs, batch_size=None, ignore_conflicts=False, update_conflicts=False, update_fields=None, unique_fields=None):
        if ignore_conflicts or update_conflicts:
            raise ValidationError("Conflict handling is not allowed for approval decisions.")

        return super().bulk_create(objs, batch_size=batch_size)


class ApprovalDecision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reviewer = models.OneToOneField("approvals.ApprovalRequestReviewer", on_delete=models.PROTECT, related_name="decision")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="approval_decisions")
    decision = models.CharField(max_length=30, choices=ApprovalDecisionType.choices)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    objects = ImmutableApprovalDecisionQuerySet.as_manager()

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["decided_by", "-created_at", "-id"], name="appr_decision_actor_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(decision__in=ApprovalDecisionType.values), name="appr_decision_type_valid"),
            models.CheckConstraint(condition=Q(decision=ApprovalDecisionType.APPROVED) | ~Q(comment=""), name="appr_changes_require_comment"),
        ]

    def __str__(self):
        return f"{self.reviewer_id} - {self.decision}"

    def clean(self):
        super().clean()

        if self.decision == ApprovalDecisionType.CHANGES_REQUESTED and not self.comment.strip():
            raise ValidationError({"comment": "A comment is required when requesting changes."})

        if not self.reviewer_id or not self.decided_by_id:
            return

        try:
            if self.reviewer.member.user_id != self.decided_by_id:
                raise ValidationError({"decided_by": "Only the assigned reviewer can submit this decision."})
        except ObjectDoesNotExist:
            return

    def save(self, *args, **kwargs):
        if not self._state.adding or kwargs.get("force_update") or kwargs.get("update_fields") is not None:
            raise ValidationError("Approval decisions cannot be updated.")

        kwargs["force_insert"] = True

        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Approval decisions cannot be deleted.")