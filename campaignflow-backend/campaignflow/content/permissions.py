from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.content.constants import (
    EDITABLE_CONTENT_STATUSES, MEMBER_CONTENT_TRANSITIONS,
    CALENDAR_RESCHEDULABLE_STATUSES,
)
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class ContentPermission:
    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    @staticmethod
    def get_membership(*, workspace_id, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        return membership

    @classmethod
    def is_management(cls, *, membership):
        return membership.role in cls.MANAGEMENT_ROLES

    @classmethod
    def require_management(cls, *, membership):
        if not cls.is_management(membership=membership):
            raise PermissionDenied("You cannot manage workspace content.")

    @staticmethod
    def can_view(*, membership):
        return membership.role != WorkspaceMember.Role.GUEST

    @classmethod
    def require_view(cls, *, membership):
        if not cls.can_view(membership=membership):
            raise PermissionDenied("You cannot view workspace content.")

    @staticmethod
    def belongs_to_workspace(*, membership, content_item):
        return content_item.campaign.workspace_id == membership.workspace_id

    @staticmethod
    def is_active_content(*, content_item):
        return not content_item.is_archived and not content_item.campaign.is_archived

    @staticmethod
    def is_assigned_member(*, membership, content_item):
        return (
            membership.role == WorkspaceMember.Role.MEMBER
            and content_item.assignee_id == membership.id
        )

    @classmethod
    def require_active_content(cls, *, membership, content_item):
        cls.require_view(membership=membership)

        if not cls.belongs_to_workspace(membership=membership, content_item=content_item):
            raise NotFound("Content item not found.")

        if not cls.is_active_content(content_item=content_item):
            raise PermissionDenied("Archived content cannot be modified.")

    @classmethod
    def can_edit(cls, *, membership, content_item):
        return (
            cls.belongs_to_workspace(membership=membership, content_item=content_item)
            and cls.is_active_content(content_item=content_item)
            and content_item.status in EDITABLE_CONTENT_STATUSES
            and (
                cls.is_management(membership=membership)
                or cls.is_assigned_member(membership=membership, content_item=content_item)
            )
        )

    @classmethod
    def require_edit(cls, *, membership, content_item):
        cls.require_active_content(membership=membership, content_item=content_item)

        if cls.is_management(membership=membership):
            return

        if (
            content_item.status not in EDITABLE_CONTENT_STATUSES
            or not cls.is_assigned_member(membership=membership, content_item=content_item)
        ):
            raise PermissionDenied("You cannot edit this content.")

    @classmethod
    def require_status_change(cls, *, membership, content_item, new_status):
        cls.require_edit(membership=membership, content_item=content_item)

        if cls.is_management(membership=membership):
            return

        if new_status not in MEMBER_CONTENT_TRANSITIONS:
            raise PermissionDenied("You cannot perform this status transition.")

    @classmethod
    def can_reschedule(cls, *, membership, content_item):
        return (
            cls.is_management(membership=membership)
            and cls.belongs_to_workspace(membership=membership, content_item=content_item)
            and cls.is_active_content(content_item=content_item)
            and content_item.status in CALENDAR_RESCHEDULABLE_STATUSES
        )

    @classmethod
    def require_reschedule(cls, *, membership, content_item):
        cls.require_active_content(membership=membership, content_item=content_item)
        cls.require_management(membership=membership)

        if content_item.status not in CALENDAR_RESCHEDULABLE_STATUSES:
            raise PermissionDenied("Content cannot be rescheduled in its current state.")

    @classmethod
    def get_calendar_actions(cls, *, membership, content_item):
        same_workspace = cls.belongs_to_workspace(membership=membership, content_item=content_item)
        can_view = same_workspace and cls.can_view(membership=membership)
        is_active = can_view and cls.is_active_content(content_item=content_item)
        is_management = cls.is_management(membership=membership)

        can_edit = (
            is_active
            and content_item.status in EDITABLE_CONTENT_STATUSES
            and (
                is_management
                or cls.is_assigned_member(membership=membership, content_item=content_item)
            )
        )

        can_reschedule = (
            is_active
            and is_management
            and content_item.status in CALENDAR_RESCHEDULABLE_STATUSES
        )

        return {
            "can_view": can_view,
            "can_edit": can_edit,
            "can_reschedule": can_reschedule,
            "can_unschedule": can_reschedule and content_item.publication_at is not None,
            "can_archive": is_active and is_management,
        }
