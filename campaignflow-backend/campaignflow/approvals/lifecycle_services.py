from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from campaignflow.approvals.models import ApprovalRequestStage, ApprovalRequestReviewer

from campaignflow.approvals.enums import (
    ApprovalTargetType,
    ApprovalStageType,
    ApprovalRequestStatus,
    ApprovalStageStatus,
    ApprovalReviewerStatus,
)

from campaignflow.approvals.constants import (
    APPROVAL_BULK_UPDATE_BATCH_SIZE,
    APPROVAL_REQUEST_ACTIVE_STATUSES,
    APPROVAL_REQUEST_TERMINAL_STATUSES,
    APPROVAL_REQUEST_COMPLETION_UPDATE_FIELDS,
    APPROVAL_REQUEST_CANCELLATION_UPDATE_FIELDS,
    APPROVAL_STAGE_ACTIVATION_UPDATE_FIELDS,
    APPROVAL_STAGE_COMPLETION_UPDATE_FIELDS,
    APPROVAL_REVIEWER_ACTIVATION_UPDATE_FIELDS,
    APPROVAL_REVIEWER_COMPLETION_UPDATE_FIELDS,
)

from campaignflow.approvals.selectors import (
    ApprovalRequestSelector,
    ApprovalRequestStageSelector,
    ApprovalRequestReviewerSelector,
    ClientReviewerAccessSelector,
)

from campaignflow.approvals.permissions import (
    ApprovalBasePermission,
    ApprovalRequestPermission,
)

from campaignflow.approvals.validators import (
    ApprovalMessageValidator,
    ApprovalTransitionValidator,
    ApprovalLifecycleValidator,
    ApprovalReviewerValidator,
    ApprovalStagePolicyValidator,
)

from campaignflow.approvals.snapshots import ApprovalSnapshotService
from campaignflow.approvals.request_services import ApprovalRequestService
from campaignflow.organization.selectors import WorkspaceSelector


