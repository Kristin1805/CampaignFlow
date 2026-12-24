from collections import defaultdict
from datetime import timedelta, time

from django.db.models import Count, F, Q, Sum, Exists, OuterRef
from rest_framework.exceptions import ValidationError

from campaignflow.campaigns.models import Campaign
from campaignflow.tasks.enums import TaskStatus, TaskPriority
from campaignflow.content.enums import ContentStatus
from campaignflow.documents.enums import DocumentStatus
from campaignflow.approvals.models import ApprovalStatus
from campaignflow.approvals.enums import ApprovalStageType, ApprovalRequestStatus, ApprovalTargetType
from campaignflow.analytics.selectors import FinanceSelector, PerformanceSelector
from campaignflow.analytics.services import FinanceDashboardService
from campaignflow.analytics.enums import PerformanceGrain
from campaignflow.organization.services import WorkspaceCapacityService
from campaignflow.organization.workload import WorkloadCalculator
from campaignflow.organization.enums import WorkloadStatus
from campaignflow.optimizer.models import OptimizationRun

from .constants import ZERO, PREVIEW_SIZE, MAX_TASK_SCHEDULE_DAYS, DEFAULT_WORKLOAD_DAYS
from .selectors import DashboardSelector as S, TASK_TERMINAL, CONTENT_TERMINAL, APPROVAL_ACTIVE, date_series, status_counts
from .permissions import DashboardPermission
from .utils import percent, grouped_counts, group_start, rounded
from ..core.performance.monitoring import monitor_operation

TASK_FIELDS = ("id", "campaign_id", "title", "assignee_id", "required_skill_id", "priority", "status", "estimated_hours", "actual_hours", "due_at", "planned_start", "planned_end", "is_critical")
CONTENT_FIELDS = ("id", "campaign_id", "title", "status", "platform_id", "content_format_id", "assignee_id", "publication_at", "published_at")
DOCUMENT_FIELDS = ("id", "campaign_id", "title", "status", "owner_id", "period_start", "period_end", "revision", "latest_version", "updated_at")
QUEUE_FIELDS = ("id", "stage_id", "stage__request_id", "stage__request__campaign_id", "stage__request__client_id", "stage__request__target_type", "stage__request__content_item_id", "stage__request__document_id", "stage__stage_type", "member_id", "activated_at")
TASK_QUEUE_FIELDS = ("id", "task_id", "task__campaign_id", "reviewer_id", "created_at")
ACTIVITY_FIELDS = ("id", "task_id", "task__campaign_id", "action", "created_at")


