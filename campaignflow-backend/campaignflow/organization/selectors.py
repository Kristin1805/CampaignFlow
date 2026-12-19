from datetime import datetime
from uuid import UUID

from attrs import asdict, define
from django.contrib.auth import get_user_model
from django.db.models import QuerySet, Prefetch

from campaignflow.organization.models import Workspace, WorkspaceMember, Skill, WorkspaceMemberSkill, WorkspaceInvitation, WorkspaceMemberTimeOff, WorkspaceMemberAvailability


User = get_user_model()


class WorkspaceMemberSelector:
    @staticmethod
    def get_scoped_queryset(*, workspace_id: UUID) -> QuerySet[WorkspaceMember]:
        return WorkspaceMember.objects.filter(workspace_id=workspace_id)

    @classmethod
    def get_active_members_queryset(cls, *, workspace_id: UUID, include_guests=False) -> QuerySet[WorkspaceMember]:
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id).filter(user__is_active=True)

        if not include_guests:
            queryset = queryset.exclude(role=WorkspaceMember.Role.GUEST)

        return queryset

    @classmethod
    def get_reference_members(cls, *, workspace_id: UUID, member_ids) -> QuerySet[WorkspaceMember]:
        return cls.get_active_members_queryset(workspace_id=workspace_id).filter(id__in=member_ids).select_related("user")

    @classmethod
    def get_members_by_ids(cls, *, workspace_id: UUID, member_ids, active_only=True) -> dict[str, WorkspaceMember]:
        member_ids = set(member_ids)

        if not member_ids:
            return {}

        queryset = cls.get_active_members_queryset(workspace_id=workspace_id) if active_only else cls.get_scoped_queryset(workspace_id=workspace_id)

        return {str(member.id): member for member in queryset.filter(id__in=member_ids).select_related("user")}

    @classmethod
    def get_by_user_and_workspace(cls, *, user: User, workspace: Workspace) -> WorkspaceMember | None:
        return cls.get_scoped_queryset(workspace_id=workspace.id).filter(user_id=user.id).select_related("user", "workspace").first()

    @classmethod
    def get_by_id(cls, *, workspace: Workspace, member_id: UUID, for_update=False) -> WorkspaceMember | None:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id).filter(id=member_id).select_related("user", "workspace")

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_workspace_members(cls, *, workspace: Workspace, role=None, search=None, active_only=False) -> QuerySet[WorkspaceMember]:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id).select_related("user", "workspace")

        if role is not None:
            queryset = queryset.filter(role=role)

        if search:
            queryset = queryset.filter(user__email__icontains=search)

        if active_only:
            queryset = queryset.filter(user__is_active=True)

        return queryset.order_by("user__email", "id")

    @staticmethod
    def get_user_workspaces(*, user: User) -> QuerySet[Workspace]:
        return Workspace.objects.filter(members__user_id=user.id).order_by("name", "id")

    @classmethod
    def count_admins(cls, *, workspace: Workspace) -> int:
        return cls.get_scoped_queryset(workspace_id=workspace.id).filter(role=WorkspaceMember.Role.ADMIN).count()

    @classmethod
    def has_other_admin(cls, *, workspace: Workspace, member_id: UUID) -> bool:
        return cls.get_scoped_queryset(workspace_id=workspace.id).filter(role=WorkspaceMember.Role.ADMIN, user__is_active=True).exclude(id=member_id).exists()

    @staticmethod
    def get_member_data(member: WorkspaceMember) -> dict:
        return {
            "id": str(member.id),
            "workspace_id": str(member.workspace_id),
            "user_id": str(member.user_id),
            "role": member.role,
            "created_at": member.created_at,
        }


@define
class WorkspaceResult:
    id: UUID
    name: str
    timezone: str
    working_days: list[int]
    working_hours_per_day: int
    role: str

    def serialize(self):
        return asdict(self)


