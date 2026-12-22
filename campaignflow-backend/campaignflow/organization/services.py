from collections import defaultdict
from datetime import timedelta, time, date
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError as DjangoValidationError, ObjectDoesNotExist
from django.db import transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from rest_framework.exceptions import (PermissionDenied, ValidationError as DRFValidationError, NotFound, )

from .enums import WorkloadStatus
from .models import Workspace, WorkspaceMember, Skill, WorkspaceMemberSkill, WorkspaceInvitation, \
    WorkspaceMemberTimeOff, WorkspaceMemberAvailability
from .permissions import WorkspacePermission, WorkspaceAvailabilityPermission
from .selectors import WorkspaceCapacitySelector, WorkspaceSelector, WorkspaceMemberSelector, WorkspaceInvitationSelector, WorkspaceMemberTimeOffSelector, WorkspaceMemberAvailabilitySelector, SkillSelector
from .tasks import send_workspace_invitation_email
from .validators import validate_time_off_dates
from .workload import WorkloadCalculator
from ..campaigns.models import Campaign
from ..tasks.selectors import TaskWorkloadSelector


def validate_workspace_model(workspace) -> None:
    try:
        workspace.full_clean()
    except DjangoValidationError as exc:
        if hasattr(exc, "message_dict"):
            raise DRFValidationError(exc.message_dict) from exc

        raise DRFValidationError(exc.messages) from exc


def lock_workspace(workspace):
    locked = WorkspaceSelector.get_for_update(workspace_id=workspace.id)
    if locked is None:
        raise NotFound("Workspace not found.")
    return locked


def lock_member(*, workspace, member_id):
    member = WorkspaceMemberSelector.get_by_id(workspace=workspace, member_id=member_id, for_update=True)
    if member is None:
        raise NotFound("Workspace member not found.")
    return member


def require_active_user(user):
    if not user or not user.is_authenticated or not user.is_active:
        raise PermissionDenied("Authentication required.")


def validate_capacity_period(start_date, end_date):
    try:
        validate_time_off_dates(start_date=start_date, end_date=end_date)
    except DjangoValidationError as exc:
        raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
    if (end_date - start_date).days + 1 > 90:
        raise DRFValidationError({"end_date": "The selected period cannot exceed 90 days."})


