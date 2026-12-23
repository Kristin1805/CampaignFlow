from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from . import serializers as S
from .enums import RevisionTarget
from .pagination import FinancePagination
from .selectors import FinanceSelector as Q, one
from .services import read_context, FinanceSettingsService, BudgetService, CategoryService, ExpenseService, RateService, LaborService, PerformanceService
from .utils import json_safe


class FinanceBaseApi(PrivateApi):
    parser_classes = [JSONParser]

    @staticmethod
    def input(request, serializer):
        obj = serializer(data=request.data)
        obj.is_valid(raise_exception=True)
        return dict(obj.validated_data)

    @staticmethod
    def filters(request, serializer):
        data = {}
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            data[key] = values[0]
        obj = serializer(data=data)
        obj.is_valid(raise_exception=True)
        data = dict(obj.validated_data)
        data.pop("page", None)
        data.pop("page_size", None)
        return data

    def page(self, request, queryset, serializer=None, transform=None):
        paginator = FinancePagination()
        rows = paginator.paginate_queryset(queryset, request, view=self)
        data = serializer(rows, many=True).data if serializer else json_safe(transform(rows))
        return paginator.get_paginated_response(data)

    @staticmethod
    def output(obj, serializer, created=False):
        return Response(serializer(obj).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @staticmethod
    def context(request, workspace_id, required=True):
        return read_context(workspace_id, request.user, require_settings=required)

    @staticmethod
    def actor(request, workspace_id):
        return {"workspace_id": workspace_id, "user": request.user}


class FinanceSettingsApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        _, finance = self.context(request, workspace_id, required=False)
        return Response({"configured": finance is not None, "settings": S.SettingsOutputSerializer(finance).data if finance else None})

    def post(self, request, workspace_id):
        obj, created = FinanceSettingsService.configure(**self.actor(request, workspace_id), **self.input(request, S.ConfigureFinanceSerializer))
        return self.output(obj, S.SettingsOutputSerializer, created)


class BudgetListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.BudgetListSerializer)
        return self.page(request, BudgetService.queryset(workspace, filters), transform=lambda rows: BudgetService.summarize(workspace, finance, rows))


class BudgetDetailApi(FinanceBaseApi):
    def get(self, request, workspace_id, campaign_id):
        workspace, finance = self.context(request, workspace_id)
        return Response(json_safe(BudgetService.detail(workspace=workspace, finance=finance, campaign_id=campaign_id)))

    def patch(self, request, workspace_id, campaign_id):
        return Response(json_safe(BudgetService.update(**self.actor(request, workspace_id), campaign_id=campaign_id, **self.input(request, S.BudgetUpdateSerializer))))


class CategoryListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, _ = self.context(request, workspace_id)
        filters = self.filters(request, S.CategoryListSerializer)
        qs = Q.category_queryset(workspace).filter(is_archived=filters["is_archived"])
        if filters.get("search"):
            qs = qs.filter(name__icontains=filters["search"])
        return self.page(request, qs.order_by("name", "id"), S.CategoryOutputSerializer)

    def post(self, request, workspace_id):
        obj = CategoryService.create(**self.actor(request, workspace_id), data=self.input(request, S.CategoryCreateSerializer))
        return self.output(obj, S.CategoryOutputSerializer, True)


class CategoryDetailApi(FinanceBaseApi):
    def get(self, request, workspace_id, resource_id):
        workspace, _ = self.context(request, workspace_id)
        return self.output(Q.category(workspace, resource_id), S.CategoryOutputSerializer)

    def patch(self, request, workspace_id, resource_id):
        obj = CategoryService.update(**self.actor(request, workspace_id), category_id=resource_id, **self.input(request, S.CategoryUpdateSerializer))
        return self.output(obj, S.CategoryOutputSerializer)


class ArchiveApi(FinanceBaseApi):
    service = None
    serializer = None
    id_field = None
    archived = True

    def post(self, request, workspace_id, resource_id):
        obj = self.service.archive(**self.actor(request, workspace_id), **{self.id_field: resource_id}, archived=self.archived, **self.input(request, S.ArchiveSerializer))
        return self.output(obj, self.serializer)


class CategoryArchiveApi(ArchiveApi):
    service, serializer, id_field = CategoryService, S.CategoryOutputSerializer, "category_id"


class ExpenseListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.ExpenseListSerializer)
        return self.page(request, Q.expense_list(workspace, filters, active=False).filter(currency=finance.currency), S.ExpenseOutputSerializer)

    def post(self, request, workspace_id):
        obj, created = ExpenseService.create(**self.actor(request, workspace_id), data=self.input(request, S.ExpenseCreateSerializer))
        return self.output(obj, S.ExpenseOutputSerializer, created)


