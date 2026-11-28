from rest_framework.exceptions import NotFound, PermissionDenied
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector

class OptimizerPermission:
    @staticmethod
    def require_management(*, campaign, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied('An active authenticated user is required.')
        membership = WorkspaceSelector.get_membership(workspace_id=campaign.workspace_id, user=user)
        if membership is None:
            raise NotFound('Campaign not found.')
        if membership.role not in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER):
            raise PermissionDenied('Only workspace admins and managers can access optimization.')
        return membership