class WorkspaceMemberService:

    def __init__(self, *, workspace: Workspace, acting_user):
        self.workspace = workspace
        self.acting_user = acting_user

    def authorize_admin(self) -> WorkspaceMember:
        return WorkspacePermission.require_admin(user=self.acting_user, workspace=self.workspace)

    @staticmethod
    def validate_role(role: str) -> None:
        if role not in WorkspaceMember.Role.values:
            raise DRFValidationError({"role": "Invalid workspace role."})

    @transaction.atomic
    def create_member(self, *, user, role: str) -> WorkspaceMember:
        self.workspace = lock_workspace(self.workspace)
        self.authorize_admin()
        self.validate_role(role)
        require_active_user(user)

        member = WorkspaceMember(workspace=self.workspace, user=user, role=role)
        validate_workspace_model(member)
        member.save()

        return member

    @transaction.atomic
    def update_role(self, *, member: WorkspaceMember, role: str) -> WorkspaceMember:
        self.workspace = lock_workspace(self.workspace)

        self.authorize_admin()
        self.validate_role(role)

        member = lock_member(workspace=self.workspace, member_id=member.pk)

        if member.role == WorkspaceMember.Role.ADMIN and role != WorkspaceMember.Role.ADMIN:
            self._ensure_another_admin(member=member)

        if member.role == role:
            return member

        self.validate_approval_role_change(member=member, role=role)

        member.role = role
        validate_workspace_model(member)
        member.save(update_fields=["role"])

        return member

    @transaction.atomic
    def delete_member(self, *, member: WorkspaceMember) -> None:
        self.workspace = lock_workspace(self.workspace)

        self.authorize_admin()

        member = lock_member(workspace=self.workspace, member_id=member.pk)

        if member.role == WorkspaceMember.Role.ADMIN:
            self._ensure_another_admin(member=member)

        try:
            with transaction.atomic():
                member.delete()
        except ProtectedError as exc:
            raise DRFValidationError({
                "member": "This member cannot be removed because protected records reference them."
            }) from exc

    def validate_approval_role_change(self, *, member, role):
        from campaignflow.approvals.models import (
            ApprovalRequestReviewer, ApprovalWorkflowStageReviewer,
            ClientReviewerAccess, TaskApproval,
        )
        from campaignflow.approvals.constants import (
            APPROVAL_REQUEST_ACTIVE_STATUSES, APPROVAL_REVIEWER_ACTIVE_STATUSES,
        )
        from campaignflow.approvals.models import ApprovalStatus

        was_guest = member.role == WorkspaceMember.Role.GUEST
        will_be_guest = role == WorkspaceMember.Role.GUEST
        if was_guest == will_be_guest:
            return

        workspace_id = self.workspace.id
        has_runtime_assignments = ApprovalRequestReviewer.objects.filter(
            member=member, stage__request__workspace_id=workspace_id,
            stage__request__status__in=APPROVAL_REQUEST_ACTIVE_STATUSES,
            status__in=APPROVAL_REVIEWER_ACTIVE_STATUSES,
        ).exists()
        has_workflow_assignments = ApprovalWorkflowStageReviewer.objects.filter(
            member=member, stage__workflow__workspace_id=workspace_id,
        ).exists()
        has_client_access = ClientReviewerAccess.objects.filter(
            member=member, client__workspace_id=workspace_id, is_active=True,
        ).exists()
        has_task_assignments = TaskApproval.objects.filter(
            reviewer=member, task__campaign__workspace_id=workspace_id,
            status=ApprovalStatus.PENDING,
        ).exists()
        if any((has_runtime_assignments, has_workflow_assignments,
                has_client_access, has_task_assignments)):
            raise DRFValidationError({
                "role": "Resolve approval assignments and revoke active client access before changing reviewer type."
            })

    def _ensure_another_admin(self, *, member: WorkspaceMember) -> None:
        has_another_admin = WorkspaceMemberSelector.has_other_admin(workspace=self.workspace, member_id=member.id)

        if not has_another_admin:
            raise PermissionDenied("The last workspace admin cannot be removed.")


@transaction.atomic
def workspace_create(*, created_by, name: str, **extra_fields) -> Workspace:
    require_active_user(created_by)
    workspace = Workspace(name=name, created_by=created_by, **extra_fields)
    validate_workspace_model(workspace)
    workspace.save()

    member = WorkspaceMember(workspace=workspace, user=created_by, role=WorkspaceMember.Role.ADMIN)
    member.full_clean()
    member.save()
    from ..documents.services import DocumentTemplateDefaultsService

    DocumentTemplateDefaultsService.initialize_workspace(workspace=workspace)
    return workspace


class WorkspaceMemberSkillService:
    def __init__(self, *, workspace: Workspace, acting_user):
        self.workspace = workspace
        self.acting_user = acting_user

    @transaction.atomic
    def assign_skill(self, *, workspace_member: WorkspaceMember, skill: Skill) -> WorkspaceMemberSkill:
        self.workspace = lock_workspace(self.workspace)
        WorkspacePermission.require_admin(user=self.acting_user, workspace=self.workspace)

        if workspace_member.workspace_id != self.workspace.id:
            raise DRFValidationError({"workspace_member": "Member does not belong to this workspace."})

        workspace_member = lock_member(workspace=self.workspace, member_id=workspace_member.id)
        member_skill = WorkspaceMemberSkill(workspace_member=workspace_member, skill=skill)

        try:
            with transaction.atomic():
                member_skill.full_clean()
                member_skill.save()
        except (DjangoValidationError, IntegrityError) as exc:
            raise DRFValidationError({"skill": "This skill is already assigned to the workspace member."}) from exc

        return member_skill

    @transaction.atomic
    def remove_skill(self, *, workspace_member: WorkspaceMember, skill: Skill) -> None:
        self.workspace = lock_workspace(self.workspace)
        WorkspacePermission.require_admin(user=self.acting_user, workspace=self.workspace)

        if workspace_member.workspace_id != self.workspace.id:
            raise DRFValidationError({"workspace_member": "Member does not belong to this workspace."})

        workspace_member = lock_member(workspace=self.workspace, member_id=workspace_member.id)
        deleted_count, _ = WorkspaceMemberSkill.objects.filter(workspace_member=workspace_member, skill=skill).delete()

        if deleted_count == 0:
            raise NotFound("Skill assignment not found.")


