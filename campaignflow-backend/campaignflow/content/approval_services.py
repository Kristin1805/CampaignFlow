from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.approvals.enums import ApprovalTargetType, ApprovalRequestStatus
from campaignflow.approvals.constants import APPROVAL_REQUEST_ACTIVE_STATUSES
from campaignflow.approvals.snapshots import ContentApprovalSnapshotService

from campaignflow.content.enums import ContentStatus
from campaignflow.content.models import ContentStatusHistory
from campaignflow.content.permissions import ContentPermission
from campaignflow.content.selectors import ContentSelector

from campaignflow.content.constants import (
    CONTENT_APPROVAL_SUBMISSION_STATUSES,
    CONTENT_APPROVAL_PENDING_STATUS,
    CONTENT_APPROVAL_APPROVED_STATUS,
    CONTENT_APPROVAL_CHANGES_REQUESTED_STATUS,
    CONTENT_APPROVAL_CANCELLED_STATUS,
    CONTENT_APPROVAL_SUPERSEDED_STATUS,
    CONTENT_APPROVAL_PROTECTED_STATUSES,
    CONTENT_APPROVAL_MANAGED_STATUSES,
    CONTENT_APPROVAL_INVALIDATABLE_STATUSES,
    CONTENT_APPROVAL_STATUS_UPDATE_FIELDS,
    CONTENT_APPROVAL_HISTORY_COMMENTS,
    CONTENT_APPROVAL_LIFECYCLE_TRANSITIONS,
)


