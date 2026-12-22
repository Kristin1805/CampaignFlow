from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.approvals.enums import ApprovalStageType
from campaignflow.approvals.permissions import ApprovalBasePermission, ApprovalRequestPermission
from campaignflow.approvals.selectors import ApprovalRequestReviewerSelector, ApprovalRequestStageSelector
from campaignflow.content.permissions import ContentPermission
from campaignflow.documents.permissions import DocumentPermission

from .enums import CommentTargetType, CommentThreadStatus, CommentVisibility
from .selectors import CommentThreadSelector


class CommentPermission(ApprovalBasePermission):
    """Reuse CF-066 membership and reviewer authorization."""

    @classmethod
    def require_view_thread(cls, *, membership, thread, user):
        cls.require_valid_membership(
            membership=membership, workspace_id=thread.workspace_id, user=user,
        )
        if not CommentThreadSelector.get_visible_queryset(
            workspace_id=thread.workspace_id, membership=membership, include_archived=True,
        ).filter(pk=thread.pk).exists():
            raise NotFound("Comment thread not found.")

    @staticmethod
    def require_active_target(*, target):
        campaign = target.campaign
        if (target.is_archived or campaign.is_archived
                or (campaign.client_id is not None and campaign.client.is_archived)):
            raise ValidationError({"target": "Archived resources cannot receive comment changes."})

    @classmethod
    def require_pending_client_assignment(cls, *, membership, approval_request, user):
        if approval_request is None:
            raise PermissionDenied("An assigned content approval is required.")
        ApprovalRequestPermission.require_view(
            membership=membership, approval_request=approval_request, user=user,
        )
        if not ApprovalRequestReviewerSelector.get_pending_queue_queryset(
            workspace_id=membership.workspace_id, member_id=membership.pk,
            stage_type=ApprovalStageType.CLIENT,
        ).filter(stage__request_id=approval_request.pk).exists():
            raise PermissionDenied("An active, pending client review is required.")

    @classmethod
    def require_create(cls, *, membership, target_type, target, visibility, approval_request, user):
        cls.require_valid_membership(
            membership=membership, workspace_id=target.campaign.workspace_id, user=user,
        )
        cls.require_active_target(target=target)

        if approval_request is not None:
            ApprovalRequestPermission.require_view(
                membership=membership, approval_request=approval_request, user=user,
            )

        if cls.is_client_member(membership):
            if target_type != CommentTargetType.CONTENT or visibility != CommentVisibility.CLIENT:
                raise PermissionDenied("Client reviewers can only create client-visible content comments.")
            cls.require_pending_client_assignment(
                membership=membership, approval_request=approval_request, user=user,
            )
            return

        cls.require_internal_member(
            membership=membership, workspace_id=target.campaign.workspace_id, user=user,
        )
        if target_type == CommentTargetType.CONTENT:
            ContentPermission.require_view(membership=membership)
        else:
            DocumentPermission.require_view(membership=membership, document=target)

        if visibility == CommentVisibility.CLIENT:
            if (target_type != CommentTargetType.CONTENT or approval_request is None
                    or approval_request.client_id is None):
                raise ValidationError({"visibility": "Client comments require a client content approval."})
            if not ApprovalRequestStageSelector.get_stages(
                workspace_id=membership.workspace_id, request_id=approval_request.pk,
            ).filter(stage_type=ApprovalStageType.CLIENT).exists():
                raise ValidationError({"visibility": "The approval has no client review stage."})

    @classmethod
    def require_mutation(cls, *, membership, thread, target, approval_request, user):
        cls.require_view_thread(membership=membership, thread=thread, user=user)
        cls.require_active_target(target=target)
        if cls.is_client_member(membership):
            cls.require_pending_client_assignment(
                membership=membership, approval_request=approval_request, user=user,
            )

    @staticmethod
    def require_open(*, thread):
        if thread.status != CommentThreadStatus.OPEN:
            raise ValidationError({"thread": "Reopen the thread before adding or editing comments."})

    @classmethod
    def require_edit_comment(cls, *, membership, thread, comment):
        cls.require_open(thread=thread)
        if comment.thread_id != thread.pk:
            raise NotFound("Comment not found.")
        if comment.author_id != membership.user_id:
            raise PermissionDenied("Only the comment author can edit it.")
        if comment.is_deleted:
            raise ValidationError({"comment": "Deleted comments cannot be edited."})

    @classmethod
    def require_delete_comment(cls, *, membership, thread, comment):
        if comment.thread_id != thread.pk:
            raise NotFound("Comment not found.")
        if comment.author_id != membership.user_id and not cls.can_manage(membership):
            raise PermissionDenied("Only the author or workspace management can delete it.")

    @classmethod
    def require_change_resolution(cls, *, membership, thread):
        # Internal participants with view access may resolve/reopen. A guest
        # may change only a thread they started during their active review.
        if cls.is_internal_member(membership):
            return
        if cls.is_client_member(membership) and thread.created_by_id == membership.user_id:
            return
        raise PermissionDenied("You cannot change this thread's resolution.")