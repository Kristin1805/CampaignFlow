from rest_framework.exceptions import NotFound, PermissionDenied

from .enums import ApprovalTargetType, ApprovalStageType
from .selectors import ClientReviewerAccessSelector, ApprovalRequestSelector

from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class TaskApprovalPermission:
    MANAGEMENT_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER})
    REVIEWER_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER})

    @staticmethod
    def require_active_user(user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Active authentication required.")

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_active_user(user)

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        if membership.role not in cls.REVIEWER_ROLES:
            raise PermissionDenied("Internal workspace membership required.")
        return membership

    @classmethod
    def require_valid_membership(cls, *, membership, workspace_id, user=None):
        if membership is None:
            raise PermissionDenied("Workspace membership required.")

        if membership.workspace_id != workspace_id:
            raise PermissionDenied("Invalid workspace membership.")

        cls.require_active_user(membership.user)

        if user is not None:
            cls.require_active_user(user)

            if membership.user_id != user.id:
                raise PermissionDenied("Invalid membership identity.")

    @classmethod
    def can_manage(cls, membership):
        return membership is not None and membership.role in cls.MANAGEMENT_ROLES

    @classmethod
    def can_review(cls, membership):
        return membership is not None and membership.role in cls.REVIEWER_ROLES

    @classmethod
    def require_submit(cls, *, membership, task):
        cls.require_valid_membership(membership=membership, workspace_id=task.campaign.workspace_id)

        if cls.can_manage(membership):
            return

        if membership.role == WorkspaceMember.Role.MEMBER and task.assignee_id == membership.id:
            return

        raise PermissionDenied("You cannot submit this task for approval.")

    @classmethod
    def require_decision(cls, *, membership, approval, user):
        cls.require_valid_membership(membership=membership, workspace_id=approval.task.campaign.workspace_id, user=user)

        if approval.task.assignee_id == membership.id:
            raise PermissionDenied("You cannot approve your own assigned task.")

        if membership.role == WorkspaceMember.Role.ADMIN:
            return

        if cls.can_review(membership) and approval.reviewer_id == membership.id:
            return

        raise PermissionDenied("You are not authorized to review this task.")

    @classmethod
    def require_cancel(cls, *, membership, approval, user):
        cls.require_valid_membership(membership=membership, workspace_id=approval.task.campaign.workspace_id, user=user)

        if cls.can_manage(membership):
            return

        if membership.role == WorkspaceMember.Role.MEMBER and approval.requested_by_id == user.id:
            return

        raise PermissionDenied("You cannot cancel this approval.")

    @classmethod
    def require_all_reviews_access(cls, *, membership):
        if membership is None:
            raise PermissionDenied("Workspace membership required.")

        cls.require_active_user(membership.user)

        if not cls.can_manage(membership):
            raise PermissionDenied("You cannot view all workspace reviews.")


class ApprovalBasePermission:
    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    INTERNAL_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
        WorkspaceMember.Role.MEMBER,
    })

    CLIENT_ROLES = frozenset({
        WorkspaceMember.Role.GUEST,
    })

    @staticmethod
    def require_active_user(user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Active authentication required.")

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_active_user(user)

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        cls.require_valid_membership(membership=membership, workspace_id=workspace_id, user=user)

        return membership

    @classmethod
    def require_valid_membership(cls, *, membership, workspace_id, user=None):
        if membership is None:
            raise PermissionDenied("Workspace membership required.")

        if membership.workspace_id != workspace_id:
            raise PermissionDenied("Invalid workspace membership.")

        cls.require_active_user(membership.user)

        if user is not None:
            cls.require_active_user(user)

            if membership.user_id != user.id:
                raise PermissionDenied("Invalid membership identity.")

    @classmethod
    def can_manage(cls, membership):
        return (
            membership is not None
            and membership.user.is_active
            and membership.role in cls.MANAGEMENT_ROLES
        )

    @classmethod
    def is_internal_member(cls, membership):
        return (
            membership is not None
            and membership.user.is_active
            and membership.role in cls.INTERNAL_ROLES
        )

    @classmethod
    def is_client_member(cls, membership):
        return (
            membership is not None
            and membership.user.is_active
            and membership.role in cls.CLIENT_ROLES
        )

    @classmethod
    def require_management(cls, *, membership, workspace_id, user=None):
        cls.require_valid_membership(membership=membership, workspace_id=workspace_id, user=user)

        if not cls.can_manage(membership):
            raise PermissionDenied("Approval management permission required.")

    @classmethod
    def require_admin(cls, *, membership, workspace_id, user=None):
        cls.require_valid_membership(membership=membership, workspace_id=workspace_id, user=user)

        if membership.role != WorkspaceMember.Role.ADMIN:
            raise PermissionDenied("Workspace administrator permission required.")

    @classmethod
    def require_internal_member(cls, *, membership, workspace_id, user=None):
        cls.require_valid_membership(membership=membership, workspace_id=workspace_id, user=user)

        if not cls.is_internal_member(membership):
            raise PermissionDenied("Internal workspace membership required.")

    @classmethod
    def require_client_member(cls, *, membership, workspace_id, user=None):
        cls.require_valid_membership(membership=membership, workspace_id=workspace_id, user=user)

        if not cls.is_client_member(membership):
            raise PermissionDenied("Client reviewer membership required.")

    @classmethod
    def require_client_access(cls, *, membership, workspace_id, client_id, user=None):
        cls.require_client_member(membership=membership, workspace_id=workspace_id, user=user)

        if client_id is None:
            raise PermissionDenied("Client reviewer access is required.")

        if not ClientReviewerAccessSelector.has_active_access(
            workspace_id=workspace_id, client_id=client_id, member_id=membership.id,
        ):
            raise PermissionDenied("You do not have active access to this client.")


class ApprovalWorkflowPermission(ApprovalBasePermission):
    @classmethod
    def require_list(cls, *, membership, workspace_id):
        cls.require_internal_member(membership=membership, workspace_id=workspace_id)

    @classmethod
    def require_view(cls, *, membership, workflow):
        cls.require_internal_member(membership=membership, workspace_id=workflow.workspace_id)

        if not workflow.is_active and not cls.can_manage(membership):
            raise NotFound("Approval workflow not found.")

    @classmethod
    def require_view_configuration(cls, *, membership, workflow):
        cls.require_management(membership=membership, workspace_id=workflow.workspace_id)

    @classmethod
    def require_create(cls, *, membership, workspace_id, user):
        cls.require_management(membership=membership, workspace_id=workspace_id, user=user)

    @classmethod
    def require_update(cls, *, membership, workflow, user):
        cls.require_management(membership=membership, workspace_id=workflow.workspace_id, user=user)

    @classmethod
    def require_activate(cls, *, membership, workflow, user):
        cls.require_management(membership=membership, workspace_id=workflow.workspace_id, user=user)

    @classmethod
    def require_deactivate(cls, *, membership, workflow, user):
        cls.require_management(membership=membership, workspace_id=workflow.workspace_id, user=user)

    @classmethod
    def require_use(cls, *, membership, workflow, user):
        cls.require_internal_member(membership=membership, workspace_id=workflow.workspace_id, user=user)

        if not workflow.is_active:
            raise PermissionDenied("Inactive approval workflows cannot be used.")


class ClientReviewerAccessPermission(ApprovalBasePermission):
    @classmethod
    def require_list(cls, *, membership, workspace_id):
        cls.require_management(membership=membership, workspace_id=workspace_id)

    @classmethod
    def require_view(cls, *, membership, access):
        workspace_id = access.client.workspace_id

        cls.require_management(membership=membership, workspace_id=workspace_id)

        if access.member.workspace_id != workspace_id:
            raise NotFound("Client reviewer access not found.")

    @classmethod
    def require_grant(cls, *, membership, client, reviewer, user):
        workspace_id = client.workspace_id

        cls.require_admin(membership=membership, workspace_id=workspace_id, user=user)

        cls.require_valid_membership(membership=reviewer, workspace_id=workspace_id)

        if not cls.is_client_member(reviewer):
            raise PermissionDenied("Client reviewer access can only be granted to guest members.")

        if client.is_archived:
            raise PermissionDenied("Archived clients cannot receive reviewer access.")

    @classmethod
    def require_revoke(cls, *, membership, access, user):
        workspace_id = access.client.workspace_id

        cls.require_admin(membership=membership, workspace_id=workspace_id, user=user)

        if access.member.workspace_id != workspace_id:
            raise NotFound("Client reviewer access not found.")

    @classmethod
    def require_reactivate(cls, *, membership, access, user):
        cls.require_grant(
            membership=membership,
            client=access.client,
            reviewer=access.member,
            user=user,
        )


class ApprovalRequestPermission(ApprovalBasePermission):
    @classmethod
    def require_request_scope(cls, *, membership, approval_request, user=None):
        cls.require_valid_membership(
            membership=membership,
            workspace_id=approval_request.workspace_id,
            user=user,
        )

        if approval_request.campaign.workspace_id != approval_request.workspace_id:
            raise NotFound("Approval request not found.")

        if approval_request.client_id != approval_request.campaign.client_id:
            raise NotFound("Approval request not found.")

        if approval_request.client_id is not None:
            if approval_request.client.workspace_id != approval_request.workspace_id:
                raise NotFound("Approval request not found.")

        if not ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=approval_request.workspace_id, include_archived=True,
        ).filter(pk=approval_request.pk).exists():
            raise NotFound("Approval request not found.")

    @classmethod
    def require_list(cls, *, membership, workspace_id):
        cls.require_valid_membership(membership=membership, workspace_id=workspace_id)

        if not cls.is_internal_member(membership) and not cls.is_client_member(membership):
            raise PermissionDenied("You cannot view approval requests.")

    @classmethod
    def require_management_list(cls, *, membership, workspace_id):
        cls.require_management(membership=membership, workspace_id=workspace_id)

    @classmethod
    def require_content_submission(cls, *, membership, content_item, user):
        from campaignflow.content.permissions import ContentPermission

        ContentPermission.require_valid_membership(
            membership=membership, workspace_id=content_item.campaign.workspace_id, user=user,
        )
        ContentPermission.require_submit_for_approval(
            membership=membership, content_item=content_item,
        )

    @classmethod
    def require_document_submission(cls, *, membership, document, user):
        from campaignflow.documents.permissions import DocumentApprovalPermission

        cls.require_internal_member(
            membership=membership, workspace_id=document.campaign.workspace_id, user=user,
        )
        DocumentApprovalPermission.require_submit(
            membership=membership, document=document,
        )

    @classmethod
    def require_submit(cls, *, membership, target_type, target, workflow, user):
        ApprovalWorkflowPermission.require_use(membership=membership, workflow=workflow, user=user)

        if workflow.target_type != target_type:
            raise PermissionDenied("The workflow does not support this approval target.")

        if target.campaign.workspace_id != workflow.workspace_id:
            raise PermissionDenied("The target and workflow must belong to the same workspace.")

        if workflow.client_id is not None and workflow.client_id != target.campaign.client_id:
            raise PermissionDenied("The workflow does not belong to this client.")

        if target_type == ApprovalTargetType.CONTENT:
            cls.require_content_submission(membership=membership, content_item=target, user=user)

        elif target_type == ApprovalTargetType.DOCUMENT:
            cls.require_document_submission(membership=membership, document=target, user=user)

        else:
            raise PermissionDenied("Unsupported approval target.")

    @classmethod
    def can_view_internal_request(cls, *, membership, approval_request):
        if not cls.is_internal_member(membership):
            return False

        if membership.workspace_id != approval_request.workspace_id:
            return False

        if cls.can_manage(membership):
            return True

        if approval_request.requested_by_id == membership.user_id:
            return True

        return ApprovalRequestSelector.get_requests_for_reviewer(
            workspace_id=approval_request.workspace_id,
            member_id=membership.id,
            client_only=False,
            include_archived=True,
        ).filter(id=approval_request.id).exists()

    @classmethod
    def can_view_client_request(cls, *, membership, approval_request):
        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            return False

        if not cls.is_client_member(membership):
            return False

        if membership.workspace_id != approval_request.workspace_id:
            return False

        if approval_request.client_id is None:
            return False

        if approval_request.client_id != approval_request.campaign.client_id:
            return False

        if approval_request.campaign.is_archived or approval_request.client.is_archived:
            return False

        if not ClientReviewerAccessSelector.has_active_access(
            workspace_id=approval_request.workspace_id,
            client_id=approval_request.client_id, member_id=membership.id,
        ):
            return False

        return ApprovalRequestSelector.get_requests_for_reviewer(
            workspace_id=approval_request.workspace_id,
            member_id=membership.id,
            client_only=True,
            include_archived=False,
        ).filter(id=approval_request.id).exists()

    @classmethod
    def require_view(cls, *, membership, approval_request, user=None):
        cls.require_request_scope(membership=membership, approval_request=approval_request, user=user)

        if cls.can_view_internal_request(membership=membership, approval_request=approval_request):
            return

        if cls.can_view_client_request(membership=membership, approval_request=approval_request):
            return

        raise NotFound("Approval request not found.")

    @classmethod
    def require_cancel(cls, *, membership, approval_request, user):
        cls.require_request_scope(membership=membership, approval_request=approval_request, user=user)

        if cls.can_manage(membership):
            return

        if cls.is_internal_member(membership) and approval_request.requested_by_id == user.id:
            return

        raise PermissionDenied("You cannot cancel this approval request.")

    @classmethod
    def require_resubmit(cls, *, membership, previous_request, target, workflow, user):
        cls.require_request_scope(membership=membership, approval_request=previous_request, user=user)

        cls.require_submit(
            membership=membership,
            target_type=previous_request.target_type,
            target=target,
            workflow=workflow,
            user=user,
        )

        if cls.can_manage(membership):
            return

        if previous_request.requested_by_id != user.id:
            raise PermissionDenied("You cannot resubmit another user's approval request.")

    @classmethod
    def require_view_submitted_material(cls, *, membership, approval_request, user=None):
        cls.require_view(membership=membership, approval_request=approval_request, user=user)

    @classmethod
    def require_view_internal_metadata(cls, *, membership, approval_request):
        cls.require_request_scope(membership=membership, approval_request=approval_request)

        cls.require_internal_member(membership=membership, workspace_id=approval_request.workspace_id)

        if not cls.can_view_internal_request(membership=membership, approval_request=approval_request):
            raise NotFound("Approval request not found.")


