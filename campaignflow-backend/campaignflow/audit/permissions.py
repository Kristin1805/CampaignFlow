from rest_framework.exceptions import NotFound, PermissionDenied
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class AuditPermission:
    @staticmethod
    def require_admin(*, workspace_id, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)
        if membership is None:
            raise NotFound("Workspace not found.")
        if membership.role != WorkspaceMember.Role.ADMIN:
            raise PermissionDenied("Only workspace admins can access the audit log.")
        return membership
