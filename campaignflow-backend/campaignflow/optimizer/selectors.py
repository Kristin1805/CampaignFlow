from django.db.models import Prefetch
from campaignflow.campaigns.models import Campaign
from campaignflow.optimizer.models import OptimizationRun
from campaignflow.organization.models import (
    WorkspaceMember, WorkspaceMemberSkill, WorkspaceMemberTimeOff,
)
from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import Task, TaskDependency

class OptimizerSelector:
    EXCLUDED_STATUSES = frozenset({
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    })

    HISTORY_DEFERRED_FIELDS = (
        "input_json", "output_json",
    )

    @staticmethod
    def get_campaign(*, workspace, campaign_id, lock=False):
        queryset = Campaign.objects.filter(
            id=campaign_id, workspace=workspace, is_archived=False,
        ).select_related("workspace")

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_task_queryset(cls, *, campaign):
        return Task.objects.filter(
            campaign=campaign,
        ).exclude(status__in=cls.EXCLUDED_STATUSES)

    @classmethod
    def get_tasks(cls, *, campaign):
        return list(
            cls.get_task_queryset(campaign=campaign)
            .select_related("required_skill", "assignee")
            .order_by("id")
        )

    @staticmethod
    def get_dependencies(*, campaign, task_ids):
        if not task_ids:
            return []

        return list(
            TaskDependency.objects.filter(
                task__campaign=campaign,
                depends_on_task__campaign=campaign,
                task_id__in=task_ids,
                depends_on_task_id__in=task_ids,
            ).order_by("id")
        )

    @staticmethod
    def get_member_queryset(*, workspace):
        return WorkspaceMember.objects.filter(
            workspace=workspace, user__is_active=True,
        ).exclude(role=WorkspaceMember.Role.GUEST)

    @classmethod
    def get_members(cls, *, workspace, start_date=None, end_date=None):
        skills = WorkspaceMemberSkill.objects.select_related(
            "skill",
        ).order_by("skill__code")

        absences = WorkspaceMemberTimeOff.objects.order_by(
            "start_date", "end_date",
        )

        if start_date is not None:
            absences = absences.filter(end_date__gte=start_date)

        if end_date is not None:
            absences = absences.filter(start_date__lte=end_date)

        return list(
            cls.get_member_queryset(workspace=workspace)
            .select_related("user", "workspace", "availability")
            .prefetch_related(
                Prefetch(
                    "member_skills",
                    queryset=skills,
                    to_attr="optimizer_skills",
                ),
                Prefetch(
                    "time_off_periods",
                    queryset=absences,
                    to_attr="optimizer_absences",
                ),
            )
            .order_by("id")
        )

    @staticmethod
    def get_member_skills(*, member):
        skills = getattr(member, "optimizer_skills", None)

        if skills is None:
            skills = member.member_skills.select_related("skill").order_by("skill__code")

        return [item.skill.code for item in skills]

    @staticmethod
    def get_member_capacity(*, member):
        availability = getattr(member, "availability", None)

        hours = (
            availability.working_hours_per_day
            if availability is not None and availability.working_hours_per_day is not None
            else member.workspace.working_hours_per_day
        )

        return {"capacity_h_per_day": hours}

    @staticmethod
    def get_member_absences(*, member):
        absences = getattr(member, "optimizer_absences", None)

        if absences is None:
            absences = member.time_off_periods.all()

        return [
            {
                "start_date": period.start_date.isoformat(),
                "end_date": period.end_date.isoformat(),
            }
            for period in absences
        ]

    @classmethod
    def get_members_by_ids(cls, *, workspace, member_ids):
        if not member_ids:
            return {}

        return {
            str(member.id): member
            for member in cls.get_member_queryset(workspace=workspace)
            .filter(id__in=member_ids)
        }

    @staticmethod
    def get_base_queryset(*, workspace=None):
        queryset = OptimizationRun.objects.filter(
            campaign__is_archived=False,
        )

        if workspace is not None:
            queryset = queryset.filter(campaign__workspace=workspace)

        return queryset

    @classmethod
    def get_optimization_runs(cls, *, workspace, campaign_id, risk=None, feasible=None, applied=None):
        queryset = cls.get_base_queryset(workspace=workspace).filter(
            campaign_id=campaign_id,
        ).select_related(
            "campaign", "requested_by",
        ).defer(*cls.HISTORY_DEFERRED_FIELDS)

        if risk is not None:
            queryset = queryset.filter(risk=risk)

        if feasible is not None:
            queryset = queryset.filter(feasible=feasible)

        if applied is not None:
            queryset = queryset.filter(applied_at__isnull=not applied)

        return queryset.order_by("-created_at", "-id")

    @classmethod
    def get_optimization_run(cls, *, workspace, run_id, lock=False):
        queryset = cls.get_base_queryset(workspace=workspace).filter(
            id=run_id,
        ).select_related("campaign__workspace", "requested_by")

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_run_campaign_id(cls, *, run_id, workspace=None):
        return cls.get_base_queryset(
            workspace=workspace,
        ).filter(id=run_id).values("campaign_id").first()

    @classmethod
    def get_latest_applied_run(cls, *, campaign, include_payload=True):
        queryset = cls.get_base_queryset().filter(
            campaign=campaign,
            feasible=True,
            applied_at__isnull=False,
        ).select_related("campaign", "requested_by")

        if not include_payload:
            queryset = queryset.defer(*cls.HISTORY_DEFERRED_FIELDS)

        return queryset.order_by(
            "-applied_at", "-created_at", "-id",
        ).first()

    @classmethod
    def get_active_task_ids(cls, *, campaign):
        return {
            str(task_id)
            for task_id in cls.get_task_queryset(campaign=campaign)
            .values_list("id", flat=True)
        }

    @staticmethod
    def get_locked_tasks(*, campaign, task_ids):
        if not task_ids:
            return {}

        return {
            str(task.id): task
            for task in Task.objects.select_for_update(of=("self",))
            .filter(campaign=campaign, id__in=task_ids)
            .order_by("id")
        }
