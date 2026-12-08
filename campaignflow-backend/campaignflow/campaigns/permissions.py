from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class CampaignPermission:
    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    @staticmethod
    def require_active_user(*, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_active_user(user=user)

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user,)

        if membership is None:
            raise NotFound("Workspace not found.")

        return membership

    @classmethod
    def can_manage(cls, *, membership):
        return membership is not None and membership.role in cls.MANAGEMENT_ROLES

    @staticmethod
    def can_archive(*, membership):
        return membership is not None and membership.role == WorkspaceMember.Role.ADMIN

    @classmethod
    def require_management(cls, *, membership):
        if not cls.can_manage(membership=membership):
            raise PermissionDenied("You do not have permission to manage campaigns.")

    @classmethod
    def require_admin(cls, *, membership):
        if not cls.can_archive(membership=membership):
            raise PermissionDenied("Only workspace admins can archive campaigns.")
