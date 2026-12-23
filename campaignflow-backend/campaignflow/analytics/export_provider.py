from rest_framework.exceptions import ValidationError

from campaignflow.exports.columns import col
from campaignflow.exports.constants import MAX_COLUMNS, record_limit
from campaignflow.exports.exceptions import ExportLimitExceeded
from campaignflow.exports.providers.base import PreparedSheet

from .constants import PERFORMANCE_FIELDS
from .permissions import FinancePermission
from .selectors import FinanceSelector as S
from .services import BudgetService
from .utils import performance_kpis

ANALYTICS_EXPORT_TYPES = ("budgets", "expenses", "task_costs", "performance")
KPI_COLUMNS = ("ctr_percent", "conversion_rate_percent", "engagement_rate_percent", "cpc", "cpm", "cpa", "roas", "roi_percent")
BUDGET_COLUMNS = ("campaign_id", "campaign_name", "client_id", "currency", "budget_revision", "budget_total", "planned_expenses", "actual_expenses", "estimated_labor_cost_known", "actual_labor_cost_known", "unpriced_estimated_hours", "unpriced_actual_hours", "planned_cost_known", "actual_cost_known", "planned_cost_complete", "actual_cost_complete", "planned_total_cost", "actual_total_cost", "remaining_budget", "budget_utilization_percent", "known_budget_utilization_percent", "budget_overrun", "planned_overrun")


def columns(fields):
    return tuple(col(key, key.replace("_", " ").capitalize()) for key in fields)


COLUMNS = {
    "budgets": columns(BUDGET_COLUMNS),
    "expenses": (col("record_id", "Expense ID", "pk"), col("campaign", "Campaign", "campaign__name"), col("category", "Category", "category__name"), *columns(("campaign_id", "client_id", "task_id", "content_item_id", "title", "external_reference", "description", "currency", "planned_amount", "planned_on", "actual_amount", "incurred_on", "revision"))),
    "task_costs": (col("record_id", "Cost ID", "pk"), col("task", "Task", "task__title"), col("pinned_member_id", "Pinned member ID", "rate__member_id"), *columns(("campaign_id", "client_id", "task_id", "currency", "hourly_rate", "estimated_hours", "actual_hours", "estimated_cost", "actual_cost", "is_current", "baseline_confirmed", "revision"))),
    "performance": (col("record_id", "Performance ID", "pk"), *columns(("campaign_id", "client_id", "grain", "date", "platform_id", "content_item_id", "utm_version_id", "currency", *PERFORMANCE_FIELDS, *KPI_COLUMNS, "revision"))),
}


class AnalyticsExportProvider:
    table = None

    def __init__(self, *, workspace, membership, spec, campaign_id=None, client_id=None):
        FinancePermission.require_access(workspace_id=workspace.pk, user=membership.user)
        self.workspace, self.spec, self.campaign_id, self.client_id = workspace, spec, campaign_id, client_id
        self.export_type = spec["export_type"]

    def available_columns(self):
        return COLUMNS[self.export_type]

    def selected_columns(self):
        choices = {column.key: column for column in self.available_columns()}
        requested = self.spec.get("columns", list(choices))
        if not requested or len(requested) > MAX_COLUMNS or len(set(requested)) != len(requested) or set(requested) - set(choices):
            raise ValidationError({"columns": "Unknown or duplicate analytics columns."})
        return tuple(choices[key] for key in requested)

    def prepare(self):
        self.finance = S.settings(self.workspace)
        filters = dict(self.spec.get("filters", {}))
        for key, value in (("campaign_id", self.campaign_id), ("client_id", self.client_id)):
            if value is not None:
                if key in filters and filters[key] != value:
                    raise ValidationError({"filters": "Filter conflicts with export scope."})
                filters[key] = value
        kind = self.export_type
        selected = self.selected_columns()
        paths = {column.path for column in selected}
        if kind == "budgets":
            qs = BudgetService.queryset(self.workspace, filters)
        else:
            source = {"expenses": S.expense_list, "task_costs": S.labor_list, "performance": S.performance_list}[kind]
            qs = source(self.workspace, filters).filter(currency=self.finance.currency)
            paths.update(("pk", "campaign_id", "client_id"))
            if kind == "performance":
                paths -= set(KPI_COLUMNS)
                paths.update(PERFORMANCE_FIELDS)
            if kind == "task_costs":
                paths.discard("is_current")
                paths.update(("estimated_hours", "actual_hours", "task__estimated_hours", "task__actual_hours"))
            qs = qs.values(*sorted(paths))
        if "selected_ids" in self.spec:
            ids = self.spec["selected_ids"]
            qs = qs.filter(pk__in=ids)
            if qs.count() != len(ids):
                raise ValidationError({"selected_ids": "Some selected finance records are unavailable in this scope."})
        count = qs.count()
        if count > record_limit():
            raise ExportLimitExceeded()
        return PreparedSheet(name=self.spec.get("name", kind.replace("_", " ").title()), columns=selected, queryset=qs, count=count, provider=self)

    def scope(self, row):
        campaign = row["pk"] if self.export_type == "budgets" else row["campaign_id"]
        return str(campaign), str(row["client_id"]) if row["client_id"] is not None else None

    def prepare_batch(self, rows, columns):
        if self.export_type == "budgets":
            summaries = BudgetService.summarize(self.workspace, self.finance, rows)
            for row, summary in zip(rows, summaries):
                row.update(summary)
        elif self.export_type == "performance":
            for row in rows:
                row.update(performance_kpis(row))
        elif self.export_type == "task_costs":
            for row in rows:
                row["is_current"] = row["estimated_hours"] == row["task__estimated_hours"] and row["actual_hours"] == row["task__actual_hours"]