class ContentApprovalService:
    """
    Integration layer between Content and Approvals.

    ApprovalRequest is the source of truth for approval decisions.
    ContentItem.status represents the operational content lifecycle.

    Mutation methods require an active transaction and an already
    locked content item.

    Approval history and frozen snapshots must never be modified.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError(
                "Content approval mutations require an active transaction."
            )

    @staticmethod
    def validate_content_scope(*, workspace, content_item, include_archived=False):
        campaign = content_item.campaign
        if campaign.workspace_id != workspace.id:
            raise NotFound("Content item not found.")
        if campaign.client_id is not None and campaign.client.workspace_id != workspace.id:
            raise NotFound("Content item not found.")

        if not include_archived:
            if (
                content_item.is_archived
                or campaign.is_archived
                or (campaign.client_id is not None and campaign.client.is_archived)
            ):
                raise ValidationError({
                    "content_item": "Archived content cannot participate in approvals.",
                })

    @classmethod
    def validate_request_scope(cls, *, workspace, content_item, approval_request, include_archived=False):
        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
            include_archived=include_archived,
        )

        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type != ApprovalTargetType.CONTENT:
            raise ValidationError({
                "target_type": "Approval request is not a content approval.",
            })

        if approval_request.content_item_id != content_item.id:
            raise ValidationError({
                "approval_request": "Approval request belongs to another content item.",
            })

        if approval_request.campaign_id != content_item.campaign_id:
            raise ValidationError({
                "approval_request": "Approval request belongs to another campaign.",
            })

        if not include_archived:
            if approval_request.client_id != content_item.campaign.client_id:
                raise ValidationError({
                    "approval_request": "Approval request client scope has changed.",
                })

    @classmethod
    def get_locked_content(cls, *, workspace, content_id, include_archived=False):
        cls.require_atomic_transaction()

        content_item = ContentSelector.get_for_approval_update(
            workspace=workspace, content_id=content_id,
            include_archived=include_archived,
        )

        if content_item is None:
            raise NotFound("Content item not found.")

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
            include_archived=include_archived,
        )

        return content_item

    @staticmethod
    def validate_model(instance):
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            detail = (
                exc.message_dict
                if hasattr(exc, "message_dict")
                else exc.messages
            )

            raise ValidationError(detail) from exc

    @staticmethod
    def get_active_request(*, workspace, content_item, for_update=False):
        return ContentSelector.get_active_approval(
            workspace=workspace,
            content_id=content_item.id,
            for_update=for_update,
        )

    @staticmethod
    def get_latest_request(*, workspace, content_item):
        return ContentSelector.get_latest_approval(
            workspace=workspace, content_id=content_item.id,
        )

    @staticmethod
    def get_latest_approved_request(*, workspace, content_item):
        return ContentSelector.get_latest_approved_request(
            workspace=workspace, content_id=content_item.id,
        )

    @classmethod
    def has_approval_history(cls, *, workspace, content_item):
        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
            include_archived=True,
        )

        return cls.get_latest_request(
            workspace=workspace, content_item=content_item,
        ) is not None

    @classmethod
    def get_current_snapshot_hash(cls, *, workspace, content_item):
        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        return ContentApprovalSnapshotService.get_current_hash(
            workspace=workspace, content_item=content_item,
        )

    @classmethod
    def is_request_current(cls, *, workspace, content_item, approval_request):
        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
            include_archived=True,
        )

        if approval_request.workspace_id != workspace.id:
            raise NotFound("Approval request not found.")

        if approval_request.target_type != ApprovalTargetType.CONTENT:
            return False

        if approval_request.content_item_id != content_item.id:
            return False

        if approval_request.campaign_id != content_item.campaign_id:
            return False

        if approval_request.client_id != content_item.campaign.client_id:
            return False

        if (
            content_item.is_archived
            or content_item.campaign.is_archived
            or (
                content_item.campaign.client_id is not None
                and content_item.campaign.client.is_archived
            )
        ):
            return False

        ContentApprovalSnapshotService.validate_request_snapshot(
            approval_request=approval_request,
        )

        return not ContentApprovalSnapshotService.is_stale(
            workspace=workspace,
            approval_request=approval_request,
            content_item=content_item,
        )

    @classmethod
    def get_current_approved_request(cls, *, workspace, content_item):
        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        approval_request = cls.get_latest_request(
            workspace=workspace, content_item=content_item,
        )

        if approval_request is None:
            return None

        if approval_request.status != ApprovalRequestStatus.APPROVED:
            return None

        if not cls.is_request_current(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
        ):
            return None

        return approval_request

    @classmethod
    def has_current_approval(cls, *, workspace, content_item):
        return cls.get_current_approved_request(
            workspace=workspace, content_item=content_item,
        ) is not None

    @classmethod
    def require_current_approval(cls, *, workspace, content_item):
        approval_request = cls.get_current_approved_request(
            workspace=workspace, content_item=content_item,
        )

        if approval_request is None:
            raise ValidationError({
                "approval": "Content requires a current approved approval request.",
            })

        return approval_request

    @classmethod
    def require_no_active_approval(cls, *, workspace, content_item):
        cls.require_atomic_transaction()

        approval_request = cls.get_active_request(
            workspace=workspace, content_item=content_item,
            for_update=True,
        )

        if approval_request is not None:
            raise ValidationError({
                "approval": "Content already has an active approval request.",
            })

    @classmethod
    def validate_submission(cls, *, workspace, content_item, membership, user):
        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        ContentPermission.require_valid_membership(
            membership=membership, workspace_id=workspace.id,
            user=user,
        )

        ContentPermission.require_submit_for_approval(
            membership=membership, content_item=content_item,
        )

        if content_item.status not in CONTENT_APPROVAL_SUBMISSION_STATUSES:
            raise ValidationError({
                "status": "Content cannot be submitted for approval in its current state.",
            })

        cls.require_no_active_approval(
            workspace=workspace, content_item=content_item,
        )

        return content_item

    @staticmethod
    def validate_lifecycle_transition(*, current_status, new_status):
        if current_status == new_status:
            return

        allowed_statuses = CONTENT_APPROVAL_LIFECYCLE_TRANSITIONS.get(
            current_status, frozenset(),
        )

        if new_status not in allowed_statuses:
            raise ValidationError({
                "status": (
                    f"Invalid content approval lifecycle transition "
                    f"from '{current_status}' to '{new_status}'."
                ),
            })

    @staticmethod
    def record_status_history(*, content_item, previous_status, new_status, user, comment=""):
        return ContentStatusHistory.objects.create(
            content_item=content_item,
            previous_status=previous_status,
            new_status=new_status,
            changed_by=user,
            comment=comment,
        )

    @classmethod
    def _change_status(cls, *, workspace, content_item, new_status, user, comment="", include_archived=False):
        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
            include_archived=include_archived,
        )

        previous_status = content_item.status

        if previous_status == new_status:
            return content_item

        cls.validate_lifecycle_transition(
            current_status=previous_status, new_status=new_status,
        )

        content_item.status = new_status
        content_item.updated_by = user

        cls.validate_model(content_item)

        content_item.save(
            update_fields=CONTENT_APPROVAL_STATUS_UPDATE_FIELDS,
        )

        cls.record_status_history(
            content_item=content_item,
            previous_status=previous_status,
            new_status=new_status,
            user=user,
            comment=comment,
        )

        return content_item

    @classmethod
    def handle_submission(cls, *, workspace, content_item, approval_request, user):
        """
        Called after the approval request and its runtime
        configuration have been persisted.
        """

        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
        )

        if approval_request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            raise ValidationError({
                "approval_request": "Approval request is not active.",
            })

        if approval_request.requested_by_id != user.id:
            raise ValidationError({
                "approval_request": "Invalid approval submission actor.",
            })

        if not cls.is_request_current(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
        ):
            raise ValidationError({
                "approval_request": "Approval snapshot does not match the current content.",
            })

        return cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_PENDING_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["submitted"],
        )

    @classmethod
    def handle_approved(cls, *, workspace, content_item, approval_request, user):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
        )

        if approval_request.status != ApprovalRequestStatus.APPROVED:
            raise ValidationError({
                "approval_request": "Approval request is not approved.",
            })

        current_request = cls.require_current_approval(
            workspace=workspace, content_item=content_item,
        )

        if current_request.id != approval_request.id:
            raise ValidationError({
                "approval_request": "Approval request is no longer current.",
            })

        return cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_APPROVED_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["approved"],
        )

    @classmethod
    def handle_changes_requested(cls, *, workspace, content_item, approval_request, user):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
        )

        if approval_request.status != ApprovalRequestStatus.CHANGES_REQUESTED:
            raise ValidationError({
                "approval_request": "Approval request has no requested changes.",
            })

        latest_request = cls.get_latest_request(
            workspace=workspace, content_item=content_item,
        )

        if latest_request is None or latest_request.id != approval_request.id:
            raise ValidationError({
                "approval_request": "Approval request is no longer current.",
            })

        return cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_CHANGES_REQUESTED_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["changes_requested"],
        )

    @classmethod
    def handle_cancelled(cls, *, workspace, content_item, approval_request, user):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
            include_archived=True,
        )

        if approval_request.status != ApprovalRequestStatus.CANCELLED:
            raise ValidationError({
                "approval_request": "Approval request is not cancelled.",
            })

        if content_item.is_archived or content_item.campaign.is_archived:
            return content_item

        latest_request = cls.get_latest_request(
            workspace=workspace, content_item=content_item,
        )

        if latest_request is None or latest_request.id != approval_request.id:
            return content_item

        if content_item.status != CONTENT_APPROVAL_PENDING_STATUS:
            return content_item

        return cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_CANCELLED_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["cancelled"],
        )

    @classmethod
    def handle_superseded(cls, *, workspace, content_item, approval_request, user):
        cls.require_atomic_transaction()

        cls.validate_request_scope(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
            include_archived=True,
        )

        if approval_request.status != ApprovalRequestStatus.SUPERSEDED:
            raise ValidationError({
                "approval_request": "Approval request is not superseded.",
            })

        from campaignflow.approvals.selectors import ApprovalRequestSelector

        if approval_request.client_id != content_item.campaign.client_id:
            raise ValidationError({
                "approval_request": "Approval request client scope has changed.",
            })

        latest_request = ApprovalRequestSelector.get_latest_for_target(
            workspace_id=workspace.pk,
            target_type=ApprovalTargetType.CONTENT,
            target_id=content_item.pk,
            include_archived=True,
        )

        if latest_request is None or latest_request.pk != approval_request.pk:
            return content_item

        if content_item.status != CONTENT_APPROVAL_PENDING_STATUS:
            return content_item

        if content_item.is_archived or content_item.campaign.is_archived:
            # Archival has already been persisted. Do not run full_clean()
            # against unrelated fields that may require an active campaign.
            # Only the validated approval-managed status and history change.
            previous_status = content_item.status
            new_status = CONTENT_APPROVAL_SUPERSEDED_STATUS
            cls.validate_lifecycle_transition(
                current_status=previous_status, new_status=new_status,
            )
            if previous_status == new_status:
                return content_item

            content_item.status = new_status
            content_item.updated_by = user
            content_item.save(update_fields=CONTENT_APPROVAL_STATUS_UPDATE_FIELDS)
            cls.record_status_history(
                content_item=content_item,
                previous_status=previous_status,
                new_status=new_status,
                user=user,
                comment=CONTENT_APPROVAL_HISTORY_COMMENTS["superseded"],
            )
            return content_item

        return cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_SUPERSEDED_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["superseded"],
        )

    @classmethod
    def sync_request_status(cls, *, workspace, content_item, approval_request, user):
        """
        Synchronize content status after an approval lifecycle event.

        This method does not authorize or execute reviewer decisions.
        The calling approval service must perform those checks.
        """

        cls.require_atomic_transaction()

        status = approval_request.status

        if status in APPROVAL_REQUEST_ACTIVE_STATUSES:
            return cls.handle_submission(
                workspace=workspace,
                content_item=content_item,
                approval_request=approval_request,
                user=user,
            )

        handlers = {
            ApprovalRequestStatus.APPROVED: cls.handle_approved,
            ApprovalRequestStatus.CHANGES_REQUESTED: cls.handle_changes_requested,
            ApprovalRequestStatus.CANCELLED: cls.handle_cancelled,
            ApprovalRequestStatus.SUPERSEDED: cls.handle_superseded,
        }

        handler = handlers.get(status)

        if handler is None:
            raise ValidationError({
                "approval_request": "Unsupported approval request status.",
            })

        return handler(
            workspace=workspace,
            content_item=content_item,
            approval_request=approval_request,
            user=user,
        )

    @classmethod
    def invalidate_approved_content(cls, *, workspace, content_item, user):
        """
        Invalidate the operational approval status without
        modifying historical approved requests.
        """

        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        if content_item.status not in (
            ContentStatus.APPROVED,
            ContentStatus.SCHEDULED,
        ):
            return False

        if cls.has_current_approval(
            workspace=workspace, content_item=content_item,
        ):
            return False

        cls._change_status(
            workspace=workspace,
            content_item=content_item,
            new_status=CONTENT_APPROVAL_SUPERSEDED_STATUS,
            user=user,
            comment=CONTENT_APPROVAL_HISTORY_COMMENTS["approval_invalidated"],
        )

        return True

    @classmethod
    def handle_content_mutation(cls, *, workspace, content_item, user):
        """
        Called after content fields have been persisted and before
        the surrounding transaction commits.

        Non-material changes do not invalidate approval snapshots.
        """

        from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService

        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        approval_request, superseded = ApprovalLifecycleService.handle_content_mutation(
            workspace=workspace, content_item=content_item,
        )

        if superseded:
            cls.handle_superseded(
                workspace=workspace,
                content_item=content_item,
                approval_request=approval_request,
                user=user,
            )

        invalidated = False

        if content_item.status in CONTENT_APPROVAL_INVALIDATABLE_STATUSES:
            if content_item.status in (
                ContentStatus.APPROVED,
                ContentStatus.SCHEDULED,
            ):
                invalidated = cls.invalidate_approved_content(
                    workspace=workspace,
                    content_item=content_item,
                    user=user,
                )

        return {
            "approval_request": approval_request,
            "superseded": superseded,
            "approval_invalidated": invalidated,
            "content_item": content_item,
        }

    @classmethod
    def handle_content_archived(cls, *, workspace, content_item, user):
        """
        Called after content archival has been persisted.

        Archived content cannot retain an active approval request.
        """

        from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService

        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace,
            content_item=content_item,
            include_archived=True,
        )

        if not content_item.is_archived:
            raise ValidationError({
                "content_item": "Content must be archived before closing its approvals.",
            })

        approval_request, superseded = ApprovalLifecycleService.handle_content_archived(
            workspace=workspace, content_item=content_item,
        )

        if superseded:
            cls.handle_superseded(
                workspace=workspace,
                content_item=content_item,
                approval_request=approval_request,
                user=user,
            )

        return {
            "approval_request": approval_request,
            "superseded": superseded,
            "content_item": content_item,
        }

    @classmethod
    def validate_manual_status_transition(cls, *, workspace, content_item, new_status):
        """
        Protect standard Content API status transitions.

        Approval-managed transitions must be executed by the
        approval workflow, not by a generic content update.
        """

        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        if new_status not in ContentStatus.values:
            raise ValidationError({
                "status": "Invalid content status.",
            })

        if content_item.status == new_status:
            if new_status in (
                ContentStatus.APPROVED,
                ContentStatus.SCHEDULED,
            ):
                cls.require_current_approval(
                    workspace=workspace, content_item=content_item,
                )

            return

        if content_item.status == ContentStatus.PUBLISHED:
            raise ValidationError({
                "status": "Published content cannot change status.",
            })

        active_request = cls.get_active_request(
            workspace=workspace,
            content_item=content_item,
            for_update=True,
        )

        if active_request is not None:
            raise ValidationError({
                "approval": (
                    "Content has an active approval request. "
                    "Complete or cancel the approval workflow first."
                ),
            })

        if new_status == ContentStatus.IN_REVIEW:
            raise ValidationError({
                "status": "Submit content through the approval workflow.",
            })

        if new_status == ContentStatus.CHANGES_REQUESTED:
            raise ValidationError({
                "status": "Changes must be requested through the approval workflow.",
            })

        if new_status == ContentStatus.APPROVED:
            if content_item.status != ContentStatus.SCHEDULED:
                raise ValidationError({
                    "status": "Content must be approved through the approval workflow.",
                })

            cls.require_current_approval(
                workspace=workspace, content_item=content_item,
            )

            return

        if new_status in CONTENT_APPROVAL_PROTECTED_STATUSES:
            cls.require_current_approval(
                workspace=workspace, content_item=content_item,
            )

    @classmethod
    def validate_scheduling(cls, *, workspace, content_item):
        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        if content_item.status != ContentStatus.APPROVED:
            raise ValidationError({
                "status": "Only approved content can be scheduled.",
            })

        if content_item.publication_at is None:
            raise ValidationError({
                "publication_at": "Publication date is required.",
            })

        cls.require_no_active_approval(
            workspace=workspace, content_item=content_item,
        )

        return cls.require_current_approval(
            workspace=workspace, content_item=content_item,
        )

    @classmethod
    def validate_publishing(cls, *, workspace, content_item):
        cls.require_atomic_transaction()

        cls.validate_content_scope(
            workspace=workspace, content_item=content_item,
        )

        if content_item.status != ContentStatus.SCHEDULED:
            raise ValidationError({
                "status": "Only scheduled content can be published.",
            })

        if content_item.publication_at is None:
            raise ValidationError({
                "publication_at": "Publication date is required.",
            })

        cls.require_no_active_approval(
            workspace=workspace, content_item=content_item,
        )

        return cls.require_current_approval(
            workspace=workspace, content_item=content_item,
        )

    @classmethod
    def get_approval_state(cls, *, workspace, content_item):
        """
        Read-only approval state for content detail endpoints.

        Do not call this method for every row in a large list.
        Use selector annotations for list endpoints.
        """

        cls.validate_content_scope(
            workspace=workspace,
            content_item=content_item,
            include_archived=True,
        )

        latest_request = cls.get_latest_request(
            workspace=workspace, content_item=content_item,
        )

        if latest_request is None:
            return {
                "has_approval_history": False,
                "has_active_approval": False,
                "has_current_approval": False,
                "latest_approval_id": None,
                "latest_approval_status": None,
                "is_stale": False,
            }

        is_current = cls.is_request_current(
            workspace=workspace,
            content_item=content_item,
            approval_request=latest_request,
        )

        return {
            "has_approval_history": True,
            "has_active_approval": (
                latest_request.status in APPROVAL_REQUEST_ACTIVE_STATUSES
            ),
            "has_current_approval": (
                latest_request.status == ApprovalRequestStatus.APPROVED
                and is_current
            ),
            "latest_approval_id": latest_request.id,
            "latest_approval_status": latest_request.status,
            "is_stale": not is_current,
        }