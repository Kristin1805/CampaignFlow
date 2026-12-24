from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.approvals.permissions import ApprovalBasePermission
from campaignflow.organization.models import WorkspaceMember


class NotificationPermission:
    INTERNAL = ApprovalBasePermission.INTERNAL_ROLES
    MANAGEMENT = ApprovalBasePermission.MANAGEMENT_ROLES

    @classmethod
    def membership(cls, *, workspace_id, user):
        membership = ApprovalBasePermission.get_membership(workspace_id=workspace_id, user=user)
        if membership.role not in WorkspaceMember.Role.values:
            raise PermissionDenied("Invalid workspace membership.")
        return membership

    @classmethod
    def refresh(cls, *, membership, lock=False):
        queryset = WorkspaceMember.objects.filter(pk=membership.pk, workspace_id=membership.workspace_id, user_id=membership.user_id, user__is_active=True).select_related("workspace", "user")
        if lock:
            queryset = queryset.select_for_update(of=("self",))
        result = queryset.first()
        if result is None:
            raise NotFound("Workspace not found.")
        return result
