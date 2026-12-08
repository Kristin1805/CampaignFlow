from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from campaignflow.approvals.models import TaskApproval, ApprovalStatus
from campaignflow.approvals.permissions import TaskApprovalPermission
from campaignflow.approvals.selectors import TaskApprovalSelector
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import TaskActivityType
from campaignflow.tasks.selectors import TaskSelector
from campaignflow.tasks.services import CampaignRevisionService, TaskActivityService, TaskStatusService


class TaskApprovalService:
    MESSAGE_MAX_LENGTH = 5000

    DECISION_CONFIG = {
        ApprovalStatus.APPROVED: (TaskStatus.APPROVED, TaskActivityType.APPROVAL_APPROVED),
        ApprovalStatus.CHANGES_REQUESTED: (TaskStatus.CHANGES_REQUESTED, TaskActivityType.APPROVAL_CHANGES_REQUESTED),
        ApprovalStatus.CANCELLED: (TaskStatus.IN_PROGRESS, TaskActivityType.APPROVAL_CANCELLED),
    }

    @classmethod
    def validate_message(cls, message, field="message", required=False):
        if not isinstance(message, str):
            raise ValidationError({field: "Must be a string."})

        message = message.strip()

        if required and not message:
            raise ValidationError({field: "This field is required."})

        if len(message) > cls.MESSAGE_MAX_LENGTH:
            raise ValidationError({field: f"Cannot exceed {cls.MESSAGE_MAX_LENGTH} characters."})

        return message

    @staticmethod
    def validate_actor(*, workspace, membership, user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Active authentication required.")

        if membership is None or membership.workspace_id != workspace.id or membership.user_id != user.id:
            raise PermissionDenied("Invalid workspace membership.")

    @staticmethod
    def validate_approval(approval):
        try:
            approval.full_clean()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @staticmethod
    def get_reviewer(*, workspace, reviewer_id, task):
        reviewer = WorkspaceMember.objects.select_related("user").filter(id=reviewer_id, workspace=workspace, user__is_active=True).first()

        if reviewer is None:
            raise ValidationError({"reviewer_id": "Active workspace reviewer not found."})

        if reviewer.role == WorkspaceMember.Role.GUEST:
            raise ValidationError({"reviewer_id": "Guests cannot review tasks."})

        if task.assignee_id == reviewer.id:
            raise ValidationError({"reviewer_id": "The task assignee cannot review their own task."})

        return reviewer

    @staticmethod
    def get_locked_task(*, workspace, task_id):
        campaign_id = TaskSelector.get_campaign_id(workspace=workspace, task_id=task_id)

        if campaign_id is None:
            raise NotFound("Task not found.")

        CampaignRevisionService.lock_campaign(workspace=workspace, campaign_id=campaign_id)

        task = TaskApprovalSelector.get_task(workspace=workspace, task_id=task_id, for_update=True)

        if task is None:
            raise NotFound("Task not found.")

        return task

    @classmethod
    def get_locked_pending_approval(cls, *, workspace, task_id, approval_id):
        task = cls.get_locked_task(workspace=workspace, task_id=task_id)

        approval = TaskApproval.objects.select_for_update(of=("self",)).filter(id=approval_id, task_id=task.id).first()

        if approval is None:
            raise NotFound("Approval not found.")

        if approval.status != ApprovalStatus.PENDING:
            raise ValidationError({"approval": "This approval has already been processed."})

        if task.status != TaskStatus.IN_REVIEW:
            raise ValidationError({"status": "Task is not currently in review."})

        return task, approval

    @staticmethod
    def record_activity(*, task, approval, actor, action, previous_status=None, extra_metadata=None):
        metadata = {
            "approval_id": str(approval.id),
            "reviewer_id": str(approval.reviewer_id),
            "previous_status": previous_status,
            "new_status": approval.status,
        }

        if extra_metadata:
            metadata.update(extra_metadata)

        TaskActivityService.record(task=task, actor=actor, action=action, metadata=metadata)

    @classmethod
    @transaction.atomic
    def submit_for_review(cls, *, workspace, task_id, requested_by, membership, reviewer_id, submission_message=""):
        cls.validate_actor(workspace=workspace, membership=membership, user=requested_by)

        message = cls.validate_message(submission_message, "submission_message")
        task = cls.get_locked_task(workspace=workspace, task_id=task_id)

        TaskApprovalPermission.require_submit(membership=membership, task=task)

        if task.status != TaskStatus.IN_PROGRESS:
            raise ValidationError({"status": "Only in-progress tasks can be submitted for review."})

        if TaskApprovalSelector.get_pending_approval(task=task) is not None:
            raise ValidationError({"approval": "A pending approval already exists."})

        reviewer = cls.get_reviewer(workspace=workspace, reviewer_id=reviewer_id, task=task)

        approval = TaskApproval(task=task, requested_by=requested_by, reviewer=reviewer, submission_message=message)

        cls.validate_approval(approval)
        approval.save(force_insert=True)

        TaskStatusService.change_status(workspace=workspace, task_id=task.id, new_status=TaskStatus.IN_REVIEW, changed_by=requested_by, approval_context=True)

        cls.record_activity(task=task, approval=approval, actor=requested_by, action=TaskActivityType.APPROVAL_REQUESTED)

        return approval

    @classmethod
    def process_decision(cls, *, workspace, task, approval, user, new_status, comment):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval decisions require an active transaction.")

        if approval.status != ApprovalStatus.PENDING:
            raise ValidationError({"approval": "This approval has already been processed."})

        if new_status not in cls.DECISION_CONFIG:
            raise ValidationError({"status": "Invalid approval decision."})

        task_status, activity_type = cls.DECISION_CONFIG[new_status]
        previous_status = approval.status
        now = timezone.now()

        approval.status = new_status
        approval.decision_comment = comment
        approval.decided_by = user

        update_fields = ["status", "decision_comment", "decided_by"]

        if new_status == ApprovalStatus.CANCELLED:
            approval.cancelled_at = now
            update_fields.append("cancelled_at")
        else:
            approval.decided_at = now
            update_fields.append("decided_at")

        cls.validate_approval(approval)
        approval.save(update_fields=update_fields)

        TaskStatusService.change_status(workspace=workspace, task_id=task.id, new_status=task_status, changed_by=user, approval_context=True)

        extra_metadata = None

        if new_status == ApprovalStatus.CHANGES_REQUESTED:
            extra_metadata = {"decision_comment": comment}
        elif new_status == ApprovalStatus.CANCELLED:
            extra_metadata = {"reason": comment}

        cls.record_activity(task=task, approval=approval, actor=user, action=activity_type, previous_status=previous_status, extra_metadata=extra_metadata)

        return approval

    @classmethod
    @transaction.atomic
    def approve(cls, *, workspace, task_id, approval_id, user, membership, decision_comment=""):
        cls.validate_actor(workspace=workspace, membership=membership, user=user)

        comment = cls.validate_message(decision_comment, "decision_comment")
        task, approval = cls.get_locked_pending_approval(workspace=workspace, task_id=task_id, approval_id=approval_id)

        TaskApprovalPermission.require_decision(membership=membership, approval=approval, user=user)

        return cls.process_decision(workspace=workspace, task=task, approval=approval, user=user, new_status=ApprovalStatus.APPROVED, comment=comment)

    @classmethod
    @transaction.atomic
    def request_changes(cls, *, workspace, task_id, approval_id, user, membership, decision_comment):
        cls.validate_actor(workspace=workspace, membership=membership, user=user)

        comment = cls.validate_message(decision_comment, "decision_comment", required=True)
        task, approval = cls.get_locked_pending_approval(workspace=workspace, task_id=task_id, approval_id=approval_id)

        TaskApprovalPermission.require_decision(membership=membership, approval=approval, user=user)

        return cls.process_decision(workspace=workspace, task=task, approval=approval, user=user, new_status=ApprovalStatus.CHANGES_REQUESTED, comment=comment)

    @classmethod
    @transaction.atomic
    def cancel(cls, *, workspace, task_id, approval_id, user, membership, reason=""):
        cls.validate_actor(workspace=workspace, membership=membership, user=user)

        comment = cls.validate_message(reason, "reason")
        task, approval = cls.get_locked_pending_approval(workspace=workspace, task_id=task_id, approval_id=approval_id)

        TaskApprovalPermission.require_cancel(membership=membership, approval=approval, user=user)

        return cls.process_decision(workspace=workspace, task=task, approval=approval, user=user, new_status=ApprovalStatus.CANCELLED, comment=comment)