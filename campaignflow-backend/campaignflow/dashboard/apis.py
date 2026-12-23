from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from campaignflow.core.apis import PrivateApi
from campaignflow.analytics.utils import json_safe

from . import serializers as I
from .cache import cached_summary
from .pagination import DashboardPagination
from .permissions import DashboardPermission
from .scope import DashboardScope
from .selectors import DashboardSelector as S
from .services import DashboardService as D, TASK_FIELDS, CONTENT_FIELDS, DOCUMENT_FIELDS, QUEUE_FIELDS, TASK_QUEUE_FIELDS, ACTIVITY_FIELDS
from .workload import DashboardWorkloadService as W


class DashboardBaseApi(PrivateApi):
    query_serializer = I.ScopeSerializer
    personal = False
    internal_only = False
    workload = False

    def context(self, request, workspace_id, **path_scope):
        data = {}
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            data[key] = values[0]
        serializer = self.query_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        filters = dict(serializer.validated_data)
        filters.pop("page", None)
        filters.pop("page_size", None)
        scope = DashboardScope.resolve(workspace_id=workspace_id, user=request.user, filters=filters, personal=self.personal, workload=self.workload, **path_scope)
        if self.internal_only:
            DashboardPermission.require_internal(scope.membership)
        return scope, filters

    def summary(self, scope, section, filters, compute):
        return Response(cached_summary(scope, section, filters, lambda: json_safe({"meta": D.metadata(scope), section: compute()})))

    def paginate(self, request, scope, queryset, transform=None):
        paginator = DashboardPagination()
        rows = list(paginator.paginate_queryset(queryset, request, view=self))
        result = paginator.get_paginated_response(json_safe(transform(rows) if transform else rows))
        result.data["meta"] = json_safe(D.metadata(scope))
        return result

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class DashboardOverviewApi(DashboardBaseApi):
    query_serializer = I.OverviewQuerySerializer

    def get(self, request, workspace_id, **kwargs):
        scope, filters = self.context(request, workspace_id, **kwargs)
        return Response(cached_summary(scope, "overview", filters, lambda: json_safe(D.overview(scope))))


class DashboardPersonalApi(DashboardOverviewApi):
    personal = True


class DashboardCampaignListApi(DashboardBaseApi):
    query_serializer = I.CampaignListQuerySerializer

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        queryset = S.scoped_campaigns(scope)
        if filters.get("status"):
            queryset = queryset.filter(status=filters["status"])
        if filters.get("search"):
            queryset = queryset.filter(name__icontains=filters["search"])
        fields = ("id", "client_id", "name", "status", "starts_on", "ends_on", "launch_at", "revision")
        return self.paginate(request, scope, queryset.order_by("name", "id").values(*fields), lambda rows: D.campaign_rows(scope, rows))


class DashboardTaskSummaryApi(DashboardBaseApi):
    query_serializer = I.TaskSummaryQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        return self.summary(scope, "tasks", filters, lambda: D.tasks(scope, filters))


class DashboardTaskListApi(DashboardBaseApi):
    query_serializer = I.TaskListQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        queryset = S.task_bucket(S.tasks(scope, filters), scope, filters["bucket"])
        if filters.get("date_basis"):
            field = filters["date_basis"]
            queryset = queryset.filter(**{field + "__gte": scope.period_start, field + "__lt": scope.period_end})
        queryset = S.plan_current(queryset).order_by("due_at", "id")
        return self.paginate(request, scope, queryset.values(*TASK_FIELDS, "plan_current"))


class DashboardContentSummaryApi(DashboardBaseApi):
    query_serializer = I.ContentSummaryQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        S.require_content_dimensions(scope, filters)
        return self.summary(scope, "content", filters, lambda: D.content(scope, filters))


