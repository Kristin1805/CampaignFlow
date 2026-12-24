from rest_framework.exceptions import PermissionDenied
from campaignflow.approvals.permissions import ApprovalBasePermission
from campaignflow.organization.models import WorkspaceMember


class ReportPermission:
    MANAGEMENT = ApprovalBasePermission.MANAGEMENT_ROLES

    @classmethod
    def membership(cls, *, workspace_id, user, management=False):
        membership = ApprovalBasePermission.get_membership(workspace_id=workspace_id, user=user)
        if management:
            cls.require_management(membership)
        return membership

    @classmethod
    def require_management(cls, membership):
        if membership.role not in cls.MANAGEMENT or not membership.user.is_active:
            raise PermissionDenied("Only workspace admins and managers can manage reports.")
