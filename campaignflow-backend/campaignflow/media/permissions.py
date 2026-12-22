from rest_framework.exceptions import PermissionDenied, ValidationError
from campaignflow.approvals.permissions import ApprovalBasePermission
from campaignflow.content.permissions import ContentPermission
from campaignflow.content.enums import ContentStatus
from campaignflow.content.constants import EDITABLE_CONTENT_STATUSES
from campaignflow.documents.permissions import TaskAttachmentPermission, DocumentPermission


class MediaPermission(ApprovalBasePermission):
    @classmethod
    def internal(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        cls.require_internal_member(membership=membership, workspace_id=workspace_id, user=user)
        return membership

    @classmethod
    def manage(cls, membership, user):
        cls.require_management(membership=membership, workspace_id=membership.workspace_id, user=user)

    @classmethod
    def edit_asset(cls, membership, asset, user):
        if asset.created_by_id != user.pk and not cls.can_manage(membership):
            raise PermissionDenied("Only the uploader or management may edit this asset.")

    @classmethod
    def edit_content(cls, membership, content, user):
        if content.status in EDITABLE_CONTENT_STATUSES:
            ContentPermission.require_edit(membership=membership, content_item=content)
            return
        if content.status in (ContentStatus.IN_REVIEW, ContentStatus.APPROVED, ContentStatus.SCHEDULED):
            cls.manage(membership, user)
            return
        raise ValidationError({"status": "This content cannot be modified."})

    @staticmethod
    def edit_task(membership, task):
        TaskAttachmentPermission.require_upload(membership=membership, task=task)

    @staticmethod
    def edit_document(membership, document):
        DocumentPermission.require_edit(membership=membership, document=document)
