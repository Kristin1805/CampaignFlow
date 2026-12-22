from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.content.constants import (
    EDITABLE_CONTENT_STATUSES,
    MEMBER_CONTENT_TRANSITIONS,
    CALENDAR_RESCHEDULABLE_STATUSES,
    CONTENT_APPROVAL_SUBMISSION_STATUSES,
)
from campaignflow.content.enums import ContentStatus
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class ContentPermission:
    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    INTERNAL_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
        WorkspaceMember.Role.MEMBER,
    })

    @staticmethod
    def is_active_user(*, user):
        return bool(
            user
            and user.is_authenticated
            and user.is_active
        )

    @classmethod
    def is_valid_membership(cls, *, membership):
        return bool(
            membership
            and cls.is_active_user(user=membership.user)
        )

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        if not cls.is_active_user(user=user):
            raise PermissionDenied("Authentication required.")

        membership = WorkspaceSelector.get_membership(
            workspace_id=workspace_id, user=user,
        )

        if membership is None:
            raise NotFound("Workspace not found.")

        cls.require_valid_membership(
            membership=membership, workspace_id=workspace_id, user=user,
        )

        return membership

    @classmethod
    def require_valid_membership(cls, *, membership, workspace_id, user=None):
        if not cls.is_valid_membership(membership=membership):
            raise PermissionDenied("Invalid workspace membership.")

        if membership.workspace_id != workspace_id:
            raise NotFound("Workspace not found.")

        if user is not None:
            if not cls.is_active_user(user=user):
                raise PermissionDenied("Authentication required.")

            if membership.user_id != user.id:
                raise PermissionDenied("Invalid workspace membership.")

    @classmethod
    def is_management(cls, *, membership):
        return (
            cls.is_valid_membership(membership=membership)
            and membership.role in cls.MANAGEMENT_ROLES
        )

    @classmethod
    def require_management(cls, *, membership):
        if not cls.is_management(membership=membership):
            raise PermissionDenied("You cannot manage workspace content.")

    @classmethod
    def can_view(cls, *, membership):
        return (
            cls.is_valid_membership(membership=membership)
            and membership.role in cls.INTERNAL_ROLES
        )

    @classmethod
    def require_view(cls, *, membership):
        if not cls.can_view(membership=membership):
            raise PermissionDenied("You cannot view workspace content.")

    @staticmethod
    def belongs_to_workspace(*, membership, content_item):
        return bool(
            membership
            and content_item
            and content_item.campaign.workspace_id == membership.workspace_id
        )

    @staticmethod
    def is_active_content(*, content_item):
        return (
            not content_item.is_archived
            and not content_item.campaign.is_archived
        )

    @classmethod
    def is_assigned_member(cls, *, membership, content_item):
        return (
            cls.is_valid_membership(membership=membership)
            and membership.role == WorkspaceMember.Role.MEMBER
            and content_item.assignee_id == membership.id
        )

    @classmethod
    def require_content_scope(cls, *, membership, content_item):
        cls.require_view(membership=membership)

        if not cls.belongs_to_workspace(
            membership=membership, content_item=content_item,
        ):
            raise NotFound("Content item not found.")

    @classmethod
    def require_active_content(cls, *, membership, content_item):
        cls.require_content_scope(
            membership=membership, content_item=content_item,
        )

        if not cls.is_active_content(content_item=content_item):
            raise PermissionDenied("Archived content cannot be modified.")

    @classmethod
    def can_manage_content(cls, *, membership, content_item):
        return (
            cls.belongs_to_workspace(
                membership=membership, content_item=content_item,
            )
            and cls.is_active_content(content_item=content_item)
            and cls.is_management(membership=membership)
        )

    @classmethod
    def can_edit(cls, *, membership, content_item):
        return (
            cls.can_view(membership=membership)
            and cls.belongs_to_workspace(
                membership=membership, content_item=content_item,
            )
            and cls.is_active_content(content_item=content_item)
            and content_item.status in EDITABLE_CONTENT_STATUSES
            and (
                cls.is_management(membership=membership)
                or cls.is_assigned_member(
                    membership=membership, content_item=content_item,
                )
            )
        )

    @classmethod
    def require_edit(cls, *, membership, content_item):
        cls.require_active_content(
            membership=membership, content_item=content_item,
        )

        if not cls.can_edit(
            membership=membership, content_item=content_item,
        ):
            raise PermissionDenied("You cannot edit this content.")

    @classmethod
    def can_change_status(cls, *, membership, content_item, new_status):
        if not cls.can_view(membership=membership):
            return False

        if not cls.belongs_to_workspace(
            membership=membership, content_item=content_item,
        ):
            return False

        if not cls.is_active_content(content_item=content_item):
            return False

        if content_item.status == ContentStatus.PUBLISHED:
            return False

        if cls.is_management(membership=membership):
            return True

        return (
            content_item.status in EDITABLE_CONTENT_STATUSES
            and new_status in MEMBER_CONTENT_TRANSITIONS
            and cls.is_assigned_member(
                membership=membership, content_item=content_item,
            )
        )

    @classmethod
    def require_status_change(cls, *, membership, content_item, new_status):
        cls.require_active_content(
            membership=membership, content_item=content_item,
        )

        if not cls.can_change_status(
            membership=membership,
            content_item=content_item,
            new_status=new_status,
        ):
            raise PermissionDenied("You cannot perform this status transition.")

    @classmethod
    def can_submit_for_approval(cls, *, membership, content_item):
        return (
            cls.can_view(membership=membership)
            and cls.belongs_to_workspace(
                membership=membership, content_item=content_item,
            )
            and cls.is_active_content(content_item=content_item)
            and content_item.status in CONTENT_APPROVAL_SUBMISSION_STATUSES
            and (
                cls.is_management(membership=membership)
                or cls.is_assigned_member(
                    membership=membership, content_item=content_item,
                )
            )
        )

    @classmethod
    def require_submit_for_approval(cls, *, membership, content_item):
        cls.require_active_content(
            membership=membership, content_item=content_item,
        )

        if not cls.can_submit_for_approval(
            membership=membership, content_item=content_item,
        ):
            raise PermissionDenied("You cannot submit this content for approval.")

    @classmethod
    def can_reschedule(cls, *, membership, content_item):
        return (
            cls.can_manage_content(
                membership=membership, content_item=content_item,
            )
            and content_item.status in CALENDAR_RESCHEDULABLE_STATUSES
        )

    @classmethod
    def require_reschedule(cls, *, membership, content_item):
        cls.require_active_content(
            membership=membership, content_item=content_item,
        )

        cls.require_management(membership=membership)

        if not cls.can_reschedule(
            membership=membership, content_item=content_item,
        ):
            raise PermissionDenied("Content cannot be rescheduled in its current state.")

    @classmethod
    def can_archive(cls, *, membership, content_item):
        return cls.can_manage_content(
            membership=membership, content_item=content_item,
        )

    @classmethod
    def require_archive(cls, *, membership, content_item):
        cls.require_active_content(
            membership=membership, content_item=content_item,
        )

        cls.require_management(membership=membership)

    @classmethod
    def get_calendar_actions(cls, *, membership, content_item):
        can_view = (
            cls.belongs_to_workspace(
                membership=membership, content_item=content_item,
            )
            and cls.can_view(membership=membership)
        )

        can_edit = cls.can_edit(
            membership=membership, content_item=content_item,
        )

        can_reschedule = cls.can_reschedule(
            membership=membership, content_item=content_item,
        )

        can_archive = cls.can_archive(
            membership=membership, content_item=content_item,
        )

        return {
            "can_view": can_view,
            "can_edit": can_edit,
            "can_reschedule": can_reschedule,
            "can_unschedule": can_reschedule and content_item.publication_at is not None,
            "can_archive": can_archive,
        }