class WorkspaceService:

    @staticmethod
    def create(
        *,
        user,
        name: str,
        timezone: str = "Europe/Sofia",
        working_days: list[int] | None = None,
        working_hours_per_day: int = 8,
    ) -> Workspace:
        return workspace_create(
            created_by=user,
            name=name,
            timezone=timezone,
            working_days=working_days if working_days is not None else [0, 1, 2, 3, 4],
            working_hours_per_day=working_hours_per_day,
        )

    @staticmethod
    @transaction.atomic
    def update(*, workspace: Workspace, acting_member: WorkspaceMember, data: dict) -> Workspace:
        if acting_member.workspace_id != workspace.id:
            raise PermissionDenied("Workspace access denied.")

        workspace = lock_workspace(workspace)
        WorkspacePermission.require_admin(user=acting_member.user, workspace=workspace)

        allowed_fields = {"name", "timezone", "working_days", "working_hours_per_day"}
        update_fields = []

        for field, value in data.items():
            if field not in allowed_fields:
                continue

            if getattr(workspace, field) != value:
                setattr(workspace, field, value)
                update_fields.append(field)

        if update_fields:
            validate_workspace_model(workspace)
            workspace.save(update_fields=[*update_fields, "updated_at"])

        return workspace


class WorkspaceInvitationService:
    def __init__(self, *, workspace: Workspace, acting_user):
        self.workspace = workspace
        self.acting_user = acting_user

    @transaction.atomic
    def create_invitation(self, *, email: str, role: str = WorkspaceMember.Role.MEMBER) -> tuple[WorkspaceInvitation, str]:
        self.workspace = lock_workspace(self.workspace)
        WorkspacePermission.require_admin(user=self.acting_user, workspace=self.workspace)

        if not isinstance(email, str):
            raise DRFValidationError({"email": "Invalid email address."})
        email = email.strip().lower()

        if role not in WorkspaceMember.Role.values:
            raise DRFValidationError({"role": "Invalid workspace role."})

        if WorkspaceMember.objects.filter(workspace=self.workspace, user__email__iexact=email).exists():
            raise DRFValidationError({"email": "User is already a workspace member."})

        now = timezone.now()

        WorkspaceInvitation.objects.filter(
            workspace=self.workspace, email__iexact=email, status=WorkspaceInvitation.Status.PENDING, expires_at__lte=now,
        ).update(status=WorkspaceInvitation.Status.REVOKED, revoked_at=now)

        if WorkspaceInvitation.objects.filter(workspace=self.workspace, email__iexact=email, status=WorkspaceInvitation.Status.PENDING).exists():
            raise DRFValidationError({"email": "An active invitation already exists."})

        token, token_hash = WorkspaceInvitation.generate_token()

        invitation = WorkspaceInvitation(
            workspace=self.workspace, email=email, role=role, token_hash=token_hash,
            invited_by=self.acting_user, expires_at=now + timedelta(days=7),
        )

        try:
            with transaction.atomic():
                invitation.full_clean()
                invitation.save()
        except (DjangoValidationError, IntegrityError) as exc:
            raise DRFValidationError({"email": "Unable to create invitation. Check for an existing pending invitation."}) from exc

        transaction.on_commit(
            lambda: send_workspace_invitation_email.delay(
                email=invitation.email, workspace_name=self.workspace.name, token=token,
            )
        )

        return invitation, token

    @staticmethod
    @transaction.atomic
    def accept_invitation(*, token: str, user) -> WorkspaceMember:
        require_active_user(user)
        invitation = WorkspaceInvitationSelector.get_by_token(token=token)
        if invitation is None:
            raise NotFound("Invitation not found.")
        workspace = lock_workspace(invitation.workspace)
        invitation = WorkspaceInvitationSelector.get_by_id(workspace=workspace, invitation_id=invitation.id, for_update=True)

        if invitation is None:
            raise NotFound("Invitation not found.")

        if invitation.status != WorkspaceInvitation.Status.PENDING:
            raise DRFValidationError({"invitation": "Invitation is no longer active."})

        if invitation.expires_at <= timezone.now():
            raise DRFValidationError({"invitation": "Invitation has expired."})

        if user.email.strip().lower() != invitation.email.strip().lower():
            raise PermissionDenied("This invitation belongs to another email address.")

        if WorkspaceMember.objects.filter(workspace=invitation.workspace, user=user).exists():
            raise DRFValidationError({"invitation": "You are already a workspace member."})

        member = WorkspaceMember(workspace=invitation.workspace, user=user, role=invitation.role)

        try:
            with transaction.atomic():
                member.full_clean()
                member.save()
        except (DjangoValidationError, IntegrityError) as exc:
            raise DRFValidationError({"invitation": "Unable to accept invitation or membership already exists."}) from exc

        invitation.status = WorkspaceInvitation.Status.ACCEPTED
        invitation.accepted_by = user
        invitation.accepted_at = timezone.now()
        invitation.save(update_fields=["status", "accepted_by", "accepted_at"])

        return member

    @transaction.atomic
    def revoke_invitation(self, *, invitation_id: UUID) -> None:
        self.workspace = lock_workspace(self.workspace)
        WorkspacePermission.require_admin(user=self.acting_user, workspace=self.workspace)

        invitation = WorkspaceInvitationSelector.get_by_id(workspace=self.workspace, invitation_id=invitation_id, for_update=True)

        if invitation is None:
            raise NotFound("Invitation not found.")

        if invitation.status != WorkspaceInvitation.Status.PENDING:
            raise DRFValidationError({"invitation": "Only pending invitations can be revoked."})

        invitation.status = WorkspaceInvitation.Status.REVOKED
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["status", "revoked_at"])


