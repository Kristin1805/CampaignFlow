from django.db.models import Prefetch
from campaignflow.campaigns.models import Campaign
from campaignflow.optimizer.models import OptimizationRun
from campaignflow.organization.models import WorkspaceMember, WorkspaceMemberSkill, WorkspaceMemberTimeOff
from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import Task, TaskDependency

class OptimizerSelector:
    EXCLUDED_STATUSES = frozenset({TaskStatus.COMPLETED, TaskStatus.CANCELLED})

    @staticmethod
    def get_campaign(*, workspace, campaign_id, lock=False):
        qs = Campaign.objects.filter(id=campaign_id, workspace=workspace, is_archived=False).select_related('workspace')
        return (qs.select_for_update(of=('self',)) if lock else qs).first()

    @classmethod
    def get_tasks(cls, *, campaign):
        return list(Task.objects.filter(campaign=campaign).exclude(status__in=cls.EXCLUDED_STATUSES).select_related('required_skill', 'assignee').order_by('id'))

    @staticmethod
    def get_dependencies(*, campaign, task_ids):
        return list(TaskDependency.objects.filter(task__campaign=campaign, depends_on_task__campaign=campaign, task_id__in=task_ids, depends_on_task_id__in=task_ids).order_by('id'))

    @staticmethod
    def get_members(*, workspace):
        return list(WorkspaceMember.objects.filter(workspace=workspace, user__is_active=True).exclude(role=WorkspaceMember.Role.GUEST).select_related('user', 'workspace', 'availability').prefetch_related(Prefetch('member_skills', queryset=WorkspaceMemberSkill.objects.select_related('skill').order_by('skill__code')), Prefetch('time_off_periods', queryset=WorkspaceMemberTimeOff.objects.order_by('start_date', 'end_date'))).order_by('id'))

    @staticmethod
    def get_member_skills(*, member):
        return [item.skill.code for item in member.member_skills.all()]

    @staticmethod
    def get_member_capacity(*, member):
        availability = getattr(member, 'availability', None)
        hours = availability.working_hours_per_day if availability is not None and availability.working_hours_per_day is not None else member.workspace.working_hours_per_day
        return {'capacity_h_per_day': hours}

    @staticmethod
    def get_member_absences(*, member):
        return [{'start_date': p.start_date.isoformat(), 'end_date': p.end_date.isoformat()} for p in member.time_off_periods.all()]

    @staticmethod
    def get_base_queryset(*, workspace=None):
        qs = OptimizationRun.objects.filter(campaign__is_archived=False)
        return qs.filter(campaign__workspace=workspace) if workspace is not None else qs

    @classmethod
    def get_optimization_runs(cls, *, workspace, campaign_id, risk=None, feasible=None, applied=None):
        qs = cls.get_base_queryset(workspace=workspace).filter(campaign_id=campaign_id).select_related('campaign', 'requested_by').defer('input_json', 'output_json')
        if risk is not None: qs = qs.filter(risk=risk)
        if feasible is not None: qs = qs.filter(feasible=feasible)
        if applied is not None: qs = qs.filter(applied_at__isnull=not applied)
        return qs.order_by('-created_at', '-id')

    @classmethod
    def get_optimization_run(cls, *, workspace, run_id, lock=False):
        qs = cls.get_base_queryset(workspace=workspace).filter(id=run_id).select_related('campaign__workspace', 'requested_by')
        return (qs.select_for_update(of=('self',)) if lock else qs).first()

    @classmethod
    def get_run_campaign_id(cls, *, run_id, workspace=None):
        return cls.get_base_queryset(workspace=workspace).filter(id=run_id).values('campaign_id').first()

    @staticmethod
    def get_latest_applied_run(*, campaign):
        return OptimizationRun.objects.filter(campaign=campaign, campaign__is_archived=False, feasible=True, applied_at__isnull=False).select_related('campaign', 'requested_by').order_by('-applied_at', '-created_at', '-id').first()
