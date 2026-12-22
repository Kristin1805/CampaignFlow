from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.approvals.permissions import ApprovalBasePermission
from campaignflow.documents.permissions import DocumentPermission
from .enums import ImportTarget


class ImportPermission(ApprovalBasePermission):
    @classmethod
    def management(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        if not cls.can_manage(membership):
            raise PermissionDenied("Only workspace admins and managers can import data.")
        return membership

    @staticmethod
    def require_campaign_scope(*, member, campaign, client_id):
        if (campaign.workspace_id != member.workspace_id or campaign.client_id != client_id
                or campaign.is_archived or (campaign.client_id is not None
                and (campaign.client.workspace_id != member.workspace_id or campaign.client.is_archived))):
            raise NotFound("Active campaign not found.")

    @classmethod
    def require_target(cls, *, membership, job, campaign, table=None):
        cls.require_campaign_scope(member=membership, campaign=campaign, client_id=job.client_id)
        if job.target == ImportTarget.DOCUMENT_ROWS:
            if table is None or table.document.campaign_id != campaign.pk or table.document.is_archived:
                raise NotFound("Document table not found.")
            DocumentPermission.require_content_edit(membership=membership, document=table.document)
