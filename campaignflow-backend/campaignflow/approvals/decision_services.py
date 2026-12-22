import structlog

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from campaignflow.approvals.models import (
    ApprovalDecision,
)

from campaignflow.approvals.enums import (
    ApprovalTargetType,
    ApprovalStageType,
    ApprovalDecisionType,
    ApprovalRequestStatus,
)

from campaignflow.approvals.constants import (
    APPROVAL_REQUEST_ACTIVE_STATUSES,
    APPROVAL_REVIEWER_COMPLETION_UPDATE_FIELDS,
    APPROVAL_DECISION_REVIEWER_STATUS_MAPPING,
)

from campaignflow.approvals.selectors import (
    ApprovalRequestSelector,
    ApprovalRequestStageSelector,
    ApprovalRequestReviewerSelector,
    ApprovalDecisionSelector,
)

from campaignflow.approvals.permissions import (
    ApprovalBasePermission,
    ApprovalDecisionPermission,
)

from campaignflow.approvals.validators import (
    ApprovalDecisionValidator,
    ApprovalTransitionValidator,
)

from campaignflow.approvals.snapshots import ApprovalSnapshotService
from campaignflow.approvals.request_services import ApprovalRequestService
from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService
from campaignflow.organization.selectors import WorkspaceSelector


logger = structlog.get_logger(__name__)


