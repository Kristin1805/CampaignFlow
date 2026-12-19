from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class TaskBasePermission:
    MANAGEMENT_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER})
    CONTRIBUTOR_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER})

    @staticmethod
    def require_active_user(*, user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Active authentication required.")

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_active_user(user=user)

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        return membership

    @classmethod
    def can_manage(cls, *, membership):
        return membership is not None and membership.role in cls.MANAGEMENT_ROLES

    @classmethod
    def can_contribute(cls, *, membership):
        return membership is not None and membership.role in cls.CONTRIBUTOR_ROLES


class TaskDependencyPermission(TaskBasePermission):
    @classmethod
    def require_management(cls, *, membership):
        if not cls.can_manage(membership=membership):
            raise PermissionDenied("You do not have permission to manage task dependencies.")


class TaskStatusPermission(TaskBasePermission):
    @classmethod
    def require_status_update(cls, *, membership):
        if not cls.can_contribute(membership=membership):
            raise PermissionDenied("You do not have permission to change task status.")


class TaskCommentPermission(TaskBasePermission):
    @classmethod
    def require_comment_access(cls, *, membership):
        if not cls.can_contribute(membership=membership):
            raise PermissionDenied("You do not have permission to manage comments.")

    @classmethod
    def can_edit(cls, *, membership, comment, user):
        if user is None or not user.is_authenticated or not user.is_active:
            return False

        if not cls.can_contribute(membership=membership):
            return False

        if membership.user_id != user.id:
            return False

        if comment.is_deleted:
            return False

        if comment.task.campaign.workspace_id != membership.workspace_id:
            return False

        return comment.author_id == user.id or cls.can_manage(membership=membership)

    @classmethod
    def require_edit_access(cls, *, membership, comment, user):
        if not cls.can_edit(membership=membership, comment=comment, user=user):
            raise PermissionDenied("You cannot modify this comment.")