from datetime import timedelta

from django.db.models import Count, Exists, F, OuterRef, Q, Sum, DateField
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from rest_framework.exceptions import NotFound

from campaignflow.campaigns.models import Campaign
from campaignflow.clients.models import Client
from campaignflow.tasks.models import Task, TaskDependency, TaskActivity, TaskStatusHistory
from campaignflow.tasks.enums import TaskStatus
from campaignflow.content.models import ContentItem, ContentPlatform, ContentFormat
from campaignflow.content.enums import ContentStatus
from campaignflow.documents.models import Document, DocumentVersion
from campaignflow.approvals.models import ApprovalStatus
from campaignflow.approvals.enums import ApprovalStageType, ApprovalRequestStatus, ApprovalTargetType
from campaignflow.approvals.selectors import ApprovalRequestSelector, ApprovalRequestReviewerSelector, TaskApprovalSelector
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceCapacitySelector
from campaignflow.optimizer.models import OptimizationRun

from .enums import TaskBucket, ContentBucket
from .permissions import DashboardPermission

TASK_TERMINAL = (TaskStatus.COMPLETED, TaskStatus.CANCELLED)
CONTENT_TERMINAL = (ContentStatus.PUBLISHED, ContentStatus.CANCELLED)
APPROVAL_ACTIVE = (ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS)


def apply_filters(queryset, filters, field_map):
    for key, field in field_map.items():
        if filters.get(key) is not None:
            queryset = queryset.filter(**{field: filters[key]})
    return queryset


def date_series(queryset, field, scope, *, date_field=False):
    """Count events only in the selected workspace-local calendar period."""
    options = {field + "__gte": scope.date_from if date_field else scope.period_start, field + "__lte" if date_field else field + "__lt": scope.date_to if date_field else scope.period_end}
    queryset = queryset.filter(**options).order_by()
    if date_field:
        expression = F(field) if scope.grouping == "day" else (TruncWeek(field, output_field=DateField()) if scope.grouping == "week" else TruncMonth(field, output_field=DateField()))
    else:
        expression = TruncDate(field, tzinfo=scope.tz) if scope.grouping == "day" else (TruncWeek(field, tzinfo=scope.tz) if scope.grouping == "week" else TruncMonth(field, tzinfo=scope.tz))
    return queryset.annotate(period=expression).values("period").annotate(count=Count("pk")).order_by("period")


def status_counts(queryset, field, choices):
    counts = dict(queryset.order_by().values(field).annotate(total=Count("pk")).values_list(field, "total"))
    return {str(value): counts.get(value, 0) for value in choices}


