import structlog
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from campaignflow.approvals.permissions import ApprovalRequestPermission
from campaignflow.approvals.selectors import ApprovalRequestSelector
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.clients.selectors import ClientSelector
from campaignflow.documents.selectors import DocumentVersionSelector
from campaignflow.organization.selectors import WorkspaceSelector

from .enums import CommentTargetType, CommentThreadStatus, CommentVisibility
from .models import Comment, CommentThread
from .permissions import CommentPermission
from .selectors import CommentSelector, CommentTargetSelector, CommentThreadSelector
from .validators import CommentAnchorValidator, CommentInputValidator

logger = structlog.get_logger(__name__)


class CommentRevisionConflict(APIException):
    status_code = 409
    default_code = "stale_comment_revision"
    default_detail = "The comment or thread has changed. Refresh and retry."


class CommentService:
    """All comment writes use the same parent-to-child lock order as CF-066:

    workspace -> client (when present) -> campaign -> content/document
    -> approval request (when present) -> comment thread -> comment.

    No operation changes the content, document, approval decision or lifecycle.
    """

    @staticmethod
    def require_atomic():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Comment mutations require an atomic transaction.")

    @classmethod
    def get_mutation_membership(cls, *, workspace_id, user):
        cls.require_atomic()
        previous = CommentPermission.get_membership(workspace_id=workspace_id, user=user)
        workspace = WorkspaceSelector.get_for_update(workspace_id=workspace_id)
        if workspace is None:
            raise NotFound("Workspace not found.")

        # Role, active account and membership are re-read after the shared
        # workspace lock, just like CF-066 mutation services.
        membership = CommentPermission.get_membership(workspace_id=workspace_id, user=user)
        if membership.pk != previous.pk:
            raise PermissionDenied("Workspace membership has changed.")
        return workspace, membership

    @classmethod
    def lock_target(cls, *, workspace, target_type, target_id):
        cls.require_atomic()
        scope = CommentTargetSelector.get_scope(
            workspace=workspace, target_type=target_type, target_id=target_id,
        )
        if scope is None:
            raise NotFound("Comment target not found.")

        client = None
        client_id = scope["campaign__client_id"]
        if client_id is not None:
            client = ClientSelector.get_for_update(workspace=workspace, client_id=client_id)
            if client is None:
                raise NotFound("Active comment target not found.")

        campaign = CampaignSelector.get_for_update(
            workspace=workspace, campaign_id=scope["campaign_id"],
        )
        if campaign is None or campaign.client_id != client_id:
            raise NotFound("Active comment target not found.")
        campaign.client = client

        target = CommentTargetSelector.get_for_update(
            workspace=workspace, campaign=campaign, target_type=target_type, target_id=target_id,
        )
        if target is None:
            raise NotFound("Active comment target not found.")

        CommentPermission.require_active_target(target=target)
        return campaign, target

    @staticmethod
    def get_request(*, workspace, request_id, lock=False, include_snapshot=False):
        if request_id is None:
            return None
        if lock:
            result = ApprovalRequestSelector.get_for_update(
                workspace_id=workspace.pk, request_id=request_id,
                include_snapshot=include_snapshot,
            )
        else:
            result = ApprovalRequestSelector.get_by_id(
                workspace_id=workspace.pk, request_id=request_id,
                include_snapshot=include_snapshot,
            )
        if result is None:
            raise NotFound("Approval request not found.")
        return result

    @classmethod
    def preauthorize_guest_create(cls, *, workspace, membership, user, data):
        if not CommentPermission.is_client_member(membership):
            return
        if data["target_type"] != CommentTargetType.CONTENT or data["visibility"] != CommentVisibility.CLIENT:
            raise PermissionDenied("Client reviewers can only comment on their assigned content approvals.")
        request = cls.get_request(workspace=workspace, request_id=data["approval_request_id"])
        if request is None:
            raise NotFound("Approval request not found.")
        ApprovalRequestPermission.require_view(
            membership=membership, approval_request=request, user=user,
        )
        if (request.content_item_id != data["content_item_id"]
                or request.content_revision != data["content_revision"]):
            raise NotFound("Approval request not found.")

    @staticmethod
    def require_current_client_material(*, membership, request, target):
        if CommentPermission.is_client_member(membership):
            if request is None or request.content_revision != target.approval_revision:
                raise ValidationError({"approval_request_id": "This submitted content is no longer current."})

    @staticmethod
    def get_document_version(*, workspace, target, version_id):
        version = DocumentVersionSelector.get_base_queryset(
            workspace=workspace, document_id=target.pk,
        ).filter(pk=version_id).first()
        if version is None:
            raise NotFound("Document version not found.")
        return version

    @staticmethod
    def check_revision(*, instance, expected_revision):
        expected = CommentInputValidator.revision(expected_revision, field="expected_revision")
        if instance.revision != expected:
            raise CommentRevisionConflict({
                "detail": "Record has changed. Refresh and retry.",
                "expected_revision": expected,
                "current_revision": instance.revision,
            })

    @staticmethod
    def log_after_commit(*, event, thread, user, comment=None):
        metadata = {
            "workspace_id": str(thread.workspace_id),
            "thread_id": str(thread.pk),
            "target_type": thread.target_type,
            "user_id": str(user.pk),
            "comment_id": str(comment.pk) if comment is not None else None,
        }
        transaction.on_commit(lambda: logger.info(event, **metadata))

    @staticmethod
    def touch_thread(thread, *, changed_fields=()):
        thread.revision += 1
        thread.save(update_fields=[*changed_fields, "revision", "updated_at"])

    @staticmethod
    def reload_thread(*, membership, thread):
        result = CommentThreadSelector.get_by_id(
            workspace_id=membership.workspace_id, membership=membership, thread_id=thread.pk,
        )
        if result is None:
            raise NotFound("Comment thread not found.")
        return result

    @classmethod
    @transaction.atomic
    def create_thread(cls, *, workspace_id, user, data):
        clean = CommentInputValidator.validate_create(data)
        workspace, membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)
        cls.preauthorize_guest_create(
            workspace=workspace, membership=membership, user=user, data=clean,
        )
        target_id = clean["content_item_id"] if clean["target_type"] == CommentTargetType.CONTENT else clean["document_id"]
        campaign, target = cls.lock_target(
            workspace=workspace, target_type=clean["target_type"], target_id=target_id,
        )
        # Scope and authorization first; load the approval payload only after
        # checking access (via the deferred content_snapshot field on demand).
        request = cls.get_request(
            workspace=workspace, request_id=clean["approval_request_id"], lock=True,
        )
        CommentPermission.require_create(
            membership=membership, target_type=clean["target_type"], target=target,
            visibility=clean["visibility"], approval_request=request, user=user,
        )
        CommentAnchorValidator.validate_approval_scope(request=request, target=target, data=clean)
        cls.require_current_client_material(membership=membership, request=request, target=target)

        version = None
        if clean["target_type"] == CommentTargetType.DOCUMENT:
            version = cls.get_document_version(
                workspace=workspace, target=target, version_id=clean["document_version_id"],
            )

        anchor = CommentAnchorValidator.validate(
            workspace=workspace, target=target, request=request, version=version, data=clean,
        )

        thread = CommentThread(
            workspace=workspace, campaign=campaign, target_type=clean["target_type"],
            content_item=target if clean["target_type"] == CommentTargetType.CONTENT else None,
            content_revision=clean["content_revision"],
            document=target if clean["target_type"] == CommentTargetType.DOCUMENT else None,
            document_version=version, approval_request=request, visibility=clean["visibility"],
            created_by=user, **anchor,
        )
        CommentInputValidator.validate_model(thread)
        thread.save(force_insert=True)

        initial = Comment(thread=thread, author=user, is_initial=True, body=clean["body"])
        CommentInputValidator.validate_model(initial)
        initial.save(force_insert=True)

        cls.log_after_commit(event="comment_thread_created", thread=thread, user=user, comment=initial)
        return cls.reload_thread(membership=membership, thread=thread), initial

    @classmethod
    def lock_thread_context(cls, *, workspace_id, user, thread_id):
        workspace, membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)
        # Filter visibility BEFORE extracting the target ID; a client cannot
        # probe arbitrary internal target rows through guessed thread IDs.
        ref = CommentThreadSelector.get_visible_queryset(
            workspace_id=workspace.pk, membership=membership, include_archived=True,
        ).filter(pk=thread_id).values(
            "campaign_id", "target_type", "content_item_id", "document_id",
            "approval_request_id",
        ).first()
        if ref is None:
            raise NotFound("Comment thread not found.")

        target_id = ref["content_item_id"] if ref["target_type"] == CommentTargetType.CONTENT else ref["document_id"]
        campaign, target = cls.lock_target(
            workspace=workspace, target_type=ref["target_type"], target_id=target_id,
        )
        request = cls.get_request(
            workspace=workspace, request_id=ref["approval_request_id"], lock=True,
        )
        thread = CommentThreadSelector.get_by_id(
            workspace_id=workspace.pk, membership=membership,
            thread_id=thread_id, for_update=True,
        )
        if thread is None or (
            thread.campaign_id != campaign.pk
            or thread.target_type != ref["target_type"]
            or thread.content_item_id != ref["content_item_id"]
            or thread.document_id != ref["document_id"]
            or thread.approval_request_id != ref["approval_request_id"]
        ):
            raise NotFound("Comment thread not found.")

        CommentPermission.require_mutation(
            membership=membership, thread=thread, target=target, approval_request=request, user=user,
        )
        cls.require_current_client_material(membership=membership, request=request, target=target)
        return membership, thread

    @staticmethod
    def get_locked_comment(*, membership, thread, comment_id):
        comment = CommentSelector.get_by_id(
            workspace_id=membership.workspace_id, membership=membership,
            thread_id=thread.pk, comment_id=comment_id, for_update=True,
        )
        if comment is None:
            raise NotFound("Comment not found.")
        comment.thread = thread
        return comment

    @classmethod
    @transaction.atomic
    def add_reply(cls, *, workspace_id, user, thread_id, body):
        body = CommentInputValidator.body(body)
        membership, thread = cls.lock_thread_context(
            workspace_id=workspace_id, user=user, thread_id=thread_id,
        )
        CommentPermission.require_open(thread=thread)

        comment = Comment(thread=thread, author=user, is_initial=False, body=body)
        CommentInputValidator.validate_model(comment)
        comment.save(force_insert=True)
        cls.touch_thread(thread)

        cls.log_after_commit(event="comment_reply_created", thread=thread, user=user, comment=comment)
        return comment, thread.revision

    @classmethod
    @transaction.atomic
    def edit_comment(cls, *, workspace_id, user, thread_id, comment_id, body, expected_revision):
        body = CommentInputValidator.body(body)
        membership, thread = cls.lock_thread_context(
            workspace_id=workspace_id, user=user, thread_id=thread_id,
        )
        comment = cls.get_locked_comment(membership=membership, thread=thread, comment_id=comment_id)
        CommentPermission.require_edit_comment(membership=membership, thread=thread, comment=comment)
        cls.check_revision(instance=comment, expected_revision=expected_revision)

        if comment.body == body:
            return comment, thread.revision

        comment.body = body
        comment.edited_at = timezone.now()
        comment.revision += 1
        CommentInputValidator.validate_model(comment)
        comment.save(update_fields=["body", "edited_at", "revision", "updated_at"])
        cls.touch_thread(thread)

        cls.log_after_commit(event="comment_edited", thread=thread, user=user, comment=comment)
        return comment, thread.revision

    @classmethod
    @transaction.atomic
    def delete_comment(cls, *, workspace_id, user, thread_id, comment_id, expected_revision):
        membership, thread = cls.lock_thread_context(
            workspace_id=workspace_id, user=user, thread_id=thread_id,
        )
        comment = cls.get_locked_comment(membership=membership, thread=thread, comment_id=comment_id)
        CommentPermission.require_delete_comment(membership=membership, thread=thread, comment=comment)
        cls.check_revision(instance=comment, expected_revision=expected_revision)

        if comment.is_deleted:
            return comment, thread.revision

        comment.body = ""
        comment.is_deleted = True
        comment.deleted_by = user
        comment.deleted_at = timezone.now()
        comment.revision += 1
        CommentInputValidator.validate_model(comment)
        comment.save(update_fields=[
            "body", "is_deleted", "deleted_by", "deleted_at", "revision", "updated_at",
        ])
        cls.touch_thread(thread)

        cls.log_after_commit(event="comment_deleted", thread=thread, user=user, comment=comment)
        return comment, thread.revision

    @classmethod
    @transaction.atomic
    def set_resolution(cls, *, workspace_id, user, thread_id, resolved, expected_revision):
        if type(resolved) is not bool:
            raise ValidationError({"resolved": "Expected a boolean."})
        membership, thread = cls.lock_thread_context(
            workspace_id=workspace_id, user=user, thread_id=thread_id,
        )
        CommentPermission.require_change_resolution(membership=membership, thread=thread)
        cls.check_revision(instance=thread, expected_revision=expected_revision)

        new_status = CommentThreadStatus.RESOLVED if resolved else CommentThreadStatus.OPEN
        if thread.status == new_status:
            return cls.reload_thread(membership=membership, thread=thread)

        thread.status = new_status
        thread.resolved_by = user if resolved else None
        thread.resolved_at = timezone.now() if resolved else None
        cls.touch_thread(thread, changed_fields=("status", "resolved_by", "resolved_at"))

        cls.log_after_commit(
            event="comment_thread_resolved" if resolved else "comment_thread_reopened",
            thread=thread, user=user,
        )
        return cls.reload_thread(membership=membership, thread=thread)