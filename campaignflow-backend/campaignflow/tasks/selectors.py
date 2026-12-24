from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.db.models import Count, DecimalField, Sum, Value, Q, F
from django.db.models.functions import Coalesce
from django.utils import timezone

from campaignflow.core.performance.batches import batches
from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import Task, TaskActivity, TaskComment, TaskDependency, TaskStatusHistory


class TaskSelector:
    RELATED_FIELDS = ("campaign", "assignee", "assignee__user", "required_skill")

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        queryset = Task.objects.filter(campaign__workspace_id=workspace_id)

        if not include_archived:
            queryset = queryset.filter(campaign__is_archived=False)

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace, include_archived=False):
        return cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_reference_tasks(cls, *, workspace_id, task_ids):
        return cls.get_scoped_queryset(workspace_id=workspace_id).filter(id__in=task_ids)

    @classmethod
    def get_by_id(cls, *, workspace, task_id):
        return cls.get_base_queryset(workspace=workspace).filter(id=task_id).first()

    @classmethod
    def get_campaign_tasks(cls, *, workspace, campaign_id):
        return cls.get_base_queryset(workspace=workspace).filter(campaign_id=campaign_id).order_by("created_at", "id")

    @classmethod
    def get_workspace_tasks(cls, *, workspace):
        return cls.get_base_queryset(workspace=workspace).order_by("created_at", "id")

    @classmethod
    def get_campaign_id(cls, *, workspace, task_id):
        return cls.get_scoped_queryset(workspace_id=workspace.id).filter(id=task_id).order_by().values_list("campaign_id", flat=True).first()

    @classmethod
    def get_for_update(cls, *, workspace, task_id, campaign_id=None):
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id).filter(id=task_id)

        if campaign_id is not None:
            queryset = queryset.filter(campaign_id=campaign_id)

        return queryset.select_for_update(of=("self",)).first()

    @classmethod
    def get_tasks_by_ids(cls, *, workspace_id, task_ids, include_archived=False):
        result = {}
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).order_by()

        for batch in batches(task_ids):
            for task in queryset.filter(id__in=batch).iterator(chunk_size=len(batch)):
                result[str(task.id)] = task

        return result

    @classmethod
    def exists(cls, *, workspace_id, task_id, include_archived=False):
        return cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).filter(id=task_id).exists()