class WorkspaceMemberAvailabilityService:
    def __init__(self, *, workspace: Workspace, acting_user):
        self.workspace = workspace
        self.acting_user = acting_user

    @transaction.atomic
    def update(self, *, workspace_member: WorkspaceMember, data: dict) -> WorkspaceMemberAvailability:
        self.workspace = lock_workspace(self.workspace)
        workspace_member = lock_member(workspace=self.workspace, member_id=workspace_member.pk)
        WorkspaceAvailabilityPermission.require_manage(user=self.acting_user, workspace=self.workspace, target_member=workspace_member)

        availability, _ = WorkspaceMemberAvailability.objects.get_or_create(workspace_member=workspace_member)
        changed_fields = []

        allowed_fields = {"working_days", "working_hours_per_day"}

        for field, value in data.items():
            if field in allowed_fields and getattr(availability, field) != value:
                setattr(availability, field, value)
                changed_fields.append(field)

        try:
            availability.full_clean()
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc

        if changed_fields:
            availability.save(update_fields=[*changed_fields, "updated_at"])

        return availability


class WorkspaceMemberTimeOffService:
    def __init__(self, *, workspace: Workspace, acting_user):
        self.workspace = workspace
        self.acting_user = acting_user

    @transaction.atomic
    def create(self, *, workspace_member: WorkspaceMember, start_date, end_date, reason: str = "") -> WorkspaceMemberTimeOff:
        self.workspace = lock_workspace(self.workspace)
        workspace_member = lock_member(workspace=self.workspace, member_id=workspace_member.pk)
        WorkspaceAvailabilityPermission.require_manage(user=self.acting_user, workspace=self.workspace, target_member=workspace_member)

        try:
            validate_time_off_dates(start_date=start_date, end_date=end_date)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc

        if WorkspaceMemberTimeOffSelector.has_overlapping_period(workspace_member=workspace_member, start_date=start_date, end_date=end_date):
            raise DRFValidationError({"start_date": "Time-off period overlaps with an existing period."})

        time_off = WorkspaceMemberTimeOff(workspace_member=workspace_member, start_date=start_date, end_date=end_date, reason=reason,)

        try:
            time_off.full_clean()
            time_off.save()
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc

        return time_off

    @transaction.atomic
    def delete(self, *, workspace_member: WorkspaceMember, time_off_id: UUID) -> None:
        self.workspace = lock_workspace(self.workspace)
        workspace_member = lock_member(workspace=self.workspace, member_id=workspace_member.pk)
        WorkspaceAvailabilityPermission.require_manage(user=self.acting_user, workspace=self.workspace, target_member=workspace_member)

        time_off = WorkspaceMemberTimeOffSelector.get_by_id(workspace_member=workspace_member, time_off_id=time_off_id, for_update=True)

        if time_off is None:
            raise NotFound("Time-off period not found.")

        time_off.delete()


