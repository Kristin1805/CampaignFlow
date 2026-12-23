from django.urls import path
from . import apis as A

PREFIX = "workspaces/<uuid:workspace_id>/analytics/"
urlpatterns = [
    path(PREFIX + "settings/", A.FinanceSettingsApi.as_view(), name="finance-settings"),
    path(PREFIX + "budgets/overview/", A.BudgetOverviewApi.as_view(), name="finance-budget-overview"),
    path(PREFIX + "budgets/", A.BudgetListApi.as_view(), name="finance-budgets"),
    path(PREFIX + "budgets/<uuid:campaign_id>/", A.BudgetDetailApi.as_view(), name="finance-budget-detail"),
    path(PREFIX + "categories/", A.CategoryListApi.as_view(), name="finance-categories"),
    path(PREFIX + "categories/<uuid:resource_id>/", A.CategoryDetailApi.as_view(), name="finance-category-detail"),
    path(PREFIX + "categories/<uuid:resource_id>/archive/", A.CategoryArchiveApi.as_view(), name="finance-category-archive"),
    path(PREFIX + "categories/<uuid:resource_id>/restore/", A.CategoryArchiveApi.as_view(archived=False), name="finance-category-restore"),
    path(PREFIX + "expenses/summary/", A.ExpenseSummaryApi.as_view(), name="finance-expense-summary"),
    path(PREFIX + "expenses/", A.ExpenseListApi.as_view(), name="finance-expenses"),
    path(PREFIX + "expenses/<uuid:resource_id>/", A.ExpenseDetailApi.as_view(), name="finance-expense-detail"),
    path(PREFIX + "expenses/<uuid:resource_id>/archive/", A.ExpenseArchiveApi.as_view(), name="finance-expense-archive"),
    path(PREFIX + "expenses/<uuid:resource_id>/restore/", A.ExpenseArchiveApi.as_view(archived=False), name="finance-expense-restore"),
    path(PREFIX + "hourly-rates/", A.RateListApi.as_view(), name="finance-rates"),
    path(PREFIX + "task-costs/", A.LaborListApi.as_view(), name="finance-task-costs"),
    path(PREFIX + "task-costs/<uuid:resource_id>/", A.LaborDetailApi.as_view(), name="finance-task-cost-detail"),
    path(PREFIX + "performance/", A.PerformanceListApi.as_view(), name="finance-performance"),
    path(PREFIX + "performance/summary/", A.PerformanceSummaryApi.as_view(), name="finance-performance-summary"),
    path(PREFIX + "performance/<uuid:resource_id>/", A.PerformanceDetailApi.as_view(), name="finance-performance-detail"),
    path(PREFIX + "performance/<uuid:resource_id>/archive/", A.PerformanceArchiveApi.as_view(), name="finance-performance-archive"),
    path(PREFIX + "performance/<uuid:resource_id>/restore/", A.PerformanceArchiveApi.as_view(archived=False), name="finance-performance-restore"),
    path(PREFIX + "history/<str:target_type>/<uuid:resource_id>/", A.FinanceHistoryApi.as_view(), name="finance-history"),
]