class DashboardService:
    @staticmethod
    def metadata(scope):
        return {"workspace_id": scope.workspace.pk, "campaign_id": scope.campaign_id, "client_id": scope.client_id, "timezone": scope.workspace.timezone, "as_of": scope.as_of, "date_from": scope.date_from, "date_to": scope.date_to, "grouping": scope.grouping, "upcoming_until_exclusive": scope.upcoming_end, "snapshot_kind": "current_state", "date_scope": "series_only"}

    @staticmethod
    def series(queryset, field, scope, *, date_field=False):
        return grouped_counts(date_series(queryset, field, scope, date_field=date_field), scope)

    @classmethod
    @monitor_operation("dashboard.campaigns")
    def campaigns(cls, scope):
        active = S.scoped_campaigns(scope)
        all_campaigns = S.scoped_campaigns(scope, active=False)
        counts = status_counts(active, "status", Campaign.Status.values)
        archived = all_campaigns.filter(is_archived=True).count()
        milestones = []
        upcoming_date = scope.today + timedelta(days=scope.upcoming_days)
        for event, field, lookup in (("start", "starts_on", {"starts_on__gte": scope.today, "starts_on__lt": upcoming_date}), ("end", "ends_on", {"ends_on__gte": scope.today, "ends_on__lt": upcoming_date}), ("launch", "launch_at", {"launch_at__gte": scope.as_of, "launch_at__lt": scope.upcoming_end})):
            queryset = active.exclude(status__in=(Campaign.Status.COMPLETED, Campaign.Status.CANCELLED)).filter(**lookup)
            for row in queryset.order_by(field, "id").values("id", "name", field)[:PREVIEW_SIZE]:
                value = row[field]
                milestones.append({"campaign_id": row["id"], "name": row["name"], "type": event, "date": value})
        # Dates and aware datetimes are separate milestone types; sort by local day.
        def milestone_key(item):
            value = item["date"]
            day = value.astimezone(scope.tz).date() if hasattr(value, "astimezone") else value
            return day, item["type"], str(item["campaign_id"])
        milestones.sort(key=milestone_key)
        total = sum(counts.values())
        return {"total": total, "archived": archived, "total_including_archived": total + archived, "active": counts[Campaign.Status.ACTIVE], "completed": counts[Campaign.Status.COMPLETED], "by_status": counts, "upcoming_milestones": milestones[:PREVIEW_SIZE]}

    @classmethod
    @monitor_operation("dashboard.tasks")
    def tasks(cls, scope, filters=None):
        queryset = S.tasks(scope, filters)
        open_filter = ~Q(status__in=TASK_TERMINAL)
        status_fields = {f"_status_{i}": Count("pk", filter=Q(status=value)) for i, value in enumerate(TaskStatus.values)}
        priority_fields = {f"_priority_{i}": Count("pk", filter=Q(priority=value)) for i, value in enumerate(TaskPriority.values)}
        aggregate = S.plan_current(queryset).aggregate(
            **status_fields, **priority_fields,
            total=Count("pk"), assigned=Count("pk", filter=Q(assignee_id__isnull=False)),
            unassigned_open=Count("pk", filter=open_filter & Q(assignee_id__isnull=True)),
            overdue=Count("pk", filter=open_filter & Q(due_at__lt=scope.as_of)),
            upcoming=Count("pk", filter=open_filter & Q(due_at__gte=scope.as_of, due_at__lt=scope.upcoming_end)),
            unscheduled=Count("pk", filter=open_filter & (Q(planned_start__isnull=True) | Q(planned_end__isnull=True) | Q(planned_start__gte=F("planned_end")))),
            estimated_hours=Sum("estimated_hours"), actual_hours=Sum("actual_hours"),
            flagged_critical=Count("pk", filter=open_filter & Q(is_critical=True)),
            current_critical=Count("pk", filter=open_filter & Q(is_critical=True, plan_current=True)),
        )
        counts = {value: aggregate.pop(f"_status_{i}") for i, value in enumerate(TaskStatus.values)}
        priorities = {value: aggregate.pop(f"_priority_{i}") for i, value in enumerate(TaskPriority.values)}
        total, cancelled, completed = aggregate["total"], counts[TaskStatus.CANCELLED], counts[TaskStatus.COMPLETED]
        aggregate.update(estimated_hours=aggregate["estimated_hours"] or ZERO, actual_hours=aggregate["actual_hours"] or ZERO, open=total - cancelled - completed, completed=completed, completion_percent=percent(completed, total - cancelled), by_status=counts, by_priority=priorities)
        aggregate["due_series"] = cls.series(queryset.exclude(status=TaskStatus.CANCELLED), "due_at", scope)
        aggregate["completion_events_series"] = cls.series(S.task_completion_events(queryset), "created_at", scope)
        aggregate["upcoming_preview"] = list(S.task_bucket(queryset, scope, "upcoming").order_by("due_at", "id").values(*TASK_FIELDS)[:PREVIEW_SIZE])
        aggregate["overdue_preview"] = list(S.task_bucket(queryset, scope, "overdue").order_by("due_at", "id").values(*TASK_FIELDS)[:PREVIEW_SIZE])
        if not scope.personal:
            dependencies = S.task_dependencies(scope, queryset)
            aggregate["dependencies"] = dependencies.aggregate(total=Count("pk"), blocking_edges=Count("pk", filter=~Q(task__status__in=TASK_TERMINAL) & ~Q(depends_on_task__status=TaskStatus.COMPLETED)))
        return aggregate

    @classmethod
    @monitor_operation("dashboard.content")
    def content(cls, scope, filters=None):
        queryset = S.content(scope, filters)
        open_filter = ~Q(status__in=CONTENT_TERMINAL)
        status_fields = {f"_status_{i}": Count("pk", filter=Q(status=value)) for i, value in enumerate(ContentStatus.values)}
        aggregate = queryset.aggregate(**status_fields, total=Count("pk"), overdue=Count("pk", filter=open_filter & Q(publication_at__lt=scope.as_of)), upcoming=Count("pk", filter=open_filter & Q(publication_at__gte=scope.as_of, publication_at__lt=scope.upcoming_end)), unscheduled=Count("pk", filter=open_filter & Q(publication_at__isnull=True)))
        counts = {value: aggregate.pop(f"_status_{i}") for i, value in enumerate(ContentStatus.values)}
        aggregate.update(by_status=counts, scheduled=counts[ContentStatus.SCHEDULED], published=counts[ContentStatus.PUBLISHED], publication_percent=percent(counts[ContentStatus.PUBLISHED], aggregate["total"] - counts[ContentStatus.CANCELLED]))
        aggregate["by_platform"] = list(queryset.order_by().values("platform_id", "platform__name").annotate(count=Count("pk")).order_by("platform__name", "platform_id"))
        aggregate["by_format"] = list(queryset.order_by().values("content_format_id", "content_format__name").annotate(count=Count("pk")).order_by("content_format__name", "content_format_id"))
        aggregate["publication_schedule_series"] = cls.series(queryset.exclude(status=ContentStatus.CANCELLED), "publication_at", scope)
        aggregate["published_series"] = cls.series(queryset.filter(status=ContentStatus.PUBLISHED), "published_at", scope)
        aggregate["created_series"] = cls.series(queryset, "created_at", scope)
        aggregate["upcoming_preview"] = list(S.content_bucket(queryset, scope, "upcoming").order_by("publication_at", "id").values(*CONTENT_FIELDS)[:PREVIEW_SIZE])
        return aggregate

    @classmethod
    @monitor_operation("dashboard.documents")
    def documents(cls, scope, filters=None):
        queryset = S.documents(scope, filters)
        counts = status_counts(queryset, "status", DocumentStatus.values)
        total = sum(counts.values())
        versions = S.document_versions(queryset)
        return {"total": total, "by_status": counts, "completion_percent": percent(counts[DocumentStatus.COMPLETED], total), "updated_in_period": queryset.filter(updated_at__gte=scope.period_start, updated_at__lt=scope.period_end).count(), "created_series": cls.series(queryset, "created_at", scope), "version_activity_series": cls.series(versions, "created_at", scope), "recent_preview": list(queryset.order_by("-updated_at", "-id").values(*DOCUMENT_FIELDS)[:PREVIEW_SIZE])}

    @staticmethod
    def queue_row(row):
        return {"reviewer_assignment_id": row["id"], "stage_id": row["stage_id"], "request_id": row["stage__request_id"], "campaign_id": row["stage__request__campaign_id"], "client_id": row["stage__request__client_id"], "target_type": row["stage__request__target_type"], "content_item_id": row["stage__request__content_item_id"], "document_id": row["stage__request__document_id"], "stage_type": row["stage__stage_type"], "member_id": row["member_id"], "activated_at": row["activated_at"]}

    @staticmethod
    def task_queue_row(row):
        return {"approval_id": row["id"], "task_id": row["task_id"], "campaign_id": row["task__campaign_id"], "reviewer_id": row["reviewer_id"], "created_at": row["created_at"]}

    @classmethod
    def approvals(cls, scope):
        queue = S.approval_queue(scope)
        legacy_queue = S.task_approval_queue(scope)
        aggregate = queue.aggregate(total=Count("pk"), requests=Count("stage__request_id", distinct=True), internal=Count("pk", filter=Q(stage__stage_type=ApprovalStageType.INTERNAL)), client=Count("pk", filter=Q(stage__stage_type=ApprovalStageType.CLIENT)), content=Count("pk", filter=Q(stage__request__target_type=ApprovalTargetType.CONTENT)), document=Count("pk", filter=Q(stage__request__target_type=ApprovalTargetType.DOCUMENT)))
        aggregate["task_reviews"] = legacy_queue.count()
        aggregate["total_review_assignments"] = aggregate["total"] + aggregate["task_reviews"]
        aggregate["queue_preview"] = [cls.queue_row(row) for row in queue.order_by("activated_at", "id").values(*QUEUE_FIELDS)[:PREVIEW_SIZE]]
        aggregate["task_queue_preview"] = [cls.task_queue_row(row) for row in legacy_queue.order_by("created_at", "id").values(*TASK_QUEUE_FIELDS)[:PREVIEW_SIZE]]
        if not scope.personal:
            requests = S.approval_requests(scope)
            counts = status_counts(requests, "status", ApprovalRequestStatus.values)
            aggregate["requests_by_status"] = counts
            aggregate["active_requests"] = sum(counts[key] for key in APPROVAL_ACTIVE)
            aggregate["task_approvals_by_status"] = status_counts(S.task_approvals(scope), "status", ApprovalStatus.values)
            aggregate["submitted_series"] = cls.series(requests, "created_at", scope)
            aggregate["completed_series"] = cls.series(requests.filter(status=ApprovalRequestStatus.APPROVED), "completed_at", scope)
        return aggregate

    @classmethod
    def planning(cls, scope):
        campaigns = S.scoped_campaigns(scope)
        runs = OptimizationRun.objects.filter(campaign_id=OuterRef("pk"), feasible=True, applied_at__isnull=False)
        planned = campaigns.annotate(has_plan=Exists(runs), current_plan=Exists(runs.filter(applied_campaign_revision=OuterRef("revision"))))
        result = planned.aggregate(campaigns=Count("pk"), applied_plans=Count("pk", filter=Q(has_plan=True)), current_plans=Count("pk", filter=Q(current_plan=True)))
        result["stale_plans"] = result["applied_plans"] - result["current_plans"]
        result["unplanned_campaigns"] = result["campaigns"] - result["applied_plans"]
        if scope.campaign_id:
            result["latest_applied_run"] = OptimizationRun.objects.filter(campaign_id__in=S.campaign_ids(scope), campaign_id=scope.campaign_id, feasible=True, applied_at__isnull=False).order_by("-applied_at", "-created_at", "-id").values("id", "applied_at", "applied_campaign_revision", "risk", "makespan_hours", "engine_version").first()
        return result

    @classmethod
    def finance(cls, scope, *, include_expenses=False):
        if scope.personal or not DashboardPermission.can_view_finance(scope.membership):
            return None
        settings = FinanceSelector.settings(scope.workspace, required=False)
        if settings is None:
            return {"configured": False, "budget": None, "expenses": None}
        filters = {"campaign_id": scope.campaign_id, "client_id": scope.client_id}
        result = {"configured": True, "currency": settings.currency, "budget_scope": "all_time", "budget": FinanceDashboardService.budget_overview(workspace=scope.workspace, finance=settings, filters=filters)}
        if include_expenses:
            result["expenses"] = FinanceDashboardService.expense_overview(workspace=scope.workspace, finance=settings, filters={**filters, "date_from": scope.date_from, "date_to": scope.date_to, "grouping": scope.grouping})
        return result

    @classmethod
    @monitor_operation("dashboard.performance")
    def performance(cls, scope, filters=None, *, strict=False):
        if scope.personal or not DashboardPermission.can_view_finance(scope.membership):
            return None
        filters = filters or {}
        finance = FinanceSelector.settings(scope.workspace, required=False)
        grain = filters.get("grain", PerformanceGrain.CAMPAIGN)
        if strict and scope.date_to > scope.today:
            raise ValidationError({"date_to": "Observed performance cannot include future dates."})
        end = min(scope.date_to, scope.today)
        if finance is None:
            return {"configured": False, "grain": grain, "totals": None, "series": []}
        if scope.date_from > end:
            return {"configured": True, "currency": finance.currency, "grain": grain, "totals": None, "series": [], "reason": "no_observed_dates"}
        # Reuse CF-072 metrics/coverage. Restrict archived target references in
        # active dashboards without rewriting historical records in analytics.
        scoped = {"campaign_id": scope.campaign_id, "client_id": scope.client_id, "grain": grain, "date_from": scope.date_from, "date_to": end}
        for key in ("platform_id", "content_item_id", "utm_version_id"):
            if key in filters:
                scoped[key] = filters[key]
        queryset = FinanceSelector.performance_list(scope.workspace, scoped).filter(currency=finance.currency).filter(Q(content_item_id__isnull=True) | Q(content_item__is_archived=False)).filter(Q(utm_version_id__isnull=True) | Q(utm_version__link__is_archived=False, utm_version__is_archived=False)).filter(Q(utm_version__link__content_item_id__isnull=True) | Q(utm_version__link__content_item__is_archived=False)).order_by()
        from django.db.models import DateField
        from django.db.models.functions import TruncWeek, TruncMonth
        expression = F("date") if scope.grouping == "day" else (TruncWeek("date", output_field=DateField()) if scope.grouping == "week" else TruncMonth("date", output_field=DateField()))
        aggregate = PerformanceSelector.aggregates()
        totals = PerformanceSelector.summarize_row(queryset.aggregate(**aggregate))
        series = [{"period": row["period"], **PerformanceSelector.summarize_row(row)} for row in queryset.annotate(period=expression).values("period").annotate(**aggregate).order_by("period")]
        return {"configured": True, "currency": finance.currency, "grain": grain, "date_from": scope.date_from, "date_to": end, "grouping": scope.grouping, "totals": totals, "series": series}

    @classmethod
    @monitor_operation("dashboard.overview")
    def overview(cls, scope):
        if scope.personal:
            result = {"meta": cls.metadata(scope), "member_id": scope.membership.pk, "approvals": cls.approvals(scope)}
            if DashboardPermission.is_guest(scope.membership):
                return result
            result.update(tasks=cls.tasks(scope), content=cls.content(scope), documents=cls.documents(scope), recent_activity=list(S.activity(scope).order_by("-created_at", "-id").values(*ACTIVITY_FIELDS)[:PREVIEW_SIZE]))
            # Workload is forward-looking, independent of the historical charts.
            from dataclasses import replace
            from .workload import DashboardWorkloadService
            workload_scope = replace(scope, date_from=scope.today, date_to=scope.today + timedelta(days=DEFAULT_WORKLOAD_DAYS - 1), grouping="day")
            members = list(DashboardWorkloadService.members(workload_scope, {}))
            result["workload"] = {"date_from": workload_scope.date_from, "date_to": workload_scope.date_to, "member": next(iter(DashboardWorkloadService.member_rows(workload_scope, members)), None)}
            return result
        return {"meta": cls.metadata(scope), "team": {"active_internal_members": S.members(scope.workspace).count()}, "campaigns": cls.campaigns(scope), "tasks": cls.tasks(scope), "content": cls.content(scope), "documents": cls.documents(scope), "approvals": cls.approvals(scope), "planning": cls.planning(scope), "finance": cls.finance(scope), "performance": cls.performance(scope)}

    @classmethod
    def campaign_rows(cls, scope, rows):
        ids = [row["id"] for row in rows]
        tasks = {row["campaign_id"]: row for row in S.tasks(scope).filter(campaign_id__in=ids).order_by().values("campaign_id").annotate(total=Count("pk"), completed=Count("pk", filter=Q(status=TaskStatus.COMPLETED)), cancelled=Count("pk", filter=Q(status=TaskStatus.CANCELLED)), overdue=Count("pk", filter=~Q(status__in=TASK_TERMINAL) & Q(due_at__lt=scope.as_of)))}
        content = {row["campaign_id"]: row for row in S.content(scope).filter(campaign_id__in=ids).order_by().values("campaign_id").annotate(total=Count("pk"), published=Count("pk", filter=Q(status=ContentStatus.PUBLISHED)))}
        for row in rows:
            task = tasks.get(row["id"], {"total": 0, "completed": 0, "cancelled": 0, "overdue": 0})
            posts = content.get(row["id"], {"total": 0, "published": 0})
            row["tasks"] = {key: value for key, value in task.items() if key != "campaign_id"}
            row["tasks"]["completion_percent"] = percent(task["completed"], task["total"] - task["cancelled"])
            row["content"] = {key: value for key, value in posts.items() if key != "campaign_id"}
        return rows