class ApprovalDecisionService:
    """
    Application service responsible for immutable reviewer decisions
    and sequential approval workflow progression.

    All decision mutations are executed inside a single transaction.
    Runtime workflow configuration must never be modified.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval decisions require an active transaction.")

    @staticmethod
    def validate_model(instance):
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @staticmethod
    def validate_actor(*, workspace, membership, user):
        ApprovalBasePermission.require_valid_membership(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        if not (
            ApprovalBasePermission.is_internal_member(membership)
            or ApprovalBasePermission.is_client_member(membership)
        ):
            raise PermissionDenied("This member cannot make approval decisions.")

    @classmethod
    def get_current_membership(cls, *, workspace, membership, user):
        cls.validate_actor(workspace=workspace, membership=membership, user=user)

        current_membership = WorkspaceSelector.get_membership(
            workspace_id=workspace.id, user=user,
        )

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        cls.validate_actor(
            workspace=workspace, membership=current_membership, user=user,
        )

        return current_membership

    @staticmethod
    def get_request_reference(*, workspace, request_id):
        approval_request = ApprovalRequestSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=request_id,
            include_archived=True,
            include_snapshot=False,
        )

        if approval_request is None:
            raise NotFound("Approval request not found.")

        return approval_request

    @staticmethod
    def get_target_id(approval_request):
        if approval_request.target_type == ApprovalTargetType.CONTENT:
            return approval_request.content_item_id

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            return approval_request.document_id

        raise ValidationError({"target_type": "Unsupported approval target type."})

    @classmethod
    def get_locked_request(cls, *, workspace, request_id):
        cls.require_atomic_transaction()

        approval_request = ApprovalRequestSelector.get_for_update(
            workspace_id=workspace.id,
            request_id=request_id,
            include_archived=True,
            include_snapshot=True,
        )

        if approval_request is None:
            raise NotFound("Approval request not found.")

        return approval_request

    @classmethod
    def get_locked_stage(cls, *, workspace, approval_request, stage_id):
        cls.require_atomic_transaction()

        stage = ApprovalRequestStageSelector.get_for_update(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            stage_id=stage_id,
            include_archived=True,
        )

        if stage is None:
            raise NotFound("Approval stage not found.")

        return stage

    @classmethod
    def get_locked_reviewer(cls, *, workspace, approval_request, stage, membership):
        cls.require_atomic_transaction()

        reviewer = ApprovalRequestReviewerSelector.get_for_member(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            stage_id=stage.id,
            member_id=membership.id,
            include_archived=True,
            for_update=True,
        )

        if reviewer is None:
            raise NotFound("Reviewer assignment not found.")

        return reviewer

    @classmethod
    def get_locked_context(cls, *, workspace, request_id, stage_id, membership):
        cls.require_atomic_transaction()

        reference = cls.get_request_reference(
            workspace=workspace, request_id=request_id,
        )

        target_id = cls.get_target_id(reference)

        if target_id is None:
            raise ValidationError({"approval_request": "Approval target is missing."})

        campaign, client, target = ApprovalRequestService.get_locked_target_context(
            workspace=workspace,
            target_type=reference.target_type,
            target_id=target_id,
        )

        approval_request = cls.get_locked_request(
            workspace=workspace, request_id=request_id,
        )

        if approval_request.target_type != reference.target_type:
            raise ValidationError({"approval_request": "Approval target type has changed."})

        if cls.get_target_id(approval_request) != target.id:
            raise ValidationError({"approval_request": "Approval target has changed."})

        if approval_request.campaign_id != campaign.id:
            raise ValidationError({"approval_request": "Approval campaign has changed."})

        current_client_id = client.id if client is not None else None

        if approval_request.client_id != current_client_id:
            raise ValidationError({"approval_request": "Approval client scope has changed."})

        stage = cls.get_locked_stage(
            workspace=workspace, approval_request=approval_request, stage_id=stage_id,
        )

        reviewer = cls.get_locked_reviewer(
            workspace=workspace,
            approval_request=approval_request,
            stage=stage,
            membership=membership,
        )

        return approval_request, stage, reviewer, target

    @staticmethod
    def get_existing_decision(*, workspace, approval_request, reviewer):
        return ApprovalDecisionSelector.get_for_reviewer(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            reviewer_id=reviewer.id,
            include_archived=True,
        )

    @classmethod
    def validate_existing_decision(cls, *, workspace, approval_request, reviewer, user, decision, comment):
        existing_decision = cls.get_existing_decision(
            workspace=workspace, approval_request=approval_request, reviewer=reviewer,
        )

        if existing_decision is None:
            return None

        ApprovalDecisionValidator.validate_existing_decision(
            existing_decision=existing_decision,
            actor_id=user.id,
            decision=decision,
            comment=comment,
        )

        return existing_decision

    @staticmethod
    def validate_current_target(*, workspace, approval_request, target):
        # The snapshot service owns freshness for both target types.
        # Reject unsupported targets explicitly before dispatch.
        if approval_request.target_type not in (
            ApprovalTargetType.CONTENT, ApprovalTargetType.DOCUMENT,
        ):
            raise ValidationError({"target_type": "Unsupported approval target type."})

        ApprovalSnapshotService.require_current_target(
            workspace=workspace,
            approval_request=approval_request,
            content_item=target if approval_request.target_type == ApprovalTargetType.CONTENT else None,
            document=target if approval_request.target_type == ApprovalTargetType.DOCUMENT else None,
        )

    @classmethod
    def _create_decision(cls, *, workspace, approval_request, reviewer, user, decision, comment):
        cls.require_atomic_transaction()

        approval_decision = ApprovalDecision(
            reviewer=reviewer,
            decided_by=user,
            decision=decision,
            comment=comment,
        )

        cls.validate_model(approval_decision)

        try:
            with transaction.atomic():
                approval_decision.save(force_insert=True)

        except IntegrityError as exc:
            existing_decision = cls.validate_existing_decision(
                workspace=workspace,
                approval_request=approval_request,
                reviewer=reviewer,
                user=user,
                decision=decision,
                comment=comment,
            )

            if existing_decision is not None:
                return existing_decision, False

            raise exc

        return approval_decision, True

    @classmethod
    def _complete_reviewer(cls, *, reviewer, decision, now):
        cls.require_atomic_transaction()

        new_status = APPROVAL_DECISION_REVIEWER_STATUS_MAPPING.get(decision)

        if new_status is None:
            raise ValidationError({"decision": "Unsupported approval decision."})

        ApprovalTransitionValidator.validate_reviewer_transition(
            reviewer.status, new_status,
        )

        reviewer.status = new_status
        reviewer.completed_at = now

        reviewer.save(update_fields=APPROVAL_REVIEWER_COMPLETION_UPDATE_FIELDS)

        return reviewer

    @classmethod
    def _build_result(cls, *, workspace, approval_request, stage, reviewer, approval_decision, created):
        current_request = ApprovalRequestSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            include_archived=True,
            include_snapshot=False,
        )

        if current_request is None:
            raise NotFound("Approval request not found.")

        current_stage = ApprovalRequestStageSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            stage_id=stage.id,
            include_archived=True,
        )

        current_reviewer = ApprovalRequestReviewerSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=approval_request.id,
            stage_id=stage.id,
            reviewer_id=reviewer.id,
            include_archived=True,
        )

        if current_stage is None or current_reviewer is None:
            raise RuntimeError("Approval runtime state is incomplete.")

        pending_stage = None

        if current_request.status in APPROVAL_REQUEST_ACTIVE_STATUSES:
            pending_stage = ApprovalRequestStageSelector.get_pending_stage(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                include_archived=True,
            )

        if current_stage.stage_type == ApprovalStageType.CLIENT:
            pending_stage = None

        return {
            "approval_request": current_request,
            "stage": current_stage,
            "reviewer": current_reviewer,
            "decision": approval_decision,
            "pending_stage": pending_stage,
            "created": created,
        }

    @classmethod
    @transaction.atomic
    def decide(cls, *, workspace, membership, user, request_id, stage_id, data):
        cls.validate_actor(
            workspace=workspace, membership=membership, user=user,
        )

        validated_data = ApprovalDecisionValidator.validate_data(data)

        decision = validated_data["decision"]
        comment = validated_data["comment"]

        workspace = ApprovalRequestService.get_locked_workspace(
            workspace=workspace,
        )

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        approval_request, stage, reviewer, target = cls.get_locked_context(
            workspace=workspace,
            request_id=request_id,
            stage_id=stage_id,
            membership=membership,
        )

        ApprovalDecisionPermission.require_decision(
            membership=membership,
            approval_request=approval_request,
            stage=stage,
            reviewer=reviewer,
            user=user,
        )

        existing_decision = cls.validate_existing_decision(
            workspace=workspace,
            approval_request=approval_request,
            reviewer=reviewer,
            user=user,
            decision=decision,
            comment=comment,
        )

        if existing_decision is not None:
            return cls._build_result(
                workspace=workspace,
                approval_request=approval_request,
                stage=stage,
                reviewer=reviewer,
                approval_decision=existing_decision,
                created=False,
            )

        ApprovalDecisionValidator.validate_decision_context(
            request=approval_request,
            stage=stage,
            reviewer=reviewer,
            actor=user,
        )

        cls.validate_current_target(
            workspace=workspace,
            approval_request=approval_request,
            target=target,
        )

        now = timezone.now()

        approval_decision, created = cls._create_decision(
            workspace=workspace,
            approval_request=approval_request,
            reviewer=reviewer,
            user=user,
            decision=decision,
            comment=comment,
        )

        if not created:
            return cls._build_result(
                workspace=workspace,
                approval_request=approval_request,
                stage=stage,
                reviewer=reviewer,
                approval_decision=approval_decision,
                created=False,
            )

        cls._complete_reviewer(
            reviewer=reviewer,
            decision=decision,
            now=now,
        )

        ApprovalLifecycleService.process_stage_result(
            workspace=workspace,
            approval_request=approval_request,
            stage=stage,
            now=now,
        )

        approval_request.refresh_from_db(fields=("status", "completed_at", "updated_at"))

        if approval_request.target_type == ApprovalTargetType.CONTENT and approval_request.status in (
            ApprovalRequestStatus.APPROVED, ApprovalRequestStatus.CHANGES_REQUESTED,
        ):
            from campaignflow.content.approval_services import ContentApprovalService

            ContentApprovalService.sync_request_status(
                workspace=workspace, content_item=target, approval_request=approval_request, user=user,
            )

        event = {
            "workspace_id": str(workspace.pk),
            "request_id": str(approval_request.pk),
            "stage_id": str(stage.pk),
            "reviewer_id": str(reviewer.pk),
            "decision_id": str(approval_decision.pk),
            "decided_by_id": str(user.pk),
            "decision": str(decision),
            "request_status": str(approval_request.status),
        }
        transaction.on_commit(lambda: logger.info("approval_decision_recorded", **event))

        return cls._build_result(
            workspace=workspace,
            approval_request=approval_request,
            stage=stage,
            reviewer=reviewer,
            approval_decision=approval_decision,
            created=True,
        )

    @classmethod
    def approve(cls, *, workspace, membership, user, request_id, stage_id, comment=""):
        return cls.decide(
            workspace=workspace,
            membership=membership,
            user=user,
            request_id=request_id,
            stage_id=stage_id,
            data={
                "decision": ApprovalDecisionType.APPROVED,
                "comment": comment,
            },
        )

    @classmethod
    def request_changes(cls, *, workspace, membership, user, request_id, stage_id, comment):
        return cls.decide(
            workspace=workspace,
            membership=membership,
            user=user,
            request_id=request_id,
            stage_id=stage_id,
            data={
                "decision": ApprovalDecisionType.CHANGES_REQUESTED,
                "comment": comment,
            },
        )