class WorkspaceCapacityService:
    @staticmethod
    def calculate_member_capacity(*, member: WorkspaceMember, start_date, end_date) -> dict:
        validate_capacity_period(start_date, end_date)
        try:
            availability = member.availability
        except ObjectDoesNotExist:
            availability = None

        working_days = availability.working_days if availability and availability.working_days is not None else member.workspace.working_days
        working_hours = availability.working_hours_per_day if availability and availability.working_hours_per_day is not None else member.workspace.working_hours_per_day

        time_off_periods = getattr(member, "capacity_time_off", None)

        if time_off_periods is None:
            time_off_periods = member.time_off_periods.filter(
                start_date__lte=end_date, end_date__gte=start_date,
            ).order_by("start_date")

        time_off_dates = set()

        for period in time_off_periods:
            current_date = max(period.start_date, start_date)
            last_date = min(period.end_date, end_date)

            while current_date <= last_date:
                time_off_dates.add(current_date)
                if current_date == last_date:
                    break
                current_date += timedelta(days=1)

        daily_capacity = []
        total_working_days = 0
        unavailable_days = 0
        total_available_hours = 0

        current_date = start_date

        while current_date <= end_date:
            is_working_day = current_date.weekday() in working_days
            is_time_off = current_date in time_off_dates

            available_hours = working_hours if is_working_day and not is_time_off else 0

            if is_working_day:
                total_working_days += 1

            if is_working_day and is_time_off:
                unavailable_days += 1

            total_available_hours += available_hours

            daily_capacity.append({
                "date": current_date,
                "is_working_day": is_working_day,
                "is_time_off": is_time_off,
                "available_hours": available_hours,
            })

            if current_date == end_date:
                break
            current_date += timedelta(days=1)

        return {
            "workspace_member_id": member.id,
            "user_id": member.user_id,
            "start_date": start_date,
            "end_date": end_date,
            "working_days": working_days,
            "working_hours_per_day": working_hours,
            "total_working_days": total_working_days,
            "unavailable_days": unavailable_days,
            "total_available_hours": total_available_hours,
            "daily_capacity": daily_capacity,
        }

    @classmethod
    def calculate_team_capacity(cls, *, workspace: Workspace, start_date, end_date) -> dict:
        validate_capacity_period(start_date, end_date)
        members = WorkspaceCapacitySelector.get_workspace_members(workspace=workspace, start_date=start_date, end_date=end_date,)

        member_capacities = [cls.calculate_member_capacity(member=member, start_date=start_date, end_date=end_date) for member in members]

        return {
            "workspace_id": workspace.id,
            "start_date": start_date,
            "end_date": end_date,
            "total_members": len(member_capacities),
            "total_working_days": sum(member["total_working_days"] for member in member_capacities),
            "total_unavailable_days": sum(member["unavailable_days"] for member in member_capacities),
            "total_available_hours": sum(member["total_available_hours"] for member in member_capacities),
            "members": member_capacities,
        }


