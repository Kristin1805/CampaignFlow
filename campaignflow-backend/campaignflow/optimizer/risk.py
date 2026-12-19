from collections import defaultdict
from campaignflow.optimizer.constants import DEADLINE_THRESHOLD, SLACK_THRESHOLD
from campaignflow.optimizer.models import Risk
from campaignflow.tasks.enums import TaskStatus

class CampaignRiskAnalyzer:
    DEADLINE_THRESHOLD = DEADLINE_THRESHOLD
    SLACK_THRESHOLD = SLACK_THRESHOLD

    EXCLUDED_STATUSES = frozenset({
        TaskStatus.COMPLETED,
        TaskStatus.CANCELLED,
    })

    RISK_PRIORITY = {
        Risk.LOW: 1,
        Risk.MEDIUM: 2,
        Risk.HIGH: 3,
        Risk.CRITICAL: 4,
    }

    @staticmethod
    def is_scheduled(task):
        return (
            task.planned_start is not None
            and task.planned_end is not None
            and task.planned_start <= task.planned_end
        )

    @staticmethod
    def create_factor(*, code, risk, message, recommendation, task_ids=None):
        ids = sorted(set(task_ids or ()), key=str)

        return {
            "code": code,
            "risk": risk,
            "message": message,
            "recommendation": recommendation,
            "task_ids": ids,
            "affected_tasks_count": len(ids),
        }

    @classmethod
    def get_overall_risk(cls, *, factors):
        return max(
            (factor["risk"] for factor in factors),
            key=cls.RISK_PRIORITY.__getitem__,
            default=Risk.LOW,
        )

    @classmethod
    def collect_task_statistics(cls, *, campaign, tasks, now):
        task_map = {}
        active_ids = set()

        completed = 0
        cancelled = 0
        total_tasks = 0
        scheduled_count = 0
        critical_count = 0

        unscheduled = []
        unassigned = []
        overdue = []
        approaching = []
        critical_overdue = []
        noncritical_overdue = []
        low_slack = []
        missing_due = []
        exceeds_due = []
        exceeds_campaign_deadline = []

        schedule_end = None
        deadline_threshold = now + cls.DEADLINE_THRESHOLD
        campaign_deadline = campaign.launch_at

        for task in tasks:
            task_id = task.id
            task_map[task_id] = task
            total_tasks += 1

            if task.status == TaskStatus.COMPLETED:
                completed += 1
                continue

            if task.status == TaskStatus.CANCELLED:
                cancelled += 1
                continue

            active_ids.add(task_id)

            is_critical = task.is_critical
            due_at = task.due_at

            if is_critical:
                critical_count += 1

                if task.slack_hours is not None and task.slack_hours <= cls.SLACK_THRESHOLD:
                    low_slack.append(task_id)

            if task.assignee_id is None:
                unassigned.append(task_id)

            if due_at is None:
                missing_due.append(task_id)

            elif due_at < now:
                overdue.append(task_id)

                if is_critical:
                    critical_overdue.append(task_id)
                else:
                    noncritical_overdue.append(task_id)

            elif due_at <= deadline_threshold:
                approaching.append(task_id)

            if not cls.is_scheduled(task):
                unscheduled.append(task_id)
                continue

            scheduled_count += 1
            planned_end = task.planned_end

            if schedule_end is None or planned_end > schedule_end:
                schedule_end = planned_end

            if due_at is not None and planned_end > due_at:
                exceeds_due.append(task_id)

            if campaign_deadline is not None and planned_end > campaign_deadline:
                exceeds_campaign_deadline.append(task_id)

        return {
            "task_map": task_map,
            "active_ids": active_ids,
            "total_tasks": total_tasks,
            "completed": completed,
            "cancelled": cancelled,
            "scheduled_count": scheduled_count,
            "critical_count": critical_count,
            "unscheduled": unscheduled,
            "unassigned": unassigned,
            "overdue": overdue,
            "approaching": approaching,
            "critical_overdue": critical_overdue,
            "noncritical_overdue": noncritical_overdue,
            "low_slack": low_slack,
            "missing_due": missing_due,
            "exceeds_due": exceeds_due,
            "exceeds_campaign_deadline": exceeds_campaign_deadline,
            "schedule_end": schedule_end,
        }

    @staticmethod
    def collect_dependency_statistics(*, dependencies, task_map, active_ids):
        blockers = defaultdict(set)

        for dependency in dependencies:
            task_id = dependency.task_id

            if task_id not in active_ids:
                continue

            predecessor = task_map.get(dependency.depends_on_task_id)

            if predecessor is None or predecessor.status == TaskStatus.COMPLETED:
                continue

            blockers[task_id].add(predecessor.id)

        critical_blocked = []
        noncritical_blocked = []

        for task_id in blockers:
            if task_map[task_id].is_critical:
                critical_blocked.append(task_id)
            else:
                noncritical_blocked.append(task_id)

        return {
            "blockers": blockers,
            "critical_blocked": critical_blocked,
            "noncritical_blocked": noncritical_blocked,
        }

    @classmethod
    def build_factors(cls, *, campaign, statistics, dependency_statistics, optimization_stale, now):
        factors = []

        def add(code, risk, message, recommendation, ids=None, *, condition=None):
            should_add = bool(ids) if condition is None else condition

            if should_add:
                factors.append(cls.create_factor(
                    code=code, risk=risk, message=message,
                    recommendation=recommendation, task_ids=ids,
                ))

        active_ids = statistics["active_ids"]
        campaign_deadline = campaign.launch_at

        add(
            "CAMPAIGN_OVERDUE", Risk.CRITICAL,
            "The campaign deadline has passed while unfinished tasks remain.",
            "Review the campaign deadline and prioritize unfinished tasks.",
            active_ids,
            condition=campaign_deadline is not None and campaign_deadline < now and bool(active_ids),
        )

        add(
            "SCHEDULE_EXCEEDS_DEADLINE", Risk.CRITICAL,
            "The planned completion date exceeds the campaign deadline.",
            "Run a new optimization and review task assignments.",
            statistics["exceeds_campaign_deadline"],
        )

        add(
            "CRITICAL_TASK_OVERDUE", Risk.CRITICAL,
            "Critical tasks are overdue.",
            "Prioritize overdue critical tasks.",
            statistics["critical_overdue"],
        )

        add(
            "TASK_OVERDUE", Risk.HIGH,
            "Unfinished tasks are overdue.",
            "Review task deadlines and progress.",
            statistics["noncritical_overdue"],
        )

        add(
            "CRITICAL_TASK_BLOCKED", Risk.HIGH,
            "Critical tasks have unfinished dependencies.",
            "Resolve dependencies blocking critical tasks.",
            dependency_statistics["critical_blocked"],
        )

        add(
            "CRITICAL_LOW_SLACK", Risk.HIGH,
            "Critical tasks have insufficient slack hours.",
            "Monitor critical tasks and avoid additional delays.",
            statistics["low_slack"],
        )

        add(
            "STALE_OPTIMIZATION", Risk.MEDIUM,
            "The latest applied optimization is outdated.",
            "Generate a new optimization preview.",
            condition=optimization_stale,
        )

        add(
            "TASK_BLOCKED", Risk.MEDIUM,
            "Tasks have unfinished dependencies.",
            "Complete prerequisite tasks first.",
            dependency_statistics["noncritical_blocked"],
        )

        add(
            "DEADLINE_APPROACHING", Risk.MEDIUM,
            "Task deadlines are approaching within 48 hours.",
            "Review task progress and remaining work.",
            statistics["approaching"],
        )

        add(
            "UNSCHEDULED_TASK", Risk.MEDIUM,
            "Unfinished tasks have no valid schedule.",
            "Schedule unfinished tasks or run campaign optimization.",
            statistics["unscheduled"],
        )

        add(
            "UNASSIGNED_TASK", Risk.MEDIUM,
            "Unfinished tasks have no assignee.",
            "Assign available team members to unfinished tasks.",
            statistics["unassigned"],
        )

        add(
            "NO_CAMPAIGN_DEADLINE", Risk.MEDIUM,
            "The campaign has no launch date.",
            "Define a campaign deadline.",
            condition=campaign_deadline is None,
        )

        add(
            "NO_CAMPAIGN_TASKS", Risk.MEDIUM,
            "The campaign has no tasks to analyze.",
            "Create campaign tasks before evaluating scheduling risks.",
            condition=statistics["total_tasks"] == 0,
        )

        add(
            "TASK_MISSING_DEADLINE", Risk.MEDIUM,
            "Unfinished tasks have no deadline.",
            "Define task deadlines.",
            statistics["missing_due"],
        )

        add(
            "TASK_SCHEDULE_EXCEEDS_DEADLINE", Risk.HIGH,
            "Tasks are scheduled beyond their deadlines.",
            "Review task schedules and deadlines.",
            statistics["exceeds_due"],
        )

        factors.sort(
            key=lambda factor: (
                -cls.RISK_PRIORITY[factor["risk"]], factor["code"],
            ),
        )

        return factors

    @staticmethod
    def build_optimization_metadata(*, optimization_run, optimization_stale):
        return {
            "run_id": optimization_run.id if optimization_run is not None else None,
            "risk": optimization_run.risk if optimization_run is not None else None,
            "applied_at": optimization_run.applied_at if optimization_run is not None else None,
            "available": optimization_run is not None,
            "stale": optimization_stale,
        }

    @staticmethod
    def build_blocked_tasks(*, blockers, task_map):
        return [
            {
                "task_id": task_id,
                "blocked_by": sorted(predecessor_ids, key=str),
                "is_critical": task_map[task_id].is_critical,
            }
            for task_id, predecessor_ids in sorted(
                blockers.items(), key=lambda item: str(item[0]),
            )
        ]

    @staticmethod
    def build_summary(*, statistics, dependency_statistics, factors, affected_count):
        return {
            "total_tasks": statistics["total_tasks"],
            "active_tasks": len(statistics["active_ids"]),
            "completed_tasks": statistics["completed"],
            "cancelled_tasks": statistics["cancelled"],
            "scheduled_tasks": statistics["scheduled_count"],
            "unscheduled_tasks": len(statistics["unscheduled"]),
            "unassigned_tasks": len(statistics["unassigned"]),
            "overdue_tasks": len(statistics["overdue"]),
            "approaching_deadline_tasks": len(statistics["approaching"]),
            "blocked_tasks": len(dependency_statistics["blockers"]),
            "critical_tasks": statistics["critical_count"],
            "critical_overdue_tasks": len(statistics["critical_overdue"]),
            "critical_blocked_tasks": len(dependency_statistics["critical_blocked"]),
            "critical_low_slack_tasks": len(statistics["low_slack"]),
            "affected_tasks": affected_count,
            "risk_factors": len(factors),
        }

    @classmethod
    def analyze(cls, *, campaign, tasks, dependencies, optimization_run, optimization_stale, now):
        statistics = cls.collect_task_statistics(
            campaign=campaign, tasks=tasks, now=now,
        )

        dependency_statistics = cls.collect_dependency_statistics(
            dependencies=dependencies,
            task_map=statistics["task_map"],
            active_ids=statistics["active_ids"],
        )

        factors = cls.build_factors(
            campaign=campaign, statistics=statistics,
            dependency_statistics=dependency_statistics,
            optimization_stale=optimization_stale, now=now,
        )

        affected_ids = set()
        recommendations = {}

        for factor in factors:
            affected_ids.update(factor["task_ids"])
            recommendations[factor["recommendation"]] = None

        total_tasks = statistics["total_tasks"]
        completed = statistics["completed"]
        progress_total = total_tasks - statistics["cancelled"]
        campaign_deadline = campaign.launch_at

        data_complete = (
            total_tasks > 0
            and campaign_deadline is not None
            and not statistics["unscheduled"]
            and not statistics["missing_due"]
            and not statistics["unassigned"]
        )

        remaining_hours = (
            round((campaign_deadline - now).total_seconds() / 3600, 2)
            if campaign_deadline is not None else None
        )

        progress_percentage = (
            round(completed / progress_total * 100, 2)
            if progress_total else None
        )

        return {
            "campaign_id": campaign.id,
            "campaign_revision": campaign.revision,
            "analyzed_at": now,
            "risk": cls.get_overall_risk(factors=factors),
            "data_complete": data_complete,
            "launch_at": campaign_deadline,
            "remaining_hours": remaining_hours,
            "planned_completion_at": statistics["schedule_end"],
            "progress_percentage": progress_percentage,
            "optimization": cls.build_optimization_metadata(
                optimization_run=optimization_run,
                optimization_stale=optimization_stale,
            ),
            "summary": cls.build_summary(
                statistics=statistics,
                dependency_statistics=dependency_statistics,
                factors=factors, affected_count=len(affected_ids),
            ),
            "factors": factors,
            "blocked_tasks": cls.build_blocked_tasks(
                blockers=dependency_statistics["blockers"],
                task_map=statistics["task_map"],
            ),
            "recommendations": list(recommendations),
        }
