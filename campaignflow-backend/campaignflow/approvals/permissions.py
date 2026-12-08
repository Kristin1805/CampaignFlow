from rest_framework.exceptions import NotFound, PermissionDenied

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