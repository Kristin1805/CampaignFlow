from campaignflow.content.permissions import ContentPermission


class UTMPermission:
    @staticmethod
    def view(*, workspace_id, user):
        membership = ContentPermission.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_view(membership=membership)
        return membership

    @staticmethod
    def manage(*, workspace_id, user):
        membership = ContentPermission.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)
        return membership