class TaskWorkloadSelector:
    EXCLUDED_STATUSES = (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
    HOURS_OUTPUT_FIELD = DecimalField(max_digits=12, decimal_places=2)

    @staticmethod
    def get_period_bounds(*, start_date, end_date, tz):
        if start_date > end_date:
            raise ValueError("Start date must be on or before end date.")

        if end_date == date.max:
            raise ValueError("End date exceeds the supported date range.")

        period_start = datetime.combine(start_date, time.min, tzinfo=tz)
        period_end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)

        return period_start, period_end

    @classmethod
    def get_base_queryset(cls, *, workspace):
        return TaskSelector.get_scoped_queryset(workspace_id=workspace.id).exclude(status__in=cls.EXCLUDED_STATUSES)

    @classmethod
    def get_active_tasks_queryset(cls, *, workspace, start_date: date, end_date: date, member_ids=None):
        period_start, period_end = cls.get_period_bounds(start_date=start_date, end_date=end_date, tz=timezone.get_current_timezone())

        queryset = cls.get_base_queryset(workspace=workspace).filter(
            assignee__isnull=False, planned_start__gte=period_start, planned_start__lt=period_end,
        )

        if member_ids is not None:
            queryset = queryset.filter(assignee_id__in=member_ids)

        return queryset

    @classmethod
    def get_workspace_task_totals(cls, *, workspace, start_date: date, end_date: date, member_ids=None):
        queryset = cls.get_active_tasks_queryset(workspace=workspace, start_date=start_date, end_date=end_date, member_ids=member_ids)

        rows = queryset.order_by().values("assignee_id").annotate(
            assigned_hours=Coalesce(Sum("estimated_hours"), Value(Decimal("0.00")), output_field=cls.HOURS_OUTPUT_FIELD),
            active_tasks_count=Count("id"),
        )

        return {
            row["assignee_id"]: {
                "assigned_hours": row["assigned_hours"],
                "active_tasks_count": row["active_tasks_count"],
            }
            for row in rows
        }

    @classmethod
    def get_optimizer_busy_hours(cls, *, workspace, campaign, start_date: date, end_date: date, member_ids=None):
        """
        Estimate assigned workload in other campaigns during the optimization period.
        Busy hours are based on estimated hours, not exact calendar bookings.
        """
        workspace_timezone = ZoneInfo(workspace.timezone)
        period_start, period_end = cls.get_period_bounds(start_date=start_date, end_date=end_date, tz=workspace_timezone)

        queryset = cls.get_base_queryset(workspace=workspace).filter(
            assignee__isnull=False, planned_start__lt=period_end, planned_end__gt=period_start,
        ).exclude(campaign_id=campaign.id)

        if member_ids is not None:
            queryset = queryset.filter(assignee_id__in=member_ids)

        rows = queryset.order_by().values("assignee_id").annotate(
            busy_hours=Coalesce(Sum("estimated_hours"), Value(Decimal("0.00")), output_field=cls.HOURS_OUTPUT_FIELD),
        )

        return {row["assignee_id"]: row["busy_hours"] for row in rows}

    @classmethod
    def get_workspace_workload_tasks(cls, *, workspace, start_date, end_date, tz, campaign_id=None):
        period_start, period_end = cls.get_period_bounds(start_date=start_date, end_date=end_date, tz=tz)

        queryset = cls.get_base_queryset(workspace=workspace)

        if campaign_id is not None:
            queryset = queryset.filter(campaign_id=campaign_id)

        queryset = queryset.filter(
            Q(planned_start__isnull=True)
            | Q(planned_end__isnull=True)
            | Q(planned_start__gte=F("planned_end"))
            | Q(planned_start__lt=period_end, planned_end__gt=period_start)
        )

        return queryset.order_by("planned_start", "id")


class TaskDependencySelector:
    RELATED_FIELDS = ("task", "depends_on_task")

    @staticmethod
    def get_task(*, workspace, task_id):
        return TaskSelector.get_scoped_queryset(workspace_id=workspace.id).filter(id=task_id).first()

    @staticmethod
    def get_base_queryset(*, workspace):
        return TaskDependency.objects.filter(task__campaign__workspace_id=workspace.id, task__campaign__is_archived=False)

    @classmethod
    def get_dependencies(cls, *, workspace, task_id):
        return cls.get_base_queryset(workspace=workspace).filter(task_id=task_id).select_related(*cls.RELATED_FIELDS).order_by("created_at", "id")

    @classmethod
    def get_dependents(cls, *, workspace, task_id):
        queryset = TaskDependency.objects.filter(depends_on_task_id=task_id, depends_on_task__campaign__workspace_id=workspace.id, depends_on_task__campaign__is_archived=False)

        return queryset.select_related(*cls.RELATED_FIELDS).order_by("created_at", "id")

    @classmethod
    def get_dependency(cls, *, workspace, dependency_id, task_id=None):
        queryset = cls.get_base_queryset(workspace=workspace).filter(id=dependency_id)

        if task_id is not None:
            queryset = queryset.filter(task_id=task_id)

        return queryset.select_related(*cls.RELATED_FIELDS).first()

    @classmethod
    def get_campaign_dependencies(cls, *, workspace, campaign_id):
        return cls.get_base_queryset(workspace=workspace).filter(task__campaign_id=campaign_id, depends_on_task__campaign_id=campaign_id)

    @classmethod
    def get_campaign_graph(cls, *, workspace, campaign_id):
        return cls.get_campaign_dependencies(workspace=workspace, campaign_id=campaign_id).order_by().values_list("task_id", "depends_on_task_id")

    @classmethod
    def exists(cls, *, workspace, task_id, depends_on_task_id):
        return cls.get_base_queryset(workspace=workspace).filter(task_id=task_id, depends_on_task_id=depends_on_task_id).exists()