class DashboardSelector:
    @staticmethod
    def clients(workspace, *, active=True):
        queryset = Client.objects.filter(workspace_id=workspace.pk)
        return queryset.filter(is_archived=False) if active else queryset

    @staticmethod
    def campaigns(workspace, *, active=True, campaign_id=None, client_id=None):
        queryset = Campaign.objects.filter(workspace_id=workspace.pk).filter(Q(client_id__isnull=True) | Q(client__workspace_id=workspace.pk))
        if active:
            queryset = queryset.filter(is_archived=False).filter(Q(client_id__isnull=True) | Q(client__is_archived=False))
        return apply_filters(queryset, {"campaign_id": campaign_id, "client_id": client_id}, {"campaign_id": "pk", "client_id": "client_id"})

    @classmethod
    def scoped_campaigns(cls, scope, *, active=True):
        return cls.campaigns(scope.workspace, active=active, campaign_id=scope.campaign_id, client_id=scope.client_id)

    @classmethod
    def campaign_ids(cls, scope):
        return cls.scoped_campaigns(scope).order_by().values("pk")

    @staticmethod
    def members(workspace):
        return WorkspaceMember.objects.filter(workspace_id=workspace.pk, user__is_active=True).exclude(role=WorkspaceMember.Role.GUEST)

    @classmethod
    def tasks(cls, scope, filters=None):
        queryset = Task.objects.filter(campaign_id__in=cls.campaign_ids(scope)).filter(Q(assignee_id__isnull=True) | Q(assignee__workspace_id=scope.workspace.pk))
        if scope.personal:
            queryset = queryset.filter(assignee_id=scope.own_member_id)
        return apply_filters(queryset, filters or {}, {"member_id": "assignee_id", "status": "status", "priority": "priority"})

    @classmethod
    def content(cls, scope, filters=None):
        queryset = ContentItem.objects.filter(campaign_id__in=cls.campaign_ids(scope), is_archived=False, platform__workspace_id=scope.workspace.pk, content_format__workspace_id=scope.workspace.pk).filter(Q(assignee_id__isnull=True) | Q(assignee__workspace_id=scope.workspace.pk))
        if scope.personal:
            queryset = queryset.filter(assignee_id=scope.own_member_id)
        return apply_filters(queryset, filters or {}, {"member_id": "assignee_id", "status": "status", "platform_id": "platform_id", "format_id": "content_format_id"})

    @classmethod
    def documents(cls, scope, filters=None):
        queryset = Document.objects.filter(campaign_id__in=cls.campaign_ids(scope), is_archived=False).filter(Q(owner_id__isnull=True) | Q(owner__workspace_id=scope.workspace.pk)).filter(Q(template_version_id__isnull=True) | Q(template_version__template__workspace_id=scope.workspace.pk))
        if scope.personal:
            queryset = queryset.filter(owner_id=scope.own_member_id)
        return apply_filters(queryset, filters or {}, {"member_id": "owner_id", "status": "status"})

    @classmethod
    def require_content_dimensions(cls, scope, filters):
        for key, model in (("platform_id", ContentPlatform), ("format_id", ContentFormat)):
            if filters.get(key) and not model.objects.filter(workspace_id=scope.workspace.pk, pk=filters[key]).exists():
                raise NotFound("Content dimension not found.")

    @classmethod
    def require_performance_dimensions(cls, scope, filters):
        cls.require_content_dimensions(scope, filters)
        if filters.get("content_item_id") and not cls.content(scope).filter(pk=filters["content_item_id"]).exists():
            raise NotFound("Content item not found.")
        if filters.get("utm_version_id"):
            from campaignflow.utm.selectors import UTMSelector
            queryset = UTMSelector.versions(scope.workspace).filter(pk=filters["utm_version_id"], link__campaign_id__in=cls.campaign_ids(scope), link__is_archived=False, is_archived=False)
            if not queryset.exists():
                raise NotFound("UTM link version not found.")

    @classmethod
    def plan_current(cls, queryset):
        runs = OptimizationRun.objects.filter(campaign_id=OuterRef("campaign_id"), feasible=True, applied_at__isnull=False, applied_campaign_revision=OuterRef("campaign__revision"))
        return queryset.annotate(plan_current=Exists(runs))

    @classmethod
    def task_bucket(cls, queryset, scope, bucket):
        if bucket == TaskBucket.ALL:
            return queryset
        queryset = queryset.exclude(status__in=TASK_TERMINAL)
        if bucket == TaskBucket.OVERDUE:
            return queryset.filter(due_at__lt=scope.as_of)
        if bucket == TaskBucket.UPCOMING:
            return queryset.filter(due_at__gte=scope.as_of, due_at__lt=scope.upcoming_end)
        if bucket == TaskBucket.CRITICAL:
            return cls.plan_current(queryset).filter(is_critical=True, plan_current=True)
        if bucket == TaskBucket.UNSCHEDULED:
            return queryset.filter(Q(planned_start__isnull=True) | Q(planned_end__isnull=True) | Q(planned_start__gte=F("planned_end")))
        return queryset

    @staticmethod
    def content_bucket(queryset, scope, bucket):
        if bucket == ContentBucket.ALL:
            return queryset
        if bucket == ContentBucket.PUBLISHED:
            return queryset.filter(status=ContentStatus.PUBLISHED)
        queryset = queryset.exclude(status__in=CONTENT_TERMINAL)
        if bucket == ContentBucket.OVERDUE:
            return queryset.filter(publication_at__lt=scope.as_of)
        if bucket == ContentBucket.UPCOMING:
            return queryset.filter(publication_at__gte=scope.as_of, publication_at__lt=scope.upcoming_end)
        if bucket == ContentBucket.UNSCHEDULED:
            return queryset.filter(publication_at__isnull=True)
        return queryset

    @classmethod
    def approval_requests(cls, scope):
        # Do not use personal ownership here: reviewers can be different from
        # assignees. Parent scope is checked independently of assignments.
        return ApprovalRequestSelector.get_scoped_queryset(workspace_id=scope.workspace.pk).filter(campaign_id__in=cls.campaign_ids(scope)).filter(
            Q(target_type=ApprovalTargetType.CONTENT, content_item__platform__workspace_id=scope.workspace.pk, content_item__content_format__workspace_id=scope.workspace.pk)
            | Q(target_type=ApprovalTargetType.DOCUMENT, document__template_version_id__isnull=True)
            | Q(target_type=ApprovalTargetType.DOCUMENT, document__template_version__template__workspace_id=scope.workspace.pk)
        )

    @classmethod
    def approval_queue(cls, scope, filters=None):
        filters = filters or {}
        member_id = scope.own_member_id if scope.personal else filters.get("member_id")
        stage_type = filters.get("stage_type")
        if scope.personal:
            allowed_stage = ApprovalStageType.CLIENT if DashboardPermission.is_guest(scope.membership) else ApprovalStageType.INTERNAL
            # Asking for the other stage cannot broaden a personal queue.
            if stage_type is not None and stage_type != allowed_stage:
                return ApprovalRequestReviewerSelector.get_scoped_queryset(workspace_id=scope.workspace.pk).none()
            stage_type = allowed_stage
        queryset = ApprovalRequestReviewerSelector.get_pending_queue_queryset(workspace_id=scope.workspace.pk, member_id=member_id, campaign_id=scope.campaign_id, client_id=scope.client_id, target_type=filters.get("target_type"), stage_type=stage_type)
        return queryset.filter(stage__request_id__in=cls.approval_requests(scope).order_by().values("pk"))

    @classmethod
    def task_approvals(cls, scope):
        return TaskApprovalSelector.get_scoped_queryset(workspace=scope.workspace).filter(task__campaign_id__in=cls.campaign_ids(scope))

    @classmethod
    def task_approval_queue(cls, scope, filters=None):
        queryset = cls.task_approvals(scope).filter(status=ApprovalStatus.PENDING, reviewer__user__is_active=True, reviewer__role__in=DashboardPermission.INTERNAL_ROLES).exclude(task__status__in=TASK_TERMINAL).filter(Q(task__assignee_id__isnull=True) | ~Q(reviewer_id=F("task__assignee_id")))
        if scope.personal and DashboardPermission.is_guest(scope.membership):
            return queryset.none()
        member_id = scope.own_member_id if scope.personal else (filters or {}).get("member_id")
        return queryset.filter(reviewer_id=member_id) if member_id is not None else queryset

    @classmethod
    def activity(cls, scope):
        queryset = TaskActivity.objects.filter(task_id__in=cls.tasks(scope).order_by().values("pk"), created_at__gte=scope.period_start, created_at__lt=scope.period_end)
        if scope.personal:
            queryset = queryset.filter(actor_id=scope.membership.user_id)
        return queryset

    @classmethod
    def task_dependencies(cls, scope, queryset=None):
        tasks = (cls.tasks(scope) if queryset is None else queryset).order_by().values("pk")
        return TaskDependency.objects.filter(task_id__in=tasks, depends_on_task__campaign_id=F("task__campaign_id"), depends_on_task__campaign_id__in=cls.campaign_ids(scope))

    @classmethod
    def task_completion_events(cls, queryset):
        return TaskStatusHistory.objects.filter(task_id__in=queryset.order_by().values("pk"), new_status=TaskStatus.COMPLETED)

    @classmethod
    def document_versions(cls, queryset):
        return DocumentVersion.objects.filter(document_id__in=queryset.order_by().values("pk"))

    @classmethod
    def workload_members(cls, scope, filters):
        queryset = WorkspaceCapacitySelector.get_workload_members(workspace=scope.workspace, start_date=scope.date_from, end_date=scope.date_to)
        if scope.personal:
            queryset = queryset.filter(pk=scope.own_member_id)
        if filters.get("member_id"):
            queryset = queryset.filter(pk=filters["member_id"])
        if filters.get("skill"):
            from campaignflow.organization.models import WorkspaceMemberSkill
            queryset = queryset.filter(Exists(WorkspaceMemberSkill.objects.filter(workspace_member_id=OuterRef("pk"), skill__code=filters["skill"])))
        return queryset.order_by("user__email", "id")

    @classmethod
    def workload_tasks(cls, scope, member_ids):
        return cls.tasks(scope).filter(assignee_id__in=member_ids).exclude(status__in=TASK_TERMINAL).filter(
            Q(planned_start__isnull=True) | Q(planned_end__isnull=True) | Q(planned_start__gte=F("planned_end")) | Q(planned_start__lt=scope.period_end, planned_end__gt=scope.period_start)
        ).only("id", "campaign_id", "assignee_id", "estimated_hours", "actual_hours", "planned_start", "planned_end").order_by("id")

    @classmethod
    def workload_task_totals(cls, scope, member_ids):
        return cls.tasks(scope).filter(assignee_id__in=member_ids).order_by().values("assignee_id").annotate(
            task_count=Count("pk"),
            open_tasks=Count("pk", filter=~Q(status__in=TASK_TERMINAL)),
            completed_tasks=Count("pk", filter=Q(status=TaskStatus.COMPLETED)),
            overdue_tasks=Count("pk", filter=~Q(status__in=TASK_TERMINAL) & Q(due_at__lt=scope.as_of)),
            estimated_hours=Sum("estimated_hours"), actual_hours=Sum("actual_hours"),
        )