class ApprovalReviewerPermission(ApprovalBasePermission):
    @classmethod
    def require_internal_reviewer(cls, *, membership, workspace_id, user=None):
        cls.require_internal_member(membership=membership, workspace_id=workspace_id, user=user)

    @classmethod
    def require_client_reviewer(cls, *, membership, approval_request, user=None):
        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            raise PermissionDenied("Client document review is not configured.")

        if approval_request.client_id is None:
            raise PermissionDenied("Client reviewer access is required.")

        if approval_request.campaign.is_archived or approval_request.client.is_archived:
            raise PermissionDenied("Archived clients or campaigns cannot receive client reviews.")

        if approval_request.client_id != approval_request.campaign.client_id:
            raise PermissionDenied("The approval request no longer belongs to this client.")

        cls.require_client_access(
            membership=membership,
            workspace_id=approval_request.workspace_id,
            client_id=approval_request.client_id,
            user=user,
        )

    @classmethod
    def require_assignment(cls, *, membership, approval_request, stage, reviewer, user):
        ApprovalRequestPermission.require_request_scope(
            membership=membership,
            approval_request=approval_request,
            user=user,
        )

        if stage.request_id != approval_request.id:
            raise NotFound("Approval stage not found.")

        if reviewer.stage_id != stage.id:
            raise NotFound("Reviewer assignment not found.")

        if reviewer.member_id != membership.id:
            raise PermissionDenied("You are not the assigned reviewer.")

        if reviewer.member.user_id != user.id:
            raise PermissionDenied("Invalid reviewer identity.")

        if stage.stage_type == ApprovalStageType.INTERNAL:
            cls.require_internal_reviewer(
                membership=membership,
                workspace_id=approval_request.workspace_id,
                user=user,
            )

        elif stage.stage_type == ApprovalStageType.CLIENT:
            cls.require_client_reviewer(
                membership=membership,
                approval_request=approval_request,
                user=user,
            )

        else:
            raise PermissionDenied("Invalid approval stage type.")

    @classmethod
    def require_view_assignment(cls, *, membership, approval_request, stage, reviewer, user):
        ApprovalRequestPermission.require_request_scope(
            membership=membership,
            approval_request=approval_request,
            user=user,
        )

        if stage.request_id != approval_request.id or reviewer.stage_id != stage.id:
            raise NotFound("Reviewer assignment not found.")

        if cls.can_manage(membership):
            return

        cls.require_assignment(
            membership=membership,
            approval_request=approval_request,
            stage=stage,
            reviewer=reviewer,
            user=user,
        )

        if reviewer.activated_at is None:
            raise NotFound("Reviewer assignment not found.")


