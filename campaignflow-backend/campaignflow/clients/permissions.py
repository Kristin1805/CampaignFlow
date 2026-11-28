from rest_framework.exceptions import NotFound, PermissionDenied
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class ClientPermission:
    @staticmethod
    def get_membership(*, workspace_id, user):
        if not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)
        if membership is None:
            raise NotFound("Workspace not found.")
        if membership.role == WorkspaceMember.Role.GUEST:
            raise PermissionDenied("Client access denied.")
        return membership

    @staticmethod
    def require_management(*, membership):
        if membership.role not in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER):
            raise PermissionDenied("Client management access denied.")
