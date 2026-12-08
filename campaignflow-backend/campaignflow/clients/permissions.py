from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.organization.permissions import WorkspacePermission
from campaignflow.organization.selectors import WorkspaceSelector


class ClientPermission:
    VIEW_ROLES = WorkspacePermission.CONTRIBUTOR_ROLES
    MANAGEMENT_ROLES = WorkspacePermission.MANAGEMENT_ROLES

    @staticmethod
    def require_active_user(user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_active_user(user)

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        cls.require_view(membership=membership)

        return membership

    @classmethod
    def can_view(cls, *, membership):
        return membership is not None and membership.role in cls.VIEW_ROLES

    @classmethod
    def can_manage(cls, *, membership):
        return membership is not None and membership.role in cls.MANAGEMENT_ROLES

    @classmethod
    def require_view(cls, *, membership):
        if not cls.can_view(membership=membership):
            raise PermissionDenied("Client access denied.")

    @classmethod
    def require_management(cls, *, membership):
        if not cls.can_manage(membership=membership):
            raise PermissionDenied("Client management access denied.")