class DashboardContentListApi(DashboardBaseApi):
    query_serializer = I.ContentListQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        S.require_content_dimensions(scope, filters)
        queryset = S.content_bucket(S.content(scope, filters), scope, filters["bucket"])
        if filters.get("date_basis"):
            field = filters["date_basis"]
            queryset = queryset.filter(**{field + "__gte": scope.period_start, field + "__lt": scope.period_end})
        return self.paginate(request, scope, queryset.order_by("publication_at", "id").values(*CONTENT_FIELDS))


class DashboardDocumentSummaryApi(DashboardBaseApi):
    query_serializer = I.DocumentSummaryQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        return self.summary(scope, "documents", filters, lambda: D.documents(scope, filters))


class DashboardDocumentListApi(DashboardBaseApi):
    query_serializer = I.DocumentListQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        queryset = S.documents(scope, filters)
        if filters["recent_only"]:
            queryset = queryset.filter(updated_at__gte=scope.period_start, updated_at__lt=scope.period_end)
        return self.paginate(request, scope, queryset.order_by("-updated_at", "-id").values(*DOCUMENT_FIELDS))


class DashboardApprovalSummaryApi(DashboardBaseApi):
    query_serializer = I.DateScopeSerializer

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        # Review eligibility changes (e.g. revoked access) must be live.
        return Response(json_safe({"meta": D.metadata(scope), "approvals": D.approvals(scope)}))


class DashboardApprovalQueueApi(DashboardBaseApi):
    query_serializer = I.QueueQuerySerializer

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        queryset = S.approval_queue(scope, filters).order_by("activated_at", "id").values(*QUEUE_FIELDS)
        return self.paginate(request, scope, queryset, lambda rows: [D.queue_row(row) for row in rows])


class DashboardTaskApprovalQueueApi(DashboardBaseApi):
    query_serializer = I.TaskQueueQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        queryset = S.task_approval_queue(scope, filters).order_by("created_at", "id").values(*TASK_QUEUE_FIELDS)
        return self.paginate(request, scope, queryset, lambda rows: [D.task_queue_row(row) for row in rows])


class DashboardActivityApi(DashboardBaseApi):
    query_serializer = I.ActivityQuerySerializer
    internal_only = True

    def get(self, request, workspace_id):
        scope, _ = self.context(request, workspace_id)
        return self.paginate(request, scope, S.activity(scope).order_by("-created_at", "-id").values(*ACTIVITY_FIELDS))


class DashboardFinanceApi(DashboardBaseApi):
    query_serializer = I.DateScopeSerializer

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        return self.summary(scope, "finance", filters, lambda: D.finance(scope, include_expenses=True))


class DashboardPerformanceApi(DashboardBaseApi):
    query_serializer = I.PerformanceQuerySerializer

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        if scope.date_to > scope.today:
            raise ValidationError({"date_to": "Observed performance cannot include future dates."})
        S.require_performance_dimensions(scope, filters)
        return self.summary(scope, "performance", filters, lambda: D.performance(scope, filters, strict=True))


class DashboardWorkloadApi(DashboardBaseApi):
    query_serializer = I.WorkloadQuerySerializer
    internal_only = True
    workload = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        paginator = DashboardPagination()
        members = list(paginator.paginate_queryset(W.members(scope, filters), request, view=self))
        rows = W.member_rows(scope, members)
        response = paginator.get_paginated_response(json_safe(rows))
        response.data["meta"] = json_safe({**D.metadata(scope), "date_scope": "workload_allocation_period", "hours_totals_scope": "all_time_within_campaign_filter"})
        response.data["page_summary"] = json_safe(W.summarize(rows))
        return response


class DashboardWorkloadSummaryApi(DashboardBaseApi):
    query_serializer = I.WorkloadSummaryQuerySerializer
    internal_only = True
    workload = True

    def get(self, request, workspace_id):
        scope, filters = self.context(request, workspace_id)
        # Keep workload data live as membership/availability changes.
        return Response(json_safe({"meta": {**D.metadata(scope), "date_scope": "workload_allocation_period", "hours_totals_scope": "all_time_within_campaign_filter"}, "workload": W.summary(scope, filters)}))
