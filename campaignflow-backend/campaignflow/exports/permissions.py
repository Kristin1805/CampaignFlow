from rest_framework.exceptions import PermissionDenied

from campaignflow.approvals.permissions import ApprovalBasePermission


class ExportPermission(ApprovalBasePermission):
    @classmethod
    def management(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        if not cls.can_manage(membership):
            raise PermissionDenied("Only active workspace admins and managers can export data.")
        return membership
