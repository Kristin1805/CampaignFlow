from campaignflow.campaigns.permissions import CampaignPermission


class FinancePermission:
    @staticmethod
    def require_access(*, workspace_id, user):
        membership = CampaignPermission.get_membership(workspace_id=workspace_id, user=user)
        CampaignPermission.require_management(membership=membership)
        return membership

    @staticmethod
    def require_admin(*, workspace_id, user):
        membership = CampaignPermission.get_membership(workspace_id=workspace_id, user=user)
        CampaignPermission.require_admin(membership=membership)
        return membership