class TaskStatusSelector:
    @staticmethod
    def get_task(*, workspace, task_id, for_update=False):
        if for_update:
            return TaskSelector.get_for_update(workspace=workspace, task_id=task_id)

        return TaskSelector.get_scoped_queryset(workspace_id=workspace.id).filter(id=task_id).first()

    @staticmethod
    def get_status_history(*, workspace, task_id):
        return TaskStatusHistory.objects.filter(task_id=task_id, task__campaign__workspace_id=workspace.id).select_related("changed_by").order_by("created_at", "id")

    @staticmethod
    def get_incomplete_dependencies(*, task):
        return TaskDependency.objects.filter(task_id=task.id).exclude(depends_on_task__status=TaskStatus.COMPLETED).select_related("depends_on_task").order_by("created_at", "id")


class TaskCommentSelector:
    @staticmethod
    def get_task(*, workspace, task_id, include_archived=False):
        return TaskSelector.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).filter(id=task_id).first()

    @staticmethod
    def get_base_queryset(*, workspace=None, task_id=None, task=None):
        if task is not None:
            workspace_id = task.campaign.workspace_id
            task_id = task.id
        else:
            workspace_id = workspace.id if workspace is not None else None

        if workspace_id is None or task_id is None:
            return TaskComment.objects.none()

        return TaskComment.objects.filter(task_id=task_id, task__campaign__workspace_id=workspace_id, is_deleted=False)

    @classmethod
    def get_comments(cls, *, workspace=None, task_id=None, task=None):
        return cls.get_base_queryset(workspace=workspace, task_id=task_id, task=task).select_related("author").order_by("created_at", "id")

    @classmethod
    def get_comment(cls, *, workspace=None, task_id=None, task=None, comment_id, for_update=False):
        queryset = cls.get_base_queryset(workspace=workspace, task_id=task_id, task=task).filter(id=comment_id).select_related("author", "task__campaign")

        if for_update:
            queryset = queryset.select_for_update(of=("self",))
        return queryset.first()


class TaskActivitySelector:
    @staticmethod
    def get_activities(*, workspace=None, task_id=None, task=None):
        if task is not None:
            workspace_id = task.campaign.workspace_id
            task_id = task.id
        else:
            workspace_id = workspace.id if workspace is not None else None

        if workspace_id is None or task_id is None:
            return TaskActivity.objects.none()

        return TaskActivity.objects.filter(task_id=task_id, task__campaign__workspace_id=workspace_id).select_related("actor").order_by("-created_at", "-id")


class CampaignScheduleSelector:
    RELATED_FIELDS = ("assignee", "assignee__user", "required_skill")

    @classmethod
    def get_tasks(cls, *, campaign, assignee_id=None, status=None, is_critical=None):
        queryset = Task.objects.filter(campaign_id=campaign.id, campaign__is_archived=False).select_related(*cls.RELATED_FIELDS)

        if assignee_id is not None:
            queryset = queryset.filter(assignee_id=assignee_id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if is_critical is not None:
            queryset = queryset.filter(is_critical=is_critical)

        return queryset.order_by("planned_start", "planned_end", "id")

    @staticmethod
    def get_dependencies(campaign=None, *, task_ids=None):
        queryset = TaskDependency.objects.filter(task__campaign_id=campaign.id, depends_on_task__campaign_id=campaign.id, task__campaign__is_archived=False)

        if task_ids is not None:
            task_ids = set(task_ids)
            queryset = queryset.filter(task_id__in=task_ids, depends_on_task_id__in=task_ids)

        return queryset.select_related("task", "depends_on_task").order_by("task_id", "depends_on_task_id")