class ApprovalLifecycleService:
    """
    Internal lifecycle operations for approval requests, stages
    and reviewer assignments.

    Public mutation methods authorize the actor and acquire locks.

    Internal lifecycle methods require an active transaction and
    an already locked approval request.

    Runtime workflow configuration and historical decisions
    must never be modified.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval lifecycle mutations require an active transaction.")

    @staticmethod
    def validate_request_scope(*, workspace, approval_request):
        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

    @classmethod
    def get_current_membership(cls, *, workspace, membership, user):
        ApprovalBasePermission.require_valid_membership(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        current_membership = WorkspaceSelector.get_membership(
            workspace_id=workspace.id, user=user,
        )

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        ApprovalBasePermission.require_valid_membership(
            membership=current_membership, workspace_id=workspace.id, user=user,
        )

        return current_membership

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

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        return approval_request

    @classmethod
    def get_locked_cancellation_context(cls, *, workspace, request_id):
        """Lock current target scope before the request, including archived targets."""
        cls.require_atomic_transaction()
        from campaignflow.campaigns.models import Campaign
        from campaignflow.clients.models import Client

        reference = ApprovalRequestSelector.get_by_id(
            workspace_id=workspace.id, request_id=request_id,
            include_archived=True, include_snapshot=False,
        )
        if reference is None:
            raise NotFound("Approval request not found.")

        target_id = cls.get_target_id(reference)
        model = ApprovalRequestService.get_target_model(reference.target_type)
        scope = ApprovalRequestService.get_target_scope(
            workspace=workspace, target_type=reference.target_type, target_id=target_id,
        )
        client_id = scope["campaign__client_id"]
        if client_id is not None:
            client = Client.objects.select_for_update().filter(
                pk=client_id, workspace_id=workspace.id,
            ).first()
            if client is None:
                raise NotFound("Client not found.")

        campaign = Campaign.objects.select_for_update().filter(
            pk=scope["campaign_id"], workspace_id=workspace.id,
        ).first()
        if campaign is None:
            raise NotFound("Campaign not found.")
        if campaign.client_id != client_id:
            raise ValidationError({"campaign": "Campaign client has changed. Please retry."})

        target = model.objects.select_for_update().filter(
            pk=target_id, campaign_id=campaign.id,
        ).first()
        if target is None:
            raise NotFound("Approval target not found.")

        approval_request = cls.get_locked_request(workspace=workspace, request_id=request_id)
        if (approval_request.target_type != reference.target_type
                or cls.get_target_id(approval_request) != target.id
                or approval_request.campaign_id != campaign.id):
            raise ValidationError({"approval_request": "Approval target scope has changed."})

        return approval_request, target

    @classmethod
    def _cancel_and_sync(cls, *, workspace, approval_request, target, user, reason, now):
        cls.require_atomic_transaction()
        already_cancelled = approval_request.status == ApprovalRequestStatus.CANCELLED
        approval_request = cls._cancel_locked_request(
            workspace=workspace, approval_request=approval_request,
            user=user, reason=reason, now=now,
        )
        if not already_cancelled and approval_request.target_type == ApprovalTargetType.CONTENT:
            from campaignflow.content.approval_services import ContentApprovalService

            ContentApprovalService.handle_cancelled(
                workspace=workspace, content_item=target,
                approval_request=approval_request, user=user,
            )
        return approval_request

    @classmethod
    def get_locked_stages(cls, *, workspace, approval_request):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        return list(
            ApprovalRequestStageSelector.get_stages(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                include_archived=True,
                for_update=True,
            )
        )

    @classmethod
    def get_locked_reviewers(cls, *, workspace, approval_request):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        return list(
            ApprovalRequestReviewerSelector.get_request_reviewers(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                include_archived=True,
                for_update=True,
            )
        )

    @classmethod
    def get_locked_stage_reviewers(cls, *, workspace, approval_request, stage):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        ApprovalLifecycleValidator.validate_stage_request(stage, approval_request)

        reviewers = list(
            ApprovalRequestReviewerSelector.get_stage_reviewers(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                stage_id=stage.id,
                include_archived=True,
                for_update=True,
            )
        )

        if not reviewers:
            raise ValidationError({"stage": "Approval stage does not contain reviewers."})

        return reviewers

    @staticmethod
    def group_reviewers_by_stage(reviewers):
        grouped = {}

        for reviewer in reviewers:
            grouped.setdefault(reviewer.stage_id, []).append(reviewer)

        return grouped

    @classmethod
    def get_locked_runtime(cls, *, workspace, approval_request):
        cls.require_atomic_transaction()

        stages = cls.get_locked_stages(
            workspace=workspace, approval_request=approval_request,
        )

        reviewers = cls.get_locked_reviewers(
            workspace=workspace, approval_request=approval_request,
        )

        reviewers_by_stage = cls.group_reviewers_by_stage(reviewers)

        return stages, reviewers_by_stage

    @staticmethod
    def validate_runtime_structure(*, approval_request, stages, reviewers_by_stage):
        if not stages:
            raise ValidationError({"approval_request": "Approval request has no stages."})

        positions = [stage.position for stage in stages]

        if positions != list(range(1, len(stages) + 1)):
            raise ValidationError({"stages": "Invalid approval stage sequence."})

        stage_ids = {stage.id for stage in stages}

        if set(reviewers_by_stage) - stage_ids:
            raise ValidationError({"reviewers": "Invalid runtime reviewer assignments."})

        pending_stages = []

        for stage in stages:
            if stage.request_id != approval_request.id:
                raise ValidationError({"stage": "Invalid approval stage scope."})

            reviewers = reviewers_by_stage.get(stage.id, [])

            if not reviewers:
                raise ValidationError({"stage": f"Stage '{stage.name}' has no reviewers."})

            if stage.status == ApprovalStageStatus.PENDING:
                pending_stages.append(stage)

            member_ids = set()

            for reviewer in reviewers:
                if reviewer.stage_id != stage.id:
                    raise ValidationError({"reviewer": "Invalid reviewer stage scope."})

                if reviewer.member_id in member_ids:
                    raise ValidationError({"reviewer": "Duplicate reviewer assignment."})

                member_ids.add(reviewer.member_id)

        if len(pending_stages) > 1:
            raise ValidationError({"stages": "Multiple pending approval stages detected."})

    @classmethod
    def _transition_request(cls, *, approval_request, new_status, now):
        cls.require_atomic_transaction()

        ApprovalTransitionValidator.validate_request_transition(
            approval_request.status, new_status,
        )

        approval_request.status = new_status

        if new_status in APPROVAL_REQUEST_TERMINAL_STATUSES:
            approval_request.completed_at = now

            approval_request.save(
                update_fields=APPROVAL_REQUEST_COMPLETION_UPDATE_FIELDS,
            )
        else:
            approval_request.save(update_fields=("status", "updated_at"))

        return approval_request

    @classmethod
    def _complete_stage(cls, *, stage, new_status, now):
        cls.require_atomic_transaction()

        ApprovalTransitionValidator.validate_stage_transition(
            stage.status, new_status,
        )

        stage.status = new_status
        stage.completed_at = now

        stage.save(update_fields=APPROVAL_STAGE_COMPLETION_UPDATE_FIELDS)

        return stage

    @classmethod
    def _close_unfinished_reviewers(cls, *, reviewers, new_status, now):
        cls.require_atomic_transaction()

        if new_status not in (
            ApprovalReviewerStatus.CANCELLED,
            ApprovalReviewerStatus.SKIPPED,
        ):
            raise ValidationError({"status": "Invalid reviewer closure status."})

        changed_reviewers = []

        for reviewer in reviewers:
            if reviewer.status not in (
                ApprovalReviewerStatus.WAITING,
                ApprovalReviewerStatus.PENDING,
            ):
                continue

            ApprovalTransitionValidator.validate_reviewer_transition(
                reviewer.status, new_status,
            )

            reviewer.status = new_status
            reviewer.completed_at = now
            reviewer.updated_at = now

            changed_reviewers.append(reviewer)

        if changed_reviewers:
            ApprovalRequestReviewer.objects.bulk_update(
                changed_reviewers,
                fields=APPROVAL_REVIEWER_COMPLETION_UPDATE_FIELDS,
                batch_size=APPROVAL_BULK_UPDATE_BATCH_SIZE,
            )

        return changed_reviewers

    @classmethod
    def _close_unfinished_stages(cls, *, stages, new_status, now):
        cls.require_atomic_transaction()

        if new_status not in (
            ApprovalStageStatus.CANCELLED,
            ApprovalStageStatus.SKIPPED,
        ):
            raise ValidationError({"status": "Invalid stage closure status."})

        changed_stages = []

        for stage in stages:
            if stage.status not in (
                ApprovalStageStatus.WAITING,
                ApprovalStageStatus.PENDING,
            ):
                continue

            ApprovalTransitionValidator.validate_stage_transition(
                stage.status, new_status,
            )

            stage.status = new_status
            stage.completed_at = now
            stage.updated_at = now

            changed_stages.append(stage)

        if changed_stages:
            ApprovalRequestStage.objects.bulk_update(
                changed_stages,
                fields=APPROVAL_STAGE_COMPLETION_UPDATE_FIELDS,
                batch_size=APPROVAL_BULK_UPDATE_BATCH_SIZE,
            )

        return changed_stages

    @classmethod
    def _close_runtime(cls, *, workspace, approval_request, stage_status, reviewer_status, now):
        cls.require_atomic_transaction()

        stages, reviewers_by_stage = cls.get_locked_runtime(
            workspace=workspace, approval_request=approval_request,
        )

        cls.validate_runtime_structure(
            approval_request=approval_request,
            stages=stages,
            reviewers_by_stage=reviewers_by_stage,
        )

        active_stages = [
            stage for stage in stages
            if stage.status in (
                ApprovalStageStatus.WAITING,
                ApprovalStageStatus.PENDING,
            )
        ]

        active_reviewers = [
            reviewer
            for stage in active_stages
            for reviewer in reviewers_by_stage.get(stage.id, [])
        ]

        cls._close_unfinished_reviewers(
            reviewers=active_reviewers,
            new_status=reviewer_status,
            now=now,
        )

        cls._close_unfinished_stages(
            stages=active_stages,
            new_status=stage_status,
            now=now,
        )

    @classmethod
    def validate_stage_reviewers_for_activation(cls, *, workspace, approval_request, stage, reviewers):
        if not reviewers:
            raise ValidationError({"stage": "Approval stage does not contain reviewers."})

        reviewer_ids = [reviewer.member_id for reviewer in reviewers]

        members_by_id = ClientReviewerAccessSelector.get_members_by_ids(
            workspace_id=workspace.id,
            member_ids=reviewer_ids,
            active_only=True,
        )

        active_client_member_ids = set()

        if stage.stage_type == ApprovalStageType.CLIENT:
            if approval_request.target_type == ApprovalTargetType.DOCUMENT:
                raise ValidationError({"stage": "Client document review is not configured."})
            if approval_request.client_id is None:
                raise ValidationError({"client": "Client approval stage requires a client."})

            active_client_member_ids = ClientReviewerAccessSelector.get_active_member_ids(
                workspace_id=workspace.id,
                client_id=approval_request.client_id,
                member_ids=reviewer_ids,
            )

        ApprovalReviewerValidator.validate_stage_reviewers(
            reviewer_ids=reviewer_ids,
            members_by_id=members_by_id,
            workspace_id=workspace.id,
            stage_type=stage.stage_type,
            client_id=approval_request.client_id,
            active_client_member_ids=active_client_member_ids,
            requested_by_id=approval_request.requested_by_id,
        )

    @classmethod
    def _activate_stage(cls, *, workspace, approval_request, stage, previous_stages, reviewers, now):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        ApprovalLifecycleValidator.validate_request_in_progress(approval_request)
        ApprovalLifecycleValidator.validate_stage_request(stage, approval_request)
        ApprovalLifecycleValidator.validate_stage_activation(stage, previous_stages)

        cls.validate_stage_reviewers_for_activation(
            workspace=workspace,
            approval_request=approval_request,
            stage=stage,
            reviewers=reviewers,
        )

        ApprovalTransitionValidator.validate_stage_transition(
            stage.status, ApprovalStageStatus.PENDING,
        )

        for reviewer in reviewers:
            ApprovalLifecycleValidator.validate_reviewer_stage(reviewer, stage)

            ApprovalTransitionValidator.validate_reviewer_transition(
                reviewer.status, ApprovalReviewerStatus.PENDING,
            )

        stage.status = ApprovalStageStatus.PENDING
        stage.started_at = now

        stage.save(update_fields=APPROVAL_STAGE_ACTIVATION_UPDATE_FIELDS)

        for reviewer in reviewers:
            reviewer.status = ApprovalReviewerStatus.PENDING
            reviewer.activated_at = now
            reviewer.updated_at = now

        ApprovalRequestReviewer.objects.bulk_update(
            reviewers,
            fields=APPROVAL_REVIEWER_ACTIVATION_UPDATE_FIELDS,
            batch_size=APPROVAL_BULK_UPDATE_BATCH_SIZE,
        )

        return stage

    @classmethod
    def _finalize_approved_request(cls, *, approval_request, stages, now):
        cls.require_atomic_transaction()

        ApprovalLifecycleValidator.validate_final_approval(
            approval_request, stages,
        )

        return cls._transition_request(
            approval_request=approval_request,
            new_status=ApprovalRequestStatus.APPROVED,
            now=now,
        )

    @classmethod
    def _handle_stage_approved(cls, *, workspace, approval_request, stage, stages, reviewers_by_stage, now):
        cls.require_atomic_transaction()

        current_reviewers = reviewers_by_stage[stage.id]

        cls._complete_stage(
            stage=stage,
            new_status=ApprovalStageStatus.APPROVED,
            now=now,
        )

        cls._close_unfinished_reviewers(
            reviewers=current_reviewers,
            new_status=ApprovalReviewerStatus.SKIPPED,
            now=now,
        )

        next_stage = next(
            (item for item in stages if item.position == stage.position + 1),
            None,
        )

        if next_stage is None:
            return cls._finalize_approved_request(
                approval_request=approval_request,
                stages=stages,
                now=now,
            )

        previous_stages = [
            item for item in stages
            if item.position < next_stage.position
        ]

        next_reviewers = reviewers_by_stage.get(next_stage.id, [])

        cls._activate_stage(
            workspace=workspace,
            approval_request=approval_request,
            stage=next_stage,
            previous_stages=previous_stages,
            reviewers=next_reviewers,
            now=now,
        )

        return approval_request

    @classmethod
    def _handle_changes_requested(cls, *, approval_request, stage, stages, reviewers_by_stage, now):
        cls.require_atomic_transaction()

        cls._complete_stage(
            stage=stage,
            new_status=ApprovalStageStatus.CHANGES_REQUESTED,
            now=now,
        )

        cls._close_unfinished_reviewers(
            reviewers=reviewers_by_stage[stage.id],
            new_status=ApprovalReviewerStatus.SKIPPED,
            now=now,
        )

        remaining_stages = [
            item for item in stages
            if item.position > stage.position
        ]

        remaining_reviewers = [
            reviewer
            for remaining_stage in remaining_stages
            for reviewer in reviewers_by_stage.get(remaining_stage.id, [])
        ]

        cls._close_unfinished_reviewers(
            reviewers=remaining_reviewers,
            new_status=ApprovalReviewerStatus.SKIPPED,
            now=now,
        )

        cls._close_unfinished_stages(
            stages=remaining_stages,
            new_status=ApprovalStageStatus.SKIPPED,
            now=now,
        )

        return cls._transition_request(
            approval_request=approval_request,
            new_status=ApprovalRequestStatus.CHANGES_REQUESTED,
            now=now,
        )

    @classmethod
    def process_stage_result(cls, *, workspace, approval_request, stage, now=None):
        """
        Internal entry point used after an immutable decision
        and its reviewer status have been persisted.

        The caller must hold the approval request lock.
        """

        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        ApprovalLifecycleValidator.validate_request_in_progress(approval_request)

        now = now or timezone.now()

        stages, reviewers_by_stage = cls.get_locked_runtime(
            workspace=workspace, approval_request=approval_request,
        )

        cls.validate_runtime_structure(
            approval_request=approval_request,
            stages=stages,
            reviewers_by_stage=reviewers_by_stage,
        )

        current_stage = next(
            (item for item in stages if item.id == stage.id),
            None,
        )

        if current_stage is None:
            raise NotFound("Approval stage not found.")

        ApprovalLifecycleValidator.validate_pending_stage(current_stage)

        reviewers = reviewers_by_stage[current_stage.id]

        stage_status = ApprovalStagePolicyValidator.evaluate_stage_status(
            policy=current_stage.policy,
            reviewer_statuses=[reviewer.status for reviewer in reviewers],
        )

        if stage_status == ApprovalStageStatus.PENDING:
            return approval_request

        if stage_status == ApprovalStageStatus.APPROVED:
            return cls._handle_stage_approved(
                workspace=workspace,
                approval_request=approval_request,
                stage=current_stage,
                stages=stages,
                reviewers_by_stage=reviewers_by_stage,
                now=now,
            )

        if stage_status == ApprovalStageStatus.CHANGES_REQUESTED:
            return cls._handle_changes_requested(
                approval_request=approval_request,
                stage=current_stage,
                stages=stages,
                reviewers_by_stage=reviewers_by_stage,
                now=now,
            )

        raise ValidationError({"stage": "Invalid approval stage evaluation result."})

    @classmethod
    def _cancel_locked_request(cls, *, workspace, approval_request, user, reason, now):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        if approval_request.status == ApprovalRequestStatus.CANCELLED:
            if approval_request.cancelled_by_id == user.id and approval_request.cancellation_reason == reason:
                return approval_request

            raise ValidationError({"approval_request": "Approval request is already cancelled."})

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            raise ValidationError({"approval_request": "Only active approval requests can be cancelled."})

        ApprovalTransitionValidator.validate_request_transition(
            approval_request.status, ApprovalRequestStatus.CANCELLED,
        )

        cls._close_runtime(
            workspace=workspace,
            approval_request=approval_request,
            stage_status=ApprovalStageStatus.CANCELLED,
            reviewer_status=ApprovalReviewerStatus.CANCELLED,
            now=now,
        )

        approval_request.status = ApprovalRequestStatus.CANCELLED
        approval_request.completed_at = now
        approval_request.cancelled_by = user
        approval_request.cancellation_reason = reason

        approval_request.save(
            update_fields=APPROVAL_REQUEST_CANCELLATION_UPDATE_FIELDS,
        )

        return approval_request

    @classmethod
    @transaction.atomic
    def cancel(cls, *, workspace, membership, user, request_id, reason=""):
        ApprovalBasePermission.require_internal_member(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        reason = ApprovalMessageValidator.validate_cancellation_reason(reason)

        workspace = ApprovalRequestService.get_locked_workspace(
            workspace=workspace,
        )

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        approval_request, target = cls.get_locked_cancellation_context(
            workspace=workspace, request_id=request_id,
        )

        ApprovalRequestPermission.require_cancel(
            membership=membership,
            approval_request=approval_request,
            user=user,
        )

        return cls._cancel_and_sync(
            workspace=workspace,
            approval_request=approval_request,
            target=target,
            user=user,
            reason=reason,
            now=timezone.now(),
        )

    @classmethod
    def _supersede_locked_request(cls, *, workspace, approval_request, now):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        if approval_request.status == ApprovalRequestStatus.SUPERSEDED:
            return approval_request

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            raise ValidationError({"approval_request": "Only active approval requests can be superseded."})

        ApprovalTransitionValidator.validate_request_transition(
            approval_request.status, ApprovalRequestStatus.SUPERSEDED,
        )

        cls._close_runtime(
            workspace=workspace,
            approval_request=approval_request,
            stage_status=ApprovalStageStatus.CANCELLED,
            reviewer_status=ApprovalReviewerStatus.CANCELLED,
            now=now,
        )

        return cls._transition_request(
            approval_request=approval_request,
            new_status=ApprovalRequestStatus.SUPERSEDED,
            now=now,
        )

    @classmethod
    def supersede_if_stale(cls, *, workspace, approval_request, content_item=None, document=None, now=None):
        """
        Internal operation.

        The caller must lock the target and approval request
        before checking freshness.

        Historical terminal requests remain unchanged.
        """

        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            return approval_request, False

        is_stale = ApprovalSnapshotService.is_stale(
            workspace=workspace,
            approval_request=approval_request,
            content_item=content_item,
            document=document,
        )

        if not is_stale:
            return approval_request, False

        approval_request = cls._supersede_locked_request(
            workspace=workspace,
            approval_request=approval_request,
            now=now or timezone.now(),
        )

        return approval_request, True

    @classmethod
    def handle_target_mutation(cls, *, workspace, target_type, content_item=None, document=None):
        """
        Internal integration point for ContentService and DocumentService.

        Must run in the same transaction as the target mutation,
        after the new content or document version is persisted.

        The caller must already hold the target lock.
        """

        cls.require_atomic_transaction()

        if target_type == ApprovalTargetType.CONTENT:
            if content_item is None or document is not None:
                raise ValidationError({"content_item": "Exactly one content item is required."})

            target = content_item

        elif target_type == ApprovalTargetType.DOCUMENT:
            if document is None or content_item is not None:
                raise ValidationError({"document": "Exactly one document is required."})

            target = document

        else:
            raise ValidationError({"target_type": "Unsupported approval target type."})

        if target.campaign.workspace_id != workspace.id:
            raise NotFound("Approval target not found.")

        active_request = ApprovalRequestSelector.get_active_for_target(
            workspace_id=workspace.id,
            target_type=target_type,
            target_id=target.id,
            for_update=True,
        )

        if active_request is None:
            return None, False

        return cls.supersede_if_stale(
            workspace=workspace,
            approval_request=active_request,
            content_item=content_item,
            document=document,
        )

    @classmethod
    def handle_content_mutation(cls, *, workspace, content_item):
        return cls.handle_target_mutation(
            workspace=workspace,
            target_type=ApprovalTargetType.CONTENT,
            content_item=content_item,
        )

    @classmethod
    def handle_document_mutation(cls, *, workspace, document):
        return cls.handle_target_mutation(
            workspace=workspace,
            target_type=ApprovalTargetType.DOCUMENT,
            document=document,
        )

    @classmethod
    def handle_target_archived(cls, *, workspace, target_type, target_id):
        """
        Internal archive hook.

        Caller must hold the target lock and execute this method
        inside the archive transaction.
        """

        cls.require_atomic_transaction()

        if target_type not in (
            ApprovalTargetType.CONTENT,
            ApprovalTargetType.DOCUMENT,
        ):
            raise ValidationError({"target_type": "Unsupported approval target type."})

        active_request = ApprovalRequestSelector.get_active_for_target(
            workspace_id=workspace.id,
            target_type=target_type,
            target_id=target_id,
            for_update=True,
        )

        if active_request is None:
            return None, False

        approval_request = cls._supersede_locked_request(
            workspace=workspace,
            approval_request=active_request,
            now=timezone.now(),
        )

        return approval_request, True

    @classmethod
    def handle_content_archived(cls, *, workspace, content_item):
        cls.require_atomic_transaction()
        if content_item.campaign.workspace_id != workspace.id:
            raise NotFound("Approval target not found.")
        if not content_item.is_archived:
            raise ValidationError({"target": "Approval target must be archived first."})

        return cls.handle_target_archived(
            workspace=workspace,
            target_type=ApprovalTargetType.CONTENT,
            target_id=content_item.id,
        )

    @classmethod
    def handle_document_archived(cls, *, workspace, document):
        cls.require_atomic_transaction()
        if document.campaign.workspace_id != workspace.id:
            raise NotFound("Approval target not found.")
        if not document.is_archived:
            raise ValidationError({"target": "Approval target must be archived first."})

        return cls.handle_target_archived(
            workspace=workspace,
            target_type=ApprovalTargetType.DOCUMENT,
            target_id=document.id,
        )

    @classmethod
    def get_invalid_reviewer_assignments(cls, *, workspace, approval_request):
        """
        Internal diagnostic operation.

        Returns unfinished reviewer assignments whose current
        membership or client access is no longer valid.
        """

        cls.validate_request_scope(
            workspace=workspace, approval_request=approval_request,
        )

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            return []

        stages = list(
            ApprovalRequestStageSelector.get_stages(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                include_archived=True,
            )
        )

        stages_by_id = {stage.id: stage for stage in stages}

        reviewers = list(
            ApprovalRequestReviewerSelector.get_active_reviewers(
                workspace_id=workspace.id,
                request_id=approval_request.id,
                include_archived=True,
            )
        )

        if not reviewers:
            return []

        reviewer_ids = {reviewer.member_id for reviewer in reviewers}

        members_by_id = ClientReviewerAccessSelector.get_members_by_ids(
            workspace_id=workspace.id,
            member_ids=reviewer_ids,
            active_only=True,
        )

        members_by_id = {
            str(member_id): member
            for member_id, member in members_by_id.items()
        }

        active_client_member_ids = set()

        if approval_request.client_id is not None:
            active_client_member_ids = ClientReviewerAccessSelector.get_active_member_ids(
                workspace_id=workspace.id,
                client_id=approval_request.client_id,
                member_ids=reviewer_ids,
            )

        invalid_assignments = []

        for reviewer in reviewers:
            stage = stages_by_id.get(reviewer.stage_id)
            member = members_by_id.get(str(reviewer.member_id))

            if stage is None:
                raise ValidationError({"stage": "Invalid runtime approval stage."})

            if (approval_request.target_type == ApprovalTargetType.DOCUMENT
                    and stage.stage_type == ApprovalStageType.CLIENT):
                invalid_assignments.append({
                    "reviewer_id": reviewer.id,
                    "member_id": reviewer.member_id,
                    "stage_id": stage.id,
                    "reason": "client_document_review_unavailable",
                })
                continue

            if member is None:
                invalid_assignments.append({
                    "reviewer_id": reviewer.id,
                    "member_id": reviewer.member_id,
                    "stage_id": stage.id,
                    "reason": "inactive_or_missing_member",
                })

                continue

            try:
                ApprovalReviewerValidator.validate_reviewer(
                    member=member,
                    workspace_id=workspace.id,
                    stage_type=stage.stage_type,
                    client_id=approval_request.client_id,
                    active_client_member_ids=active_client_member_ids,
                    requested_by_id=approval_request.requested_by_id,
                )

            except ValidationError:
                invalid_assignments.append({
                    "reviewer_id": reviewer.id,
                    "member_id": reviewer.member_id,
                    "stage_id": stage.id,
                    "reason": "reviewer_no_longer_eligible",
                })

        return invalid_assignments

    @classmethod
    @transaction.atomic
    def cancel_blocked_request(cls, *, workspace, membership, user, request_id, reason="Reviewer configuration is no longer valid."):
        """
        Management recovery operation.

        Does not replace reviewers or modify frozen workflow
        configuration. A new request must be submitted using
        a valid workflow.
        """

        ApprovalBasePermission.require_management(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        reason = ApprovalMessageValidator.validate_cancellation_reason(reason)

        workspace = ApprovalRequestService.get_locked_workspace(
            workspace=workspace,
        )

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        ApprovalBasePermission.require_management(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        approval_request, target = cls.get_locked_cancellation_context(
            workspace=workspace, request_id=request_id,
        )

        if approval_request.status == ApprovalRequestStatus.CANCELLED:
            return cls._cancel_and_sync(
                workspace=workspace,
                approval_request=approval_request,
                target=target,
                user=user,
                reason=reason,
                now=timezone.now(),
            )

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            raise ValidationError({"approval_request": "Approval request is not active."})

        invalid_assignments = cls.get_invalid_reviewer_assignments(
            workspace=workspace,
            approval_request=approval_request,
        )

        if not invalid_assignments:
            raise ValidationError({"approval_request": "No invalid reviewer assignments were detected."})

        return cls._cancel_and_sync(
            workspace=workspace,
            approval_request=approval_request,
            target=target,
            user=user,
            reason=reason,
            now=timezone.now(),
        )

    @classmethod
    def handle_campaign_archived(cls, *, workspace, campaign, user):
        """Close active requests and sync content in the archive transaction.

        Caller must already hold the Workspace, Client (when present) and
        Campaign row locks and authorize the archiving actor. Lock targets
        before requests, then their stages and reviewers.
        """
        from campaignflow.content.approval_services import ContentApprovalService

        cls.require_atomic_transaction()

        if campaign.workspace_id != workspace.pk:
            raise NotFound("Campaign not found.")
        if not campaign.is_archived:
            raise ValidationError({"campaign": "Campaign must be archived first."})

        candidates = ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=workspace.pk, include_archived=True,
        ).filter(
            campaign_id=campaign.pk,
            status__in=APPROVAL_REQUEST_ACTIVE_STATUSES,
        ).order_by("pk").values_list(
            "pk", "target_type", "content_item_id", "document_id",
        )

        now = timezone.now()
        count = 0

        for request_id, target_type, content_id, document_id in candidates.iterator(
            chunk_size=APPROVAL_BULK_UPDATE_BATCH_SIZE,
        ):
            target_id = content_id if target_type == ApprovalTargetType.CONTENT else document_id
            model = ApprovalRequestService.get_target_model(target_type)

            # The parent campaign is already locked. Avoid fetching document
            # bodies or content payloads when closing an archived request.
            fields = (
                ("id", "campaign_id", "is_archived", "status", "updated_by_id")
                if target_type == ApprovalTargetType.CONTENT
                else ("id", "campaign_id")
            )
            target = model.objects.filter(
                pk=target_id, campaign_id=campaign.pk,
            ).only(*fields).select_for_update(of=("self",)).first()

            if target is None:
                raise NotFound("Approval target not found.")

            target.campaign = campaign

            approval_request = ApprovalRequestSelector.get_for_update(
                workspace_id=workspace.pk,
                request_id=request_id,
                include_archived=True,
                include_snapshot=False,
            )
            if approval_request is None:
                raise NotFound("Approval request not found.")

            if (
                approval_request.target_type != target_type
                or cls.get_target_id(approval_request) != target.pk
                or approval_request.campaign_id != campaign.pk
                or approval_request.client_id != campaign.client_id
            ):
                raise ValidationError({
                    "approval_request": "Approval target scope has changed.",
                })

            if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
                continue

            approval_request = cls._supersede_locked_request(
                workspace=workspace,
                approval_request=approval_request,
                now=now,
            )
            if target_type == ApprovalTargetType.CONTENT:
                ContentApprovalService.handle_superseded(
                    workspace=workspace,
                    content_item=target,
                    approval_request=approval_request,
                    user=user,
                )
            count += 1
        return count