class WorkspaceSelector:
    @staticmethod
    def get_user_workspaces(*, user: User) -> QuerySet[WorkspaceMember]:
        return WorkspaceMember.objects.filter(user_id=user.id, user__is_active=True).select_related("workspace").order_by("workspace__name", "workspace_id")

    @staticmethod
    def get_membership(*, workspace_id: UUID, user: User) -> WorkspaceMember | None:
        if user is None or not user.is_authenticated or not user.is_active:
            return None

        return WorkspaceMember.objects.filter(workspace_id=workspace_id, user_id=user.id, user__is_active=True).select_related("workspace", "user").first()

    @staticmethod
    def get_workspace_for_user(*, workspace_id: UUID, user: User) -> Workspace | None:
        if user is None or not user.is_authenticated or not user.is_active:
            return None

        return Workspace.objects.filter(id=workspace_id, members__user_id=user.id, members__user__is_active=True).first()

    @staticmethod
    def get_for_update(*, workspace_id: UUID) -> Workspace | None:
        return Workspace.objects.select_for_update(of=("self",)).filter(id=workspace_id).first()

    @staticmethod
    def serialize_workspace(*, workspace: Workspace, role: str) -> WorkspaceResult:
        return WorkspaceResult(
            id=workspace.id,
            name=workspace.name,
            timezone=workspace.timezone,
            working_days=list(workspace.working_days),
            working_hours_per_day=workspace.working_hours_per_day,
            role=role,
        )


@define
class WorkspaceInvitationResult:
    id: UUID
    workspace_id: UUID
    email: str
    role: str
    status: str
    expires_at: datetime
    created_at: datetime

    def serialize(self):
        return asdict(self)


class WorkspaceInvitationSelector:
    DEFAULT_ORDERING = ("-created_at", "-id")

    @staticmethod
    def get_scoped_queryset(*, workspace_id: UUID) -> QuerySet[WorkspaceInvitation]:
        return WorkspaceInvitation.objects.filter(workspace_id=workspace_id)

    @classmethod
    def get_workspace_invitations(cls, *, workspace: Workspace, status=None, email=None) -> QuerySet[WorkspaceInvitation]:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if email:
            queryset = queryset.filter(email__iexact=email)

        return queryset.select_related("invited_by").order_by(*cls.DEFAULT_ORDERING)

    @staticmethod
    def get_by_token(*, token: str, for_update=False) -> WorkspaceInvitation | None:
        if not isinstance(token, str) or not token or len(token) > 256:
            return None

        token_hash = WorkspaceInvitation.hash_token(token)
        queryset = WorkspaceInvitation.objects.filter(token_hash=token_hash).select_related("workspace")

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_by_id(cls, *, workspace: Workspace, invitation_id: UUID, for_update=False) -> WorkspaceInvitation | None:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id).filter(id=invitation_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_pending_invitations(cls, *, workspace: Workspace, email: str, for_update=False) -> QuerySet[WorkspaceInvitation]:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id).filter(email__iexact=email, status=WorkspaceInvitation.Status.PENDING).order_by("id")

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset

    @staticmethod
    def get_expired_pending_invitations(*, reference_time: datetime) -> QuerySet[WorkspaceInvitation]:
        return WorkspaceInvitation.objects.filter(status=WorkspaceInvitation.Status.PENDING, expires_at__lte=reference_time).order_by("expires_at", "id")

    @staticmethod
    def serialize_invitation(*, invitation: WorkspaceInvitation) -> WorkspaceInvitationResult:
        return WorkspaceInvitationResult(
            id=invitation.id,
            workspace_id=invitation.workspace_id,
            email=invitation.email,
            role=invitation.role,
            status=invitation.status,
            expires_at=invitation.expires_at,
            created_at=invitation.created_at,
        )