class WorkspaceWorkloadService:
    MAX_PERIOD_DAYS = 90
    DEFAULT_PERIOD_DAYS = 7
    DEFAULT_DAY_START = time(9, 0)

    @staticmethod
    def calculate_member_workload(*, capacity, assigned_hours, active_tasks_count):
        available = Decimal(str(capacity["total_available_hours"]))
        assigned = Decimal(str(assigned_hours))
        return {
            "workspace_member_id": capacity["workspace_member_id"], "user_id": capacity["user_id"],
            "start_date": capacity["start_date"], "end_date": capacity["end_date"],
            "available_hours": available, "assigned_hours": assigned,
            "remaining_hours": available - assigned,
            "utilization_percentage": WorkloadCalculator.get_utilization(capacity=available, workload=assigned),
            "is_overloaded": assigned > available, "active_tasks_count": active_tasks_count,
        }

    @classmethod
    def calculate_team_workload(cls, *, workspace_id, member_capacities, task_totals, start_date, end_date):
        members = []
        for capacity in member_capacities:
            totals = task_totals.get(capacity["workspace_member_id"], {})
            members.append(cls.calculate_member_workload(capacity=capacity, assigned_hours=totals.get("assigned_hours", Decimal("0")), active_tasks_count=totals.get("active_tasks_count", 0)))
        available = sum((member["available_hours"] for member in members), Decimal("0"))
        assigned = sum((member["assigned_hours"] for member in members), Decimal("0"))
        overloaded = sum(member["is_overloaded"] for member in members)
        return {
            "workspace_id": workspace_id, "start_date": start_date, "end_date": end_date,
            "total_members": len(members), "available_hours": available, "assigned_hours": assigned,
            "remaining_hours": available - assigned,
            "utilization_percentage": WorkloadCalculator.get_utilization(capacity=available, workload=assigned),
            "is_overloaded": bool(overloaded), "overloaded_members_count": overloaded,
            "active_tasks_count": sum(member["active_tasks_count"] for member in members), "members": members,
        }

    @staticmethod
    def get_workspace(*, workspace_id, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")

        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        if membership.role not in (WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER):
            raise PermissionDenied("You cannot view workspace workload.")

        return membership.workspace

    @classmethod
    def get_period(cls, *, start_date, end_date, tz):
        start_date = start_date or timezone.now().astimezone(tz).date()
        if end_date is None:
            try:
                end_date = start_date + timedelta(days=cls.DEFAULT_PERIOD_DAYS - 1)
            except (OverflowError, TypeError) as exc:
                raise DRFValidationError({"end_date": "Invalid period."}) from exc
        validate_capacity_period(start_date, end_date)
        if end_date == date.max:
            raise DRFValidationError({"end_date": "End date is outside the supported range."})

        if start_date > end_date:
            raise DRFValidationError({"end_date": "End date must not precede start date."})

        if (end_date - start_date).days + 1 > cls.MAX_PERIOD_DAYS:
            raise DRFValidationError({
                "end_date": f"The selected period cannot exceed {cls.MAX_PERIOD_DAYS} days.",
            })

        return start_date, end_date

    @staticmethod
    def get_member_skills(*, member):
        return sorted(member_skill.skill.code for member_skill in member.member_skills.all())

    @classmethod
    def get_member_workload(cls, *, member, tasks, start_date, end_date, tz):
        capacity = WorkspaceCapacityService.calculate_member_capacity(
            member=member, start_date=start_date, end_date=end_date,
        )

        absences = [
            (period.start_date, period.end_date)
            for period in member.capacity_time_off
        ]

        user = member.user
        get_full_name = getattr(user, "get_full_name", None)
        name = (get_full_name() if callable(get_full_name) else "") or user.email

        return WorkloadCalculator.calculate_member(
            member_id=member.id,
            name=name,
            email=user.email,
            skills=cls.get_member_skills(member=member),
            tasks=tasks,
            working_days=capacity["working_days"],
            hours_per_day=capacity["working_hours_per_day"],
            absences=absences,
            start_date=start_date,
            end_date=end_date,
            day_start=cls.DEFAULT_DAY_START,
            tz=tz,
            capacity_data=capacity["daily_capacity"],
        )

    @classmethod
    def build_summary(cls, members):
        zero = WorkloadCalculator.ZERO

        capacity = sum((member["capacity_hours"] for member in members), zero)
        workload = sum((member["workload_hours"] for member in members), zero)
        remaining_capacity = sum((member["remaining_capacity_hours"] for member in members), zero)
        overload = sum((member["overload_hours"] for member in members), zero)

        return {
            "total_members": len(members),
            "capacity_hours": WorkloadCalculator.round_hours(capacity),
            "workload_hours": WorkloadCalculator.round_hours(workload),
            "remaining_capacity_hours": WorkloadCalculator.round_hours(remaining_capacity),
            "overload_hours": WorkloadCalculator.round_hours(overload),
            "utilization_percentage": WorkloadCalculator.get_utilization(capacity=capacity, workload=workload),
            "available_members": sum(member["status"] == WorkloadStatus.AVAILABLE for member in members),
            "balanced_members": sum(member["status"] == WorkloadStatus.BALANCED for member in members),
            "fully_booked_members": sum(member["status"] == WorkloadStatus.FULLY_BOOKED for member in members),
            "overloaded_members": sum(member["status"] == WorkloadStatus.OVERLOADED for member in members),
            "unavailable_members": sum(member["status"] == WorkloadStatus.UNAVAILABLE for member in members),
            "conflicts_count": sum(member["conflicts_count"] for member in members),
            "overloaded_days_count": sum(member["overloaded_days_count"] for member in members),
        }

    @staticmethod
    def validate_campaign(*, workspace, campaign_id):
        if campaign_id is None:
            return

        exists = Campaign.objects.filter(
            id=campaign_id, workspace=workspace, is_archived=False,
        ).exists()

        if not exists:
            raise NotFound("Campaign not found.")

    @classmethod
    def get_workload(cls, *, workspace_id, user, filters=None):
        filters = filters or {}
        workspace = cls.get_workspace(workspace_id=workspace_id, user=user)
        tz = ZoneInfo(workspace.timezone)

        start_date, end_date = cls.get_period(
            start_date=filters.get("start_date"), end_date=filters.get("end_date"), tz=tz,
        )

        member_id = filters.get("member_id")
        campaign_id = filters.get("campaign_id")
        skill = filters.get("skill")
        workload_status = filters.get("status")

        cls.validate_campaign(workspace=workspace, campaign_id=campaign_id)

        members = WorkspaceCapacitySelector.get_workload_members(
            workspace=workspace, start_date=start_date, end_date=end_date,
        )

        if member_id is not None:
            members = members.filter(id=member_id)

        members = list(members)

        if member_id is not None and not members:
            raise NotFound("Workspace member not found.")

        if skill is not None:
            members = [member for member in members if skill in cls.get_member_skills(member=member)]

        tasks = TaskWorkloadSelector.get_workspace_workload_tasks(
            workspace=workspace, start_date=start_date, end_date=end_date,
            tz=tz, campaign_id=campaign_id,
        )

        tasks_by_member = defaultdict(list)
        unassigned_tasks = []
        unscheduled_tasks = []

        selected_member_ids = {member.id for member in members}
        for task in tasks.iterator(chunk_size=1000):
            if task.assignee_id is None:
                unassigned_tasks.append(task.id)
            elif task.assignee_id in selected_member_ids:
                tasks_by_member[task.assignee_id].append(task)

            if not WorkloadCalculator.is_scheduled(task):
                unscheduled_tasks.append(task.id)

        results = []

        for member in members:
            result = cls.get_member_workload(
                member=member,
                tasks=tasks_by_member[member.id],
                start_date=start_date,
                end_date=end_date,
                tz=tz,
            )

            if workload_status is not None and result["status"] != workload_status:
                continue

            results.append(result)

        results.sort(key=lambda item: (
            item["status"] != WorkloadStatus.OVERLOADED,
            -(item["utilization_percentage"] or 0),
            item["name"].lower(),
            str(item["member_id"]),
        ))

        return {
            "workspace_id": workspace.id,
            "start_date": start_date,
            "end_date": end_date,
            "timezone": workspace.timezone,
            "summary": cls.build_summary(results),
            "members": results,
            "workspace_task_summary": {
                "unassigned_tasks_count": len(unassigned_tasks),
                "unscheduled_tasks_count": len(unscheduled_tasks),
                "unassigned_task_ids": sorted(unassigned_tasks, key=str),
                "unscheduled_task_ids": sorted(unscheduled_tasks, key=str),
            },
        }

    @classmethod
    def get_individual_workload(cls, *, workspace_id, member_id, user, filters=None):
        filters = dict(filters or {})
        filters["member_id"] = member_id

        result = cls.get_workload(workspace_id=workspace_id, user=user, filters=filters)

        if not result["members"]:
            raise NotFound("Workspace member does not match the selected filters.")

        return {
            "workspace_id": result["workspace_id"],
            "start_date": result["start_date"],
            "end_date": result["end_date"],
            "timezone": result["timezone"],
            "member": result["members"][0],
        }
