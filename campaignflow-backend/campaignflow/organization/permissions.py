from rest_framework.exceptions import PermissionDenied

from .models import Workspace, WorkspaceMember
from .selectors import WorkspaceMemberSelector


class WorkspacePermission:
    ADMIN_ROLES = frozenset({WorkspaceMember.Role.ADMIN})
    MANAGEMENT_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER})
    CONTRIBUTOR_ROLES = frozenset({WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER})
    VIEWER_ROLES = frozenset(WorkspaceMember.Role.values)

    @staticmethod
    def require_active_user(user):
        if user is None or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Workspace access denied.")

    @classmethod
    def get_member_or_raise(cls, *, user, workspace: Workspace) -> WorkspaceMember:
        cls.require_active_user(user)

        member = WorkspaceMemberSelector.get_by_user_and_workspace(user=user, workspace=workspace)

        if member is None:
            raise PermissionDenied("Workspace access denied.")

        return member

    @staticmethod
    def has_role(*, membership: WorkspaceMember, allowed_roles) -> bool:
        return membership is not None and membership.role in allowed_roles

    @classmethod
    def can_manage(cls, *, membership: WorkspaceMember) -> bool:
        return cls.has_role(membership=membership, allowed_roles=cls.MANAGEMENT_ROLES)

    @classmethod
    def can_contribute(cls, *, membership: WorkspaceMember) -> bool:
        return cls.has_role(membership=membership, allowed_roles=cls.CONTRIBUTOR_ROLES)

    @classmethod
    def is_admin(cls, *, membership: WorkspaceMember) -> bool:
        return cls.has_role(membership=membership, allowed_roles=cls.ADMIN_ROLES)

    @classmethod
    def require_roles(cls, *, user, workspace: Workspace, allowed_roles) -> WorkspaceMember:
        member = cls.get_member_or_raise(user=user, workspace=workspace)

        if not cls.has_role(membership=member, allowed_roles=allowed_roles):
            raise PermissionDenied("You do not have permission to perform this action.")

        return member

    @classmethod
    def require_admin(cls, *, user, workspace: Workspace) -> WorkspaceMember:
        return cls.require_roles(user=user, workspace=workspace, allowed_roles=cls.ADMIN_ROLES)

    @classmethod
    def require_manager(cls, *, user, workspace: Workspace) -> WorkspaceMember:
        return cls.require_roles(user=user, workspace=workspace, allowed_roles=cls.MANAGEMENT_ROLES)

    @classmethod
    def require_contributor(cls, *, user, workspace: Workspace) -> WorkspaceMember:
        return cls.require_roles(user=user, workspace=workspace, allowed_roles=cls.CONTRIBUTOR_ROLES)

    @classmethod
    def require_view(cls, *, user, workspace: Workspace) -> WorkspaceMember:
        return cls.require_roles(user=user, workspace=workspace, allowed_roles=cls.VIEWER_ROLES)


class WorkspaceAvailabilityPermission:
    @staticmethod
    def require_view(*, user, workspace: Workspace) -> WorkspaceMember:
        return WorkspacePermission.require_view(user=user, workspace=workspace)

    @staticmethod
    def can_manage(*, membership: WorkspaceMember, target_member: WorkspaceMember) -> bool:
        if membership is None or target_member is None:
            return False

        if membership.workspace_id != target_member.workspace_id:
            return False

        if WorkspacePermission.can_manage(membership=membership):
            return True

        return membership.role == WorkspaceMember.Role.MEMBER and membership.id == target_member.id

    @classmethod
    def require_manage(cls, *, user, workspace: Workspace, target_member: WorkspaceMember) -> WorkspaceMember:
        acting_member = WorkspacePermission.get_member_or_raise(user=user, workspace=workspace)

        if target_member is None or target_member.workspace_id != workspace.id:
            raise PermissionDenied("Member does not belong to this workspace.")

        if not cls.can_manage(membership=acting_member, target_member=target_member):
            raise PermissionDenied("You do not have permission to manage this availability.")

        return acting_member


class WorkspaceWorkloadPermission:
    @staticmethod
    def can_view(*, membership: WorkspaceMember) -> bool:
        return WorkspacePermission.can_manage(membership=membership)

    @staticmethod
    def require_view(*, user, workspace: Workspace) -> WorkspaceMember:
        return WorkspacePermission.require_manager(user=user, workspace=workspace)