class ApprovalDecisionPermission(ApprovalBasePermission):
    @classmethod
    def require_decision(cls, *, membership, approval_request, stage, reviewer, user):
        ApprovalReviewerPermission.require_assignment(
            membership=membership,
            approval_request=approval_request,
            stage=stage,
            reviewer=reviewer,
            user=user,
        )

        if approval_request.requested_by_id == user.id:
            raise PermissionDenied("You cannot approve your own submission.")

        if reviewer.activated_at is None:
            raise PermissionDenied("This reviewer assignment has not been activated.")

        if approval_request.target_type == ApprovalTargetType.DOCUMENT:
            if approval_request.document_id is None or approval_request.document.is_archived:
                raise PermissionDenied("Archived or missing documents cannot receive approval decisions.")
        elif approval_request.target_type == ApprovalTargetType.CONTENT:
            if approval_request.content_item_id is None or approval_request.content_item.is_archived:
                raise PermissionDenied("Archived or missing content cannot receive approval decisions.")
        else:
            raise PermissionDenied("Unsupported approval target.")

        if approval_request.campaign.is_archived:
            raise PermissionDenied("Archived campaigns cannot receive approval decisions.")

        if approval_request.client_id is not None and approval_request.client.is_archived:
            raise PermissionDenied("Archived clients cannot receive approval decisions.")

    @classmethod
    def require_view_decision(cls, *, membership, approval_request, decision, user=None):
        ApprovalRequestPermission.require_view(
            membership=membership,
            approval_request=approval_request,
            user=user,
        )

        if decision.reviewer.stage.request_id != approval_request.id:
            raise NotFound("Approval decision not found.")

        if cls.is_internal_member(membership):
            return

        if cls.is_client_member(membership):
            if decision.reviewer.stage.stage_type != ApprovalStageType.CLIENT:
                raise NotFound("Approval decision not found.")

            if decision.reviewer.member_id != membership.id:
                raise NotFound("Approval decision not found.")

            return

        raise NotFound("Approval decision not found.")


