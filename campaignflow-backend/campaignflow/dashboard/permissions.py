from rest_framework.exceptions import PermissionDenied

from campaignflow.approvals.permissions import ApprovalQueuePermission
from campaignflow.campaigns.permissions import CampaignPermission
from campaignflow.organization.models import WorkspaceMember


class DashboardPermission:
    MANAGEMENT_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER})
    INTERNAL_ROLES = MANAGEMENT_ROLES | {WorkspaceMember.Role.MEMBER}

    @staticmethod
    def membership(*, workspace_id, user):
        return CampaignPermission.get_membership(workspace_id=workspace_id, user=user)

    @classmethod
    def require_management(cls, membership):
        if membership.role not in cls.MANAGEMENT_ROLES:
            raise PermissionDenied("Only workspace admins and managers can access management dashboards.")

    @classmethod
    def require_internal(cls, membership):
        if membership.role not in cls.INTERNAL_ROLES:
            raise PermissionDenied("Internal workspace membership required.")

    @classmethod
    def require_personal(cls, membership, user):
        ApprovalQueuePermission.require_personal_queue(membership=membership, workspace_id=membership.workspace_id, user=user)

    @classmethod
    def can_view_finance(cls, membership):
        return membership.role in cls.MANAGEMENT_ROLES

    @staticmethod
    def is_guest(membership):
        return membership.role == WorkspaceMember.Role.GUEST
