from rest_framework.exceptions import NotFound, PermissionDenied
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class OptimizerPermission:
    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    @staticmethod
    def require_active_user(*, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("An active authenticated user is required.")

    @classmethod
    def require_membership(cls, *, campaign, user):
        cls.require_active_user(user=user)

        membership = WorkspaceSelector.get_membership(
            workspace_id=campaign.workspace_id, user=user,
        )

        if membership is None:
            raise NotFound("Campaign not found.")

        return membership

    @classmethod
    def require_management(cls, *, campaign, user):
        membership = cls.require_membership(campaign=campaign, user=user)

        if membership.role not in cls.MANAGEMENT_ROLES:
            raise PermissionDenied("Only workspace admins and managers can access optimization.")

        return membership
