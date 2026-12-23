from collections import defaultdict
from datetime import time
from itertools import islice

from django.db.models import Count, F, Sum, Value, DecimalField
from django.db.models.functions import Greatest

from campaignflow.organization.enums import WorkloadStatus
from campaignflow.organization.services import WorkspaceCapacityService
from campaignflow.organization.workload import WorkloadCalculator

from .constants import ZERO, MAX_TASK_SCHEDULE_DAYS
from .selectors import DashboardSelector as S
from .utils import grouped_counts, group_start, rounded


class DashboardWorkloadService:
    BATCH_SIZE = 100
    DAY_START = time(9, 0)  # Matches the existing organization workload service.

    @staticmethod
    def members(scope, filters):
        return S.workload_members(scope, filters)

    @classmethod
    def member_rows(cls, scope, members):
        members = list(members)
        if not members:
            return []
        ids = [member.pk for member in members]
        capacity = {member.pk: WorkspaceCapacityService.calculate_member_capacity(member=member, start_date=scope.date_from, end_date=scope.date_to) for member in members}
        state = {member.pk: {"hours": defaultdict(lambda: ZERO), "scheduled_tasks": 0, "unscheduled_tasks": 0, "unscheduled_remaining_hours": ZERO, "unsupported_schedule_tasks": 0, "unsupported_schedule_remaining_hours": ZERO} for member in members}
        for task in S.workload_tasks(scope, ids).iterator(chunk_size=1000):
            bucket = state[task.assignee_id]
            remaining = WorkloadCalculator.get_remaining_task_hours(task)
            if not WorkloadCalculator.is_scheduled(task):
                bucket["unscheduled_tasks"] += 1
                bucket["unscheduled_remaining_hours"] += remaining
                continue
            local_start = task.planned_start.astimezone(scope.tz).date()
            local_end = task.planned_end.astimezone(scope.tz).date()
            if (local_end - local_start).days + 1 > MAX_TASK_SCHEDULE_DAYS or local_end.year >= 9999:
                bucket["unsupported_schedule_tasks"] += 1
                bucket["unsupported_schedule_remaining_hours"] += remaining
                continue
            member_capacity = capacity[task.assignee_id]
            distribution = WorkloadCalculator.distribute_task_hours(task=task, working_days=member_capacity["working_days"], hours_per_day=member_capacity["working_hours_per_day"], day_start=cls.DAY_START, tz=scope.tz, start_date=scope.date_from, end_date=scope.date_to)
            bucket["scheduled_tasks"] += 1
            for day, hours in distribution.items():
                bucket["hours"][day] += hours
        totals = {row["assignee_id"]: row for row in S.workload_task_totals(scope, ids)}
        result = []
        for member in members:
            data, counts, cap = state[member.pk], totals.get(member.pk, {}), capacity[member.pk]
            daily = []
            for item in cap["daily_capacity"]:
                day = item["date"]
                available = item["available_hours"]
                allocated = data["hours"][day]
                daily.append({"date": day, "is_time_off": item["is_time_off"], "is_working_day": item["is_working_day"], **WorkloadCalculator.build_metrics(capacity=available, workload=allocated)})
            raw_total = sum(data["hours"].values(), ZERO)
            metrics = WorkloadCalculator.build_metrics(capacity=cap["total_available_hours"], workload=raw_total)
            series = defaultdict(lambda: {"capacity": ZERO, "workload": ZERO})
            for item in cap["daily_capacity"]:
                period = group_start(item["date"], scope.grouping)
                series[period]["capacity"] += item["available_hours"]
                series[period]["workload"] += data["hours"][item["date"]]
            user = member.user
            result.append({
                "member_id": member.pk, "user_id": member.user_id, "name": user.get_full_name() or user.email,
                "skills": sorted(skill.skill.code for skill in member.member_skills.all()),
                "task_count": counts.get("task_count", 0), "open_tasks": counts.get("open_tasks", 0), "completed_tasks": counts.get("completed_tasks", 0), "overdue_tasks": counts.get("overdue_tasks", 0),
                "estimated_hours_all_time": counts.get("estimated_hours") or ZERO, "actual_hours_all_time": counts.get("actual_hours") or ZERO,
                **metrics, "scheduled_tasks": data["scheduled_tasks"], "unscheduled_tasks": data["unscheduled_tasks"], "unscheduled_remaining_hours": rounded(data["unscheduled_remaining_hours"]),
                "unsupported_schedule_tasks": data["unsupported_schedule_tasks"], "unsupported_schedule_remaining_hours": rounded(data["unsupported_schedule_remaining_hours"]),
                "workload_complete": data["unscheduled_remaining_hours"] == ZERO and data["unsupported_schedule_remaining_hours"] == ZERO,
                "overloaded_days": sum(item["status"] == WorkloadStatus.OVERLOADED for item in daily),
                "time_off_working_days": cap["unavailable_days"],
                "series": [{"period": period, **WorkloadCalculator.build_metrics(capacity=values["capacity"], workload=values["workload"])} for period, values in sorted(series.items())],
            })
        return result

    @staticmethod
    def summarize(rows):
        totals = {"total_members": 0, "capacity_hours": ZERO, "workload_hours": ZERO, "remaining_capacity_hours": ZERO, "overload_hours": ZERO, "unscheduled_remaining_hours": ZERO, "unsupported_schedule_remaining_hours": ZERO, "open_tasks": 0, "completed_tasks": 0, "overdue_tasks": 0, "scheduled_tasks": 0, "unscheduled_tasks": 0, "unsupported_schedule_tasks": 0, "estimated_hours_all_time": ZERO, "actual_hours_all_time": ZERO}
        statuses = {str(value): 0 for value in WorkloadStatus.values}
        series = defaultdict(lambda: {"capacity": ZERO, "workload": ZERO})
        for row in rows:
            totals["total_members"] += 1
            for key in totals:
                if key != "total_members":
                    totals[key] += row[key]
            statuses[str(row["status"])] += 1
            for item in row["series"]:
                series[item["period"]]["capacity"] += item["capacity_hours"]
                series[item["period"]]["workload"] += item["workload_hours"]
        return {**totals, "utilization_percentage": WorkloadCalculator.get_utilization(capacity=totals["capacity_hours"], workload=totals["workload_hours"]), "by_status": statuses, "overloaded_members": statuses[str(WorkloadStatus.OVERLOADED)], "underutilized_members": statuses[str(WorkloadStatus.AVAILABLE)], "workload_complete": totals["unscheduled_remaining_hours"] == ZERO and totals["unsupported_schedule_remaining_hours"] == ZERO, "series": [{"period": period, **WorkloadCalculator.build_metrics(capacity=values["capacity"], workload=values["workload"])} for period, values in sorted(series.items())]}

    @classmethod
    def iter_rows(cls, scope, filters):
        # Page/batch member retrieval handles availability/skills/time-off via
        # the existing prefetches. Tasks are streamed once per bounded batch.
        iterator = cls.members(scope, filters).iterator(chunk_size=cls.BATCH_SIZE)
        while batch := list(islice(iterator, cls.BATCH_SIZE)):
            yield from cls.member_rows(scope, batch)

    @classmethod
    def summary(cls, scope, filters):
        result = cls.summarize(cls.iter_rows(scope, filters))
        selected = cls.members(scope, filters).order_by().values("pk")
        from .selectors import TASK_TERMINAL
        source = S.tasks(scope).filter(assignee_id__in=selected).exclude(status__in=TASK_TERMINAL).order_by()
        skill_rows = source.values("required_skill_id", "required_skill__code", "required_skill__name").annotate(tasks=Count("pk"), remaining_hours=Sum(Greatest(F("estimated_hours") - F("actual_hours"), Value(ZERO), output_field=DecimalField(max_digits=30, decimal_places=2)))).order_by("required_skill__name", "required_skill_id")
        # A task has one required skill: no double-counting multi-skilled staff.
        result["open_task_demand_by_required_skill_all_time"] = list(skill_rows)
        result["unassigned_open_tasks_in_scope"] = S.tasks(scope).filter(assignee_id__isnull=True).exclude(status__in=TASK_TERMINAL).count() if not scope.personal and not filters.get("member_id") and not filters.get("skill") else None
        return result