class ExpenseDetailApi(FinanceBaseApi):
    def get(self, request, workspace_id, resource_id):
        workspace, finance = self.context(request, workspace_id)
        return self.output(one(Q.expenses(workspace, active=False).filter(pk=resource_id, currency=finance.currency)), S.ExpenseOutputSerializer)

    def patch(self, request, workspace_id, resource_id):
        obj = ExpenseService.update(**self.actor(request, workspace_id), expense_id=resource_id, data=self.input(request, S.ExpenseUpdateSerializer))
        return self.output(obj, S.ExpenseOutputSerializer)


class ExpenseArchiveApi(ArchiveApi):
    service, serializer, id_field = ExpenseService, S.ExpenseOutputSerializer, "expense_id"


class RateListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.RateListSerializer)
        return self.page(request, Q.rates(workspace, **filters).filter(currency=finance.currency).order_by("-effective_from", "-revision", "id"), S.RateOutputSerializer)

    def post(self, request, workspace_id):
        obj, created = RateService.create(**self.actor(request, workspace_id), **self.input(request, S.HourlyRateInputSerializer))
        return self.output(obj, S.RateOutputSerializer, created)


class LaborListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.LaborListSerializer)
        qs = Q.labor_list(workspace, filters, active=False).filter(currency=finance.currency).select_related("task", "rate")
        return self.page(request, qs, S.LaborOutputSerializer)

    def post(self, request, workspace_id):
        obj = LaborService.capture(**self.actor(request, workspace_id), **self.input(request, S.CaptureLaborSerializer))
        return self.output(obj, S.LaborOutputSerializer)


class LaborDetailApi(FinanceBaseApi):
    def get(self, request, workspace_id, resource_id):
        workspace, finance = self.context(request, workspace_id)
        obj = one(Q.labor(workspace, active=False).filter(pk=resource_id, currency=finance.currency).select_related("task", "rate"))
        return self.output(obj, S.LaborOutputSerializer)


class PerformanceListApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.PerformanceListSerializer)
        return self.page(request, Q.performance_list(workspace, filters, active=False).filter(currency=finance.currency), S.PerformanceOutputSerializer)

    def post(self, request, workspace_id):
        obj = PerformanceService.create(**self.actor(request, workspace_id), data=self.input(request, S.PerformanceCreateSerializer))
        return self.output(obj, S.PerformanceOutputSerializer, True)


class PerformanceDetailApi(FinanceBaseApi):
    def get(self, request, workspace_id, resource_id):
        workspace, finance = self.context(request, workspace_id)
        return self.output(one(Q.performance(workspace, active=False).filter(pk=resource_id, currency=finance.currency)), S.PerformanceOutputSerializer)

    def patch(self, request, workspace_id, resource_id):
        obj = PerformanceService.update(**self.actor(request, workspace_id), record_id=resource_id, data=self.input(request, S.PerformanceUpdateSerializer))
        return self.output(obj, S.PerformanceOutputSerializer)


class PerformanceArchiveApi(ArchiveApi):
    service, serializer, id_field = PerformanceService, S.PerformanceOutputSerializer, "record_id"


class PerformanceSummaryApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        workspace, finance = self.context(request, workspace_id)
        filters = self.filters(request, S.PerformanceSummarySerializer)
        return Response(json_safe(PerformanceService.summary(workspace=workspace, finance=finance, filters=filters)))


class FinanceHistoryApi(FinanceBaseApi):
    def get(self, request, workspace_id, target_type, resource_id):
        workspace, _ = self.context(request, workspace_id)
        self.filters(request, S.PageQuerySerializer)
        sources = {
            RevisionTarget.BUDGET: Q.campaigns,
            RevisionTarget.CATEGORY: Q.category_queryset,
            RevisionTarget.EXPENSE: Q.expenses,
            RevisionTarget.LABOR: Q.labor,
            RevisionTarget.PERFORMANCE: Q.performance,
        }
        source = sources.get(target_type)
        if source is None:
            raise NotFound("History target not found.")
        qs = source(workspace) if target_type == RevisionTarget.CATEGORY else source(workspace, active=False)
        if not qs.filter(pk=resource_id).exists():
            raise NotFound("Finance resource not found.")
        return self.page(request, Q.revisions(workspace, target_type=target_type, resource_id=resource_id).order_by("-revision"), S.FinanceRevisionOutputSerializer)


class BudgetOverviewApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        from .services import FinanceDashboardService
        workspace, finance = self.context(request, workspace_id)
        return Response(json_safe(FinanceDashboardService.budget_overview(workspace=workspace, finance=finance, filters=self.filters(request, S.BudgetListSerializer))))


class ExpenseSummaryApi(FinanceBaseApi):
    def get(self, request, workspace_id):
        from .services import FinanceDashboardService
        workspace, finance = self.context(request, workspace_id)
        return Response(json_safe(FinanceDashboardService.expense_overview(workspace=workspace, finance=finance, filters=self.filters(request, S.ExpenseSummarySerializer))))
