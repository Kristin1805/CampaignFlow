from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from campaignflow.approvals.models import TaskApproval, ApprovalStatus
from campaignflow.approvals.permissions import TaskApprovalPermission
from campaignflow.approvals.selectors import TaskApprovalSelector
from campaignflow.approvals.constants import (
    APPROVAL_MESSAGE_MAX_LENGTH,
    APPROVAL_DECISION_CONFIG,
    APPROVAL_DECISION_UPDATE_FIELDS,
    APPROVAL_CANCELLATION_UPDATE_FIELDS,
    APPROVAL_SUBMISSION_TASK_STATUS,
    APPROVAL_PENDING_TASK_STATUS,
)

from campaignflow.organization.selectors import WorkspaceSelector
from campaignflow.tasks.models import TaskActivityType
from campaignflow.tasks.selectors import TaskSelector
from campaignflow.tasks.services import CampaignRevisionService, TaskActivityService, TaskStatusService


class TaskApprovalService:
    MESSAGE_MAX_LENGTH = APPROVAL_MESSAGE_MAX_LENGTH
    DECISION_CONFIG = APPROVAL_DECISION_CONFIG

    @classmethod
    def validate_message(cls, message, field="message", required=False):
        if not isinstance(message, str):
            raise ValidationError({field: "Must be a string."})

        message = message.strip()

        if required and not message:
            raise ValidationError({field: "This field is required."})

        if len(message) > cls.MESSAGE_MAX_LENGTH:
            raise ValidationError({
                field: f"Cannot exceed {cls.MESSAGE_MAX_LENGTH} characters.",
            })

        return message

    @staticmethod
    def validate_actor(*, workspace, membership, user):
        TaskApprovalPermission.require_valid_membership(
            membership=membership,
            workspace_id=workspace.id,
            user=user,
        )

        current_membership = WorkspaceSelector.get_membership(workspace_id=workspace.id, user=user)

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        TaskApprovalPermission.require_valid_membership(
            membership=current_membership,
            workspace_id=workspace.id,
            user=user,
        )

        return current_membership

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
        reviewer = TaskApprovalSelector.get_reviewer(workspace=workspace, reviewer_id=reviewer_id)

        if reviewer is None:
            raise ValidationError({"reviewer_id": "Active workspace reviewer not found."})

        if not TaskApprovalPermission.can_review(reviewer):
            raise ValidationError({
                "reviewer_id": "This workspace member cannot review tasks.",
            })

        if task.assignee_id == reviewer.id:
            raise ValidationError({"reviewer_id": "The task assignee cannot review their own task."})

        return reviewer

    @staticmethod
    def get_locked_task(*, workspace, task_id):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Task approval locking requires an active transaction.")

        campaign_id = TaskSelector.get_campaign_id(workspace=workspace, task_id=task_id)

        if campaign_id is None:
            raise NotFound("Task not found.")

        CampaignRevisionService.lock_campaign(workspace=workspace, campaign_id=campaign_id)

        task = TaskApprovalSelector.get_task(workspace=workspace, task_id=task_id, for_update=True)

        if task is None:
            raise NotFound("Task not found.")

        if task.campaign_id != campaign_id:
            raise ValidationError({
                "task": "The task campaign has changed. Please retry.",
            })

        return task

    @classmethod
    def get_locked_approval(cls, *, workspace, task_id, approval_id):
        task = cls.get_locked_task(workspace=workspace, task_id=task_id)

        approval = TaskApprovalSelector.get_approval_for_update(
            workspace=workspace,
            task_id=task.id,
            approval_id=approval_id,
        )

        if approval is None:
            raise NotFound("Approval not found.")

        return task, approval

    @staticmethod
    def validate_pending_approval(*, task, approval):
        if approval.task_id != task.id:
            raise ValidationError({
                "approval": "The approval does not belong to this task.",
            })

        if approval.status != ApprovalStatus.PENDING:
            raise ValidationError({
                "approval": "This approval has already been processed.",
            })

        if task.status != APPROVAL_PENDING_TASK_STATUS:
            raise ValidationError({
                "status": "Task is not currently in review.",
            })

    @classmethod
    def get_locked_pending_approval(cls, *, workspace, task_id, approval_id):
        task, approval = cls.get_locked_approval(workspace=workspace, task_id=task_id, approval_id=approval_id)

        cls.validate_pending_approval(task=task, approval=approval)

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
    def _create_approval(cls, *, task, requested_by, reviewer, message):
        approval = TaskApproval(
            task=task,
            requested_by=requested_by,
            reviewer=reviewer,
            submission_message=message,
        )

        cls.validate_approval(approval)

        try:
            with transaction.atomic():
                approval.save(force_insert=True)
        except IntegrityError as exc:
            if TaskApprovalSelector.has_pending_approval(task=task):
                raise ValidationError({
                    "approval": "A pending approval already exists.",
                }) from exc

            raise

        return approval

    @classmethod
    @transaction.atomic
    def submit_for_review(cls, *, workspace, task_id, requested_by, membership, reviewer_id, submission_message=""):
        membership = cls.validate_actor(workspace=workspace, membership=membership, user=requested_by)

        message = cls.validate_message(submission_message, "submission_message")
        task = cls.get_locked_task(workspace=workspace, task_id=task_id)

        membership = cls.validate_actor(workspace=workspace, membership=membership, user=requested_by)

        TaskApprovalPermission.require_submit(membership=membership, task=task)

        if task.status != APPROVAL_SUBMISSION_TASK_STATUS:
            raise ValidationError({
                "status": "Only in-progress tasks can be submitted for review.",
            })

        if TaskApprovalSelector.has_pending_approval(task=task):
            raise ValidationError({
                "approval": "A pending approval already exists.",
            })

        reviewer = cls.get_reviewer(workspace=workspace, reviewer_id=reviewer_id, task=task)

        approval = cls._create_approval(
            task=task,
            requested_by=requested_by,
            reviewer=reviewer,
            message=message,
        )

        TaskStatusService.change_status(
            workspace=workspace, task_id=task.id, new_status=APPROVAL_PENDING_TASK_STATUS,
            changed_by=requested_by, approval_context=True,
        )

        cls.record_activity(
            task=task, approval=approval, actor=requested_by,
            action=TaskActivityType.APPROVAL_REQUESTED,
        )

        return approval

    @classmethod
    def _apply_decision(cls, *, workspace, task, approval, user, new_status, comment):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval decisions require an active transaction.")

        cls.validate_pending_approval(task=task, approval=approval)

        if new_status not in cls.DECISION_CONFIG:
            raise ValidationError({
                "status": "Invalid approval decision.",
            })

        task_status, activity_type = cls.DECISION_CONFIG[new_status]
        previous_status = approval.status
        now = timezone.now()

        approval.status = new_status
        approval.decision_comment = comment
        approval.decided_by = user

        if new_status == ApprovalStatus.CANCELLED:
            approval.cancelled_at = now
            update_fields = APPROVAL_CANCELLATION_UPDATE_FIELDS
        else:
            approval.decided_at = now
            update_fields = APPROVAL_DECISION_UPDATE_FIELDS

        cls.validate_approval(approval)
        approval.save(update_fields=update_fields)

        TaskStatusService.change_status(
            workspace=workspace, task_id=task.id, new_status=task_status,
            changed_by=user, approval_context=True,
        )

        extra_metadata = None

        if new_status == ApprovalStatus.CHANGES_REQUESTED:
            extra_metadata = {"decision_comment": comment}
        elif new_status == ApprovalStatus.CANCELLED:
            extra_metadata = {"reason": comment}

        cls.record_activity(
            task=task, approval=approval, actor=user, action=activity_type,
            previous_status=previous_status, extra_metadata=extra_metadata,
        )

        return approval

    @classmethod
    def _execute_decision(cls, *, workspace, task_id, approval_id, user, membership, new_status, comment):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval decisions require an active transaction.")

        if new_status not in cls.DECISION_CONFIG:
            raise ValidationError({
                "status": "Invalid approval decision.",
            })

        membership = cls.validate_actor(workspace=workspace, membership=membership, user=user)

        field = "reason" if new_status == ApprovalStatus.CANCELLED else "decision_comment"
        required = new_status == ApprovalStatus.CHANGES_REQUESTED

        comment = cls.validate_message(comment, field, required=required)

        task, approval = cls.get_locked_approval(workspace=workspace, task_id=task_id, approval_id=approval_id)

        membership = cls.validate_actor(workspace=workspace, membership=membership, user=user)

        if new_status == ApprovalStatus.CANCELLED:
            TaskApprovalPermission.require_cancel(
                membership=membership, approval=approval, user=user,
            )
        else:
            TaskApprovalPermission.require_decision(
                membership=membership, approval=approval, user=user,
            )

        cls.validate_pending_approval(task=task, approval=approval)

        return cls._apply_decision(
            workspace=workspace, task=task, approval=approval,
            user=user, new_status=new_status, comment=comment,
        )

    @classmethod
    def process_decision(cls, *, workspace, task, approval, user, new_status, comment):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval decisions require an active transaction.")

        membership = TaskApprovalPermission.get_membership(workspace_id=workspace.id, user=user)

        return cls._execute_decision(
            workspace=workspace, task_id=task.id, approval_id=approval.id,
            user=user, membership=membership, new_status=new_status, comment=comment,
        )

    @classmethod
    @transaction.atomic
    def approve(cls, *, workspace, task_id, approval_id, user, membership, decision_comment=""):
        return cls._execute_decision(
            workspace=workspace, task_id=task_id, approval_id=approval_id,
            user=user, membership=membership, new_status=ApprovalStatus.APPROVED,
            comment=decision_comment,
        )

    @classmethod
    @transaction.atomic
    def request_changes(cls, *, workspace, task_id, approval_id, user, membership, decision_comment):
        return cls._execute_decision(
            workspace=workspace, task_id=task_id, approval_id=approval_id,
            user=user, membership=membership, new_status=ApprovalStatus.CHANGES_REQUESTED,
            comment=decision_comment,
        )

    @classmethod
    @transaction.atomic
    def cancel(cls, *, workspace, task_id, approval_id, user, membership, reason=""):
        return cls._execute_decision(
            workspace=workspace, task_id=task_id, approval_id=approval_id,
            user=user, membership=membership, new_status=ApprovalStatus.CANCELLED,
            comment=reason,
        )