class SkillSelector:
    @staticmethod
    def get_by_id(*, skill_id: UUID) -> Skill | None:
        return Skill.objects.filter(id=skill_id).first()

    @staticmethod
    def get_by_code(*, code: str) -> Skill | None:
        return Skill.objects.filter(code=code).first()

    @staticmethod
    def get_skills_by_ids(*, skill_ids) -> dict[str, Skill]:
        skill_ids = set(skill_ids)

        if not skill_ids:
            return {}

        return {str(skill.id): skill for skill in Skill.objects.filter(id__in=skill_ids).order_by()}

    @staticmethod
    def get_skill_data(skill: Skill) -> dict:
        return {"id": str(skill.id), "code": skill.code, "name": skill.name}

    @staticmethod
    def get_all_skills(*, search=None) -> QuerySet[Skill]:
        queryset = Skill.objects.all()

        if search:
            queryset = queryset.filter(name__icontains=search)

        return queryset.order_by("name", "id")

    @staticmethod
    def get_member_skills(*, workspace_member: WorkspaceMember) -> QuerySet[WorkspaceMemberSkill]:
        return WorkspaceMemberSkill.objects.filter(workspace_member_id=workspace_member.id).select_related("skill").order_by("skill__name", "skill_id")

    @staticmethod
    def get_member_skill_ids(*, workspace_member: WorkspaceMember) -> set[UUID]:
        return set(WorkspaceMemberSkill.objects.filter(workspace_member_id=workspace_member.id).order_by().values_list("skill_id", flat=True))

    @staticmethod
    def has_member_skill(*, workspace_member: WorkspaceMember, skill_id: UUID) -> bool:
        return WorkspaceMemberSkill.objects.filter(workspace_member_id=workspace_member.id, skill_id=skill_id).exists()

    @staticmethod
    def get_members_by_skill(*, workspace: Workspace, skill: Skill) -> QuerySet[WorkspaceMember]:
        return WorkspaceMemberSelector.get_scoped_queryset(workspace_id=workspace.id).filter(member_skills__skill_id=skill.id).select_related("user").order_by("user__email", "id")

    @staticmethod
    def get_members_by_skill_code(*, workspace: Workspace, skill_code: str) -> QuerySet[WorkspaceMember]:
        return WorkspaceMemberSelector.get_scoped_queryset(workspace_id=workspace.id).filter(member_skills__skill__code=skill_code).select_related("user").order_by("user__email", "id")

    @staticmethod
    def get_member_skill_data(member_skill: WorkspaceMemberSkill) -> dict:
        return {
            "id": str(member_skill.id),
            "workspace_member_id": str(member_skill.workspace_member_id),
            "skill_id": str(member_skill.skill_id),
            "skill_code": member_skill.skill.code,
            "skill_name": member_skill.skill.name,
            "created_at": member_skill.created_at,
        }


