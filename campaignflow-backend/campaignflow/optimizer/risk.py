from collections import defaultdict
from campaignflow.optimizer.constants import DEADLINE_THRESHOLD, SLACK_THRESHOLD
from campaignflow.optimizer.models import Risk
from campaignflow.tasks.enums import TaskStatus

class CampaignRiskAnalyzer:
    DEADLINE_THRESHOLD = DEADLINE_THRESHOLD
    SLACK_THRESHOLD = SLACK_THRESHOLD
    EXCLUDED_STATUSES = frozenset({TaskStatus.COMPLETED, TaskStatus.CANCELLED})
    RISK_PRIORITY = {Risk.LOW: 1, Risk.MEDIUM: 2, Risk.HIGH: 3, Risk.CRITICAL: 4}

    @staticmethod
    def is_scheduled(task):
        return task.planned_start is not None and task.planned_end is not None and task.planned_start <= task.planned_end

    @staticmethod
    def create_factor(*, code, risk, message, recommendation, task_ids=None):
        ids = sorted(set(task_ids or []), key=str)
        return {'code': code, 'risk': risk, 'message': message, 'recommendation': recommendation, 'task_ids': ids, 'affected_tasks_count': len(ids)}

    @classmethod
    def get_overall_risk(cls, *, factors):
        return max((f['risk'] for f in factors), key=cls.RISK_PRIORITY.__getitem__, default=Risk.LOW)

    @classmethod
    def analyze(cls, *, campaign, tasks, dependencies, optimization_run, optimization_stale, now):
        tasks = list(tasks)
        active = [t for t in tasks if t.status not in cls.EXCLUDED_STATUSES]
        active_ids = {t.id for t in active}
        task_map = {t.id: t for t in tasks}
        scheduled = [t for t in active if cls.is_scheduled(t)]
        unscheduled = [t.id for t in active if not cls.is_scheduled(t)]
        unassigned = [t.id for t in active if t.assignee_id is None]
        overdue = [t.id for t in active if t.due_at is not None and t.due_at < now]
        approaching = [t.id for t in active if t.due_at is not None and now <= t.due_at <= now + cls.DEADLINE_THRESHOLD]
        critical = [t.id for t in active if t.is_critical]
        critical_overdue = [pk for pk in overdue if task_map[pk].is_critical]
        low_slack = [t.id for t in active if t.is_critical and t.slack_hours is not None and t.slack_hours <= cls.SLACK_THRESHOLD]
        missing_due = [t.id for t in active if t.due_at is None]
        exceeds_due = [t.id for t in scheduled if t.due_at is not None and t.planned_end > t.due_at]
        blockers = defaultdict(set)
        for dep in dependencies:
            predecessor = task_map.get(dep.depends_on_task_id)
            if dep.task_id in active_ids and predecessor is not None and predecessor.status != TaskStatus.COMPLETED:
                blockers[dep.task_id].add(predecessor.id)
        critical_blocked = [pk for pk in blockers if task_map[pk].is_critical]
        schedule_end = max((t.planned_end for t in scheduled), default=None)
        factors = []
        def add(code, risk, message, recommendation, ids=None, *, condition=None):
            if condition if condition is not None else bool(ids):
                factors.append(cls.create_factor(code=code, risk=risk, message=message, recommendation=recommendation, task_ids=ids))
        add('CAMPAIGN_OVERDUE', Risk.CRITICAL, 'The campaign deadline has passed while unfinished tasks remain.', 'Review the campaign deadline and prioritize unfinished tasks.', active_ids, condition=campaign.launch_at is not None and campaign.launch_at < now and bool(active))
        add('SCHEDULE_EXCEEDS_DEADLINE', Risk.CRITICAL, 'The planned completion date exceeds the campaign deadline.', 'Run a new optimization and review task assignments.', [t.id for t in scheduled if campaign.launch_at is not None and t.planned_end > campaign.launch_at])
        add('CRITICAL_TASK_OVERDUE', Risk.CRITICAL, 'Critical tasks are overdue.', 'Prioritize overdue critical tasks.', critical_overdue)
        add('TASK_OVERDUE', Risk.HIGH, 'Unfinished tasks are overdue.', 'Review task deadlines and progress.', [pk for pk in overdue if not task_map[pk].is_critical])
        add('CRITICAL_TASK_BLOCKED', Risk.HIGH, 'Critical tasks have unfinished dependencies.', 'Resolve dependencies blocking critical tasks.', critical_blocked)
        add('CRITICAL_LOW_SLACK', Risk.HIGH, 'Critical tasks have insufficient slack hours.', 'Monitor critical tasks and avoid additional delays.', low_slack)
        add('STALE_OPTIMIZATION', Risk.MEDIUM, 'The latest applied optimization is outdated.', 'Generate a new optimization preview.', condition=optimization_stale)
        add('TASK_BLOCKED', Risk.MEDIUM, 'Tasks have unfinished dependencies.', 'Complete prerequisite tasks first.', [pk for pk in blockers if not task_map[pk].is_critical])
        add('DEADLINE_APPROACHING', Risk.MEDIUM, 'Task deadlines are approaching within 48 hours.', 'Review task progress and remaining work.', approaching)
        add('UNSCHEDULED_TASK', Risk.MEDIUM, 'Unfinished tasks have no valid schedule.', 'Schedule unfinished tasks or run campaign optimization.', unscheduled)
        add('UNASSIGNED_TASK', Risk.MEDIUM, 'Unfinished tasks have no assignee.', 'Assign available team members to unfinished tasks.', unassigned)
        add('NO_CAMPAIGN_DEADLINE', Risk.MEDIUM, 'The campaign has no launch date.', 'Define a campaign deadline.', condition=campaign.launch_at is None)
        add('NO_CAMPAIGN_TASKS', Risk.MEDIUM, 'The campaign has no tasks to analyze.', 'Create campaign tasks before evaluating scheduling risks.', condition=not tasks)
        add('TASK_MISSING_DEADLINE', Risk.MEDIUM, 'Unfinished tasks have no deadline.', 'Define task deadlines.', missing_due)
        add('TASK_SCHEDULE_EXCEEDS_DEADLINE', Risk.HIGH, 'Tasks are scheduled beyond their deadlines.', 'Review task schedules and deadlines.', exceeds_due)
        factors.sort(key=lambda f: (-cls.RISK_PRIORITY[f['risk']], f['code']))
        completed = sum(t.status == TaskStatus.COMPLETED for t in tasks)
        cancelled = sum(t.status == TaskStatus.CANCELLED for t in tasks)
        total = len(tasks) - cancelled
        affected = {pk for f in factors for pk in f['task_ids']}
        return {'campaign_id': campaign.id, 'campaign_revision': campaign.revision, 'analyzed_at': now, 'risk': cls.get_overall_risk(factors=factors), 'data_complete': bool(tasks) and campaign.launch_at is not None and not unscheduled and not missing_due and not unassigned, 'launch_at': campaign.launch_at, 'remaining_hours': round((campaign.launch_at-now).total_seconds()/3600, 2) if campaign.launch_at is not None else None, 'planned_completion_at': schedule_end, 'progress_percentage': round(completed/total*100, 2) if total else None,
                'optimization': {'run_id': optimization_run.id if optimization_run else None, 'risk': optimization_run.risk if optimization_run else None, 'applied_at': optimization_run.applied_at if optimization_run else None, 'available': optimization_run is not None, 'stale': optimization_stale},
                'summary': {'total_tasks': len(tasks), 'active_tasks': len(active), 'completed_tasks': completed, 'cancelled_tasks': cancelled, 'scheduled_tasks': len(scheduled), 'unscheduled_tasks': len(unscheduled), 'unassigned_tasks': len(unassigned), 'overdue_tasks': len(overdue), 'approaching_deadline_tasks': len(approaching), 'blocked_tasks': len(blockers), 'critical_tasks': len(critical), 'critical_overdue_tasks': len(critical_overdue), 'critical_blocked_tasks': len(critical_blocked), 'critical_low_slack_tasks': len(low_slack), 'affected_tasks': len(affected), 'risk_factors': len(factors)}, 'factors': factors, 'blocked_tasks': [{'task_id': pk, 'blocked_by': sorted(ids, key=str), 'is_critical': task_map[pk].is_critical} for pk, ids in sorted(blockers.items(), key=lambda item: str(item[0]))], 'recommendations': list(dict.fromkeys(f['recommendation'] for f in factors))}