class ApprovalHistoryPermission(ApprovalBasePermission):
    @classmethod
    def require_view(cls, *, membership, approval_request, user=None):
        ApprovalRequestPermission.require_view(
            membership=membership,
            approval_request=approval_request,
            user=user,
        )

    @classmethod
    def require_full_history(cls, *, membership, approval_request):
        ApprovalRequestPermission.require_view_internal_metadata(
            membership=membership,
            approval_request=approval_request,
        )

    @classmethod
    def require_target_history(cls, *, membership, workspace_id):
        cls.require_management(membership=membership, workspace_id=workspace_id)

    @classmethod
    def get_visible_decisions(cls, *, membership, approval_request, queryset):
        cls.require_view(membership=membership, approval_request=approval_request)

        queryset = queryset.filter(
            reviewer__stage__request_id=approval_request.id,
            reviewer__member__workspace_id=approval_request.workspace_id,
        )

        if cls.is_internal_member(membership):
            return queryset

        if cls.is_client_member(membership):
            return queryset.filter(
                reviewer__stage__stage_type=ApprovalStageType.CLIENT,
                reviewer__member_id=membership.id,
            )

        return queryset.none()

    @classmethod
    def get_visible_stages(cls, *, membership, approval_request, queryset):
        cls.require_view(membership=membership, approval_request=approval_request)

        queryset = queryset.filter(request_id=approval_request.id)

        if cls.is_internal_member(membership):
            return queryset

        if cls.is_client_member(membership):
            return queryset.filter(
                stage_type=ApprovalStageType.CLIENT,
                reviewers__member_id=membership.id,
                reviewers__activated_at__isnull=False,
            )

        return queryset.none()

    @classmethod
    def get_visible_reviewers(cls, *, membership, approval_request, queryset):
        cls.require_view(membership=membership, approval_request=approval_request)

        queryset = queryset.filter(
            stage__request_id=approval_request.id,
            member__workspace_id=approval_request.workspace_id,
        )

        if cls.is_internal_member(membership):
            return queryset

        if cls.is_client_member(membership):
            return queryset.filter(
                stage__stage_type=ApprovalStageType.CLIENT,
                member_id=membership.id,
                activated_at__isnull=False,
            )

        return queryset.none()


class ApprovalQueuePermission(ApprovalBasePermission):
    @classmethod
    def require_personal_queue(cls, *, membership, workspace_id, user):
        cls.require_valid_membership(
            membership=membership,
            workspace_id=workspace_id,
            user=user,
        )

        if not cls.is_internal_member(membership) and not cls.is_client_member(membership):
            raise PermissionDenied("You cannot access the approval review queue.")

    @classmethod
    def require_management_queue(cls, *, membership, workspace_id, user):
        cls.require_management(
            membership=membership,
            workspace_id=workspace_id,
            user=user,
        )

    @classmethod
    def require_summary(cls, *, membership, workspace_id, user):
        cls.require_management(
            membership=membership,
            workspace_id=workspace_id,
            user=user,
        )

    @classmethod
    def get_personal_queue_stage_type(cls, *, membership, workspace_id, user):
        cls.require_personal_queue(
            membership=membership,
            workspace_id=workspace_id,
            user=user,
        )

        if cls.is_internal_member(membership):
            return ApprovalStageType.INTERNAL

        if cls.is_client_member(membership):
            return ApprovalStageType.CLIENT

        raise PermissionDenied("Invalid reviewer membership.")