class WorkspaceMemberAvailabilitySelector:
    @staticmethod
    def get_by_member(*, workspace_member: WorkspaceMember, for_update=False) -> WorkspaceMemberAvailability | None:
        queryset = WorkspaceMemberAvailability.objects.filter(workspace_member_id=workspace_member.id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @staticmethod
    def get_cached_availability(*, workspace_member: WorkspaceMember) -> WorkspaceMemberAvailability | None:
        try:
            return workspace_member.availability
        except WorkspaceMemberAvailability.DoesNotExist:
            return None

    @classmethod
    def get_effective_availability(cls, *, workspace_member: WorkspaceMember) -> dict:
        availability = cls.get_cached_availability(workspace_member=workspace_member)
        workspace = workspace_member.workspace

        custom_days = availability.working_days if availability else None
        custom_hours = availability.working_hours_per_day if availability else None

        working_days = custom_days if custom_days is not None else workspace.working_days
        working_hours = custom_hours if custom_hours is not None else workspace.working_hours_per_day

        return {
            "workspace_member_id": workspace_member.id,
            "working_days": list(working_days),
            "working_hours_per_day": working_hours,
            "custom_working_days": list(custom_days) if custom_days is not None else None,
            "custom_working_hours_per_day": custom_hours,
        }


class WorkspaceMemberTimeOffSelector:
    DEFAULT_ORDERING = ("start_date", "end_date", "id")

    @staticmethod
    def get_scoped_queryset(*, workspace_member: WorkspaceMember) -> QuerySet[WorkspaceMemberTimeOff]:
        return WorkspaceMemberTimeOff.objects.filter(workspace_member_id=workspace_member.id)

    @staticmethod
    def get_period_queryset(*, start_date, end_date) -> QuerySet[WorkspaceMemberTimeOff]:
        return WorkspaceMemberTimeOff.objects.filter(start_date__lte=end_date, end_date__gte=start_date)

    @classmethod
    def get_member_time_off(cls, *, workspace_member: WorkspaceMember) -> QuerySet[WorkspaceMemberTimeOff]:
        return cls.get_scoped_queryset(workspace_member=workspace_member).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_member: WorkspaceMember, time_off_id: UUID, for_update=False) -> WorkspaceMemberTimeOff | None:
        queryset = cls.get_scoped_queryset(workspace_member=workspace_member).filter(id=time_off_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def has_overlapping_period(cls, *, workspace_member: WorkspaceMember, start_date, end_date, exclude_id=None) -> bool:
        queryset = cls.get_scoped_queryset(workspace_member=workspace_member).filter(start_date__lte=end_date, end_date__gte=start_date)

        if exclude_id is not None:
            queryset = queryset.exclude(id=exclude_id)

        return queryset.exists()

    @staticmethod
    def get_time_off_data(time_off: WorkspaceMemberTimeOff) -> dict:
        return {
            "id": time_off.id,
            "workspace_member_id": time_off.workspace_member_id,
            "start_date": time_off.start_date,
            "end_date": time_off.end_date,
            "reason": time_off.reason,
            "created_at": time_off.created_at,
        }

    @classmethod
    def get_member_time_off_for_period(cls, *, workspace_member: WorkspaceMember, start_date, end_date) -> QuerySet[WorkspaceMemberTimeOff]:
        return cls.get_scoped_queryset(workspace_member=workspace_member).filter(start_date__lte=end_date, end_date__gte=start_date).order_by(*cls.DEFAULT_ORDERING)


class WorkspaceCapacitySelector:
    RELATED_FIELDS = ("user", "workspace", "availability")
    DEFAULT_ORDERING = ("user__email", "id")

    @classmethod
    def get_workspace_members(cls, *, workspace: Workspace, start_date, end_date, member_ids=None) -> QuerySet[WorkspaceMember]:
        time_off_queryset = WorkspaceMemberTimeOffSelector.get_period_queryset(start_date=start_date, end_date=end_date).order_by("start_date", "end_date", "id")

        queryset = WorkspaceMemberSelector.get_scoped_queryset(workspace_id=workspace.id)

        if member_ids is not None:
            queryset = queryset.filter(id__in=member_ids)

        return queryset.select_related(*cls.RELATED_FIELDS).prefetch_related(
            Prefetch("time_off_periods", queryset=time_off_queryset, to_attr="capacity_time_off"),
        ).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_member(cls, *, workspace: Workspace, member_id: UUID, start_date, end_date) -> WorkspaceMember | None:
        return cls.get_workspace_members(workspace=workspace, start_date=start_date, end_date=end_date, member_ids=[member_id]).first()

    @classmethod
    def get_workload_members(cls, *, workspace: Workspace, start_date, end_date, member_ids=None) -> QuerySet[WorkspaceMember]:
        member_skills_queryset = WorkspaceMemberSkill.objects.select_related("skill").order_by("skill__name", "skill_id")

        return cls.get_workspace_members(workspace=workspace, start_date=start_date, end_date=end_date, member_ids=member_ids).filter(user__is_active=True).exclude(role=WorkspaceMember.Role.GUEST).prefetch_related(
            Prefetch("member_skills", queryset=member_skills_queryset),
        )

    @staticmethod
    def get_member_time_off(*, workspace_member: WorkspaceMember, start_date, end_date):
        if hasattr(workspace_member, "capacity_time_off"):
            return workspace_member.capacity_time_off

        return WorkspaceMemberTimeOffSelector.get_member_time_off_for_period(workspace_member=workspace_member, start_date=start_date, end_date=end_date)

    @staticmethod
    def get_member_skills(*, workspace_member: WorkspaceMember):
        return workspace_member.member_skills.all()