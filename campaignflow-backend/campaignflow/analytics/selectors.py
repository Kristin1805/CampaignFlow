from django.db.models import Q, F, Count, Sum, Case, When, Value, DecimalField, DateField
from django.db.models.functions import TruncWeek, TruncMonth
from rest_framework.exceptions import NotFound

from campaignflow.campaigns.models import Campaign
from campaignflow.content.models import ContentItem, ContentPlatform
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.models import Task
from campaignflow.utm.selectors import UTMSelector

from .constants import ZERO, PERFORMANCE_FIELDS
from .enums import RevisionTarget
from .exceptions import FinanceConflict
from .models import FinanceSettings, ExpenseCategory, Expense, MemberHourlyRate, TaskLaborCost, PerformanceRecord, FinanceRevision
from .utils import budget_result, performance_kpis


def one(queryset, *, lock=False, message="Finance resource not found."):
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    obj = queryset.first()
    if obj is None:
        raise NotFound(message)
    return obj


class FinanceSelector:
    @staticmethod
    def settings(workspace, *, required=True):
        obj = FinanceSettings.objects.filter(workspace_id=workspace.pk).first()
        if obj is None and required:
            raise FinanceConflict("Configure the workspace finance currency first.")
        return obj

    @staticmethod
    def campaigns(workspace, *, active=True, campaign_id=None, client_id=None):
        qs = Campaign.objects.filter(workspace_id=workspace.pk).filter(Q(client__isnull=True) | Q(client__workspace_id=workspace.pk))
        if active:
            qs = qs.filter(is_archived=False).filter(Q(client__isnull=True) | Q(client__is_archived=False))
        if campaign_id is not None:
            qs = qs.filter(pk=campaign_id)
        if client_id is not None:
            qs = qs.filter(client_id=client_id)
        return qs

    @classmethod
    def tasks(cls, workspace, *, active=True):
        return Task.objects.filter(campaign__in=cls.campaigns(workspace, active=active).order_by())

    @classmethod
    def content(cls, workspace, *, active=True):
        qs = ContentItem.objects.filter(campaign__in=cls.campaigns(workspace, active=active).order_by(), platform__workspace_id=workspace.pk, content_format__workspace_id=workspace.pk)
        return qs.filter(is_archived=False) if active else qs

    @staticmethod
    def platform(workspace, platform_id):
        return one(ContentPlatform.objects.filter(workspace_id=workspace.pk, pk=platform_id), message="Platform not found.")

    @staticmethod
    def category_queryset(workspace):
        return ExpenseCategory.objects.filter(workspace_id=workspace.pk)

    @classmethod
    def category(cls, workspace, category_id, *, active=False, lock=False):
        qs = cls.category_queryset(workspace).filter(pk=category_id)
        if active:
            qs = qs.filter(is_archived=False)
        return one(qs, lock=lock, message="Expense category not found.")

    @staticmethod
    def member(workspace, member_id):
        return one(WorkspaceMember.objects.filter(workspace_id=workspace.pk, pk=member_id, user__is_active=True).exclude(role=WorkspaceMember.Role.GUEST), message="Active internal member not found.")

    @staticmethod
    def rates(workspace, *, member_id=None):
        qs = MemberHourlyRate.objects.filter(workspace_id=workspace.pk)
        return qs.filter(member_id=member_id) if member_id is not None else qs

    @classmethod
    def effective_rate(cls, workspace, member_id, local_date, currency):
        return cls.rates(workspace, member_id=member_id).filter(currency=currency, effective_from__lte=local_date).order_by("-effective_from", "-revision").first()

    @classmethod
    def scoped(cls, model, workspace, *, active=True):
        return model.objects.filter(workspace_id=workspace.pk, campaign__in=cls.campaigns(workspace, active=active).order_by()).filter(
            Q(client__isnull=True, campaign__client__isnull=True) | Q(client__workspace_id=workspace.pk, campaign__client_id=F("client_id"))
        )

    @classmethod
    def expenses(cls, workspace, *, active=True):
        return cls.scoped(Expense, workspace, active=active).filter(category__workspace_id=workspace.pk).filter(
            Q(task__isnull=True) | Q(task__campaign_id=F("campaign_id"))
        ).filter(Q(content_item__isnull=True) | Q(content_item__campaign_id=F("campaign_id"), content_item__platform__workspace_id=workspace.pk, content_item__content_format__workspace_id=workspace.pk))

    @classmethod
    def labor(cls, workspace, *, active=True):
        return cls.scoped(TaskLaborCost, workspace, active=active).filter(task__campaign_id=F("campaign_id"), rate__workspace_id=workspace.pk, rate__currency=F("currency"), rate__hourly_rate=F("hourly_rate"))

    @classmethod
    def performance(cls, workspace, *, active=True):
        return cls.scoped(PerformanceRecord, workspace, active=active).filter(
            Q(platform__isnull=True) | Q(platform__workspace_id=workspace.pk)
        ).filter(Q(content_item__isnull=True) | Q(content_item__campaign_id=F("campaign_id"), content_item__platform__workspace_id=workspace.pk, content_item__content_format__workspace_id=workspace.pk)).filter(
            Q(utm_version__isnull=True) | Q(utm_version_id__in=UTMSelector.versions(workspace).order_by().values("pk"), utm_version__link__campaign_id=F("campaign_id"))
        )

    @classmethod
    def revisions(cls, workspace, *, target_type, resource_id):
        qs = FinanceRevision.objects.filter(workspace_id=workspace.pk, target_type=target_type, resource_id=resource_id)
        if target_type == RevisionTarget.CATEGORY:
            return qs.filter(campaign__isnull=True, client__isnull=True, resource_id__in=cls.category_queryset(workspace).values("pk"))
        return qs.filter(campaign__in=cls.campaigns(workspace, active=False).order_by()).filter(Q(client__isnull=True, campaign__client__isnull=True) | Q(client__workspace_id=workspace.pk, campaign__client_id=F("client_id")))

    @staticmethod
    def campaign_has_history(workspace_id, campaign_id):
        return (
            FinanceRevision.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()
            or Expense.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()
            or TaskLaborCost.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()
            or PerformanceRecord.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()
        )

    @staticmethod
    def task_has_history(workspace_id, task_id):
        return Expense.objects.filter(workspace_id=workspace_id, task_id=task_id).exists() or TaskLaborCost.objects.filter(workspace_id=workspace_id, task_id=task_id).exists()

    @staticmethod
    def dimensions(qs, filters, fields):
        for field in fields:
            if filters.get(field) is not None:
                qs = qs.filter(**{field: filters[field]})
        return qs

    @classmethod
    def expense_list(cls, workspace, filters, *, active=True):
        qs = cls.expenses(workspace, active=active).filter(is_archived=filters.get("is_archived", False))
        qs = cls.dimensions(qs, filters, ("campaign_id", "client_id", "category_id", "task_id", "content_item_id"))
        if filters.get("search"):
            text = filters["search"]
            qs = qs.filter(Q(title__icontains=text) | Q(external_reference__icontains=text))
        date_field = "planned_on" if filters.get("date_basis") == "planned" else "incurred_on"
        if filters.get("date_from"):
            qs = qs.filter(**{date_field + "__gte": filters["date_from"]})
        if filters.get("date_to"):
            qs = qs.filter(**{date_field + "__lte": filters["date_to"]})
        if filters.get("kind"):
            qs = qs.filter(category__kind=filters["kind"])
        return qs.order_by(filters.get("ordering", "-created_at"), "id")

    @classmethod
    def performance_list(cls, workspace, filters, *, active=True):
        qs = cls.performance(workspace, active=active).filter(is_archived=filters.get("is_archived", False))
        qs = cls.dimensions(qs, filters, ("campaign_id", "client_id", "platform_id", "content_item_id", "utm_version_id", "grain"))
        if filters.get("date_from"):
            qs = qs.filter(date__gte=filters["date_from"])
        if filters.get("date_to"):
            qs = qs.filter(date__lte=filters["date_to"])
        return qs.order_by("-date", "id")

    @classmethod
    def labor_list(cls, workspace, filters, *, active=True):
        qs = cls.labor(workspace, active=active)
        qs = cls.dimensions(qs, filters, ("campaign_id", "client_id", "task_id"))
        if filters.get("member_id"):
            qs = qs.filter(rate__member_id=filters["member_id"])
        return qs.order_by("-updated_at", "id")


class BudgetSelector:
    @staticmethod
    def expense_totals(workspace, currency, campaign_ids):
        qs = FinanceSelector.expenses(workspace).filter(campaign_id__in=campaign_ids, is_archived=False, currency=currency).order_by()
        return {row["campaign_id"]: row for row in qs.values("campaign_id").annotate(planned=Sum("planned_amount"), actual=Sum("actual_amount"))}

    @staticmethod
    def labor_totals(workspace, currency, campaign_ids, *, grouped=True):
        # Aggregate directly from tasks, not a joined expense queryset, so an
        # expense count cannot multiply a labor cost. Treat missing/stale cost
        # snapshots as unpriced rather than zero-cost labor.
        qs = FinanceSelector.tasks(workspace).filter(campaign_id__in=campaign_ids).order_by()
        base = Q(labor_cost__workspace_id=workspace.pk, labor_cost__campaign_id=F("campaign_id"), labor_cost__currency=currency, labor_cost__rate__workspace_id=workspace.pk, labor_cost__rate__currency=currency, labor_cost__rate__hourly_rate=F("labor_cost__hourly_rate")) & (Q(labor_cost__client__isnull=True, campaign__client__isnull=True) | Q(labor_cost__client_id=F("campaign__client_id"), labor_cost__client__workspace_id=workspace.pk))
        estimated_valid = base & Q(labor_cost__estimated_hours=F("estimated_hours"))
        actual_valid = base & Q(labor_cost__actual_hours=F("actual_hours"))
        aggregates = dict(
            estimated=Sum("labor_cost__estimated_cost", filter=estimated_valid),
            actual=Sum("labor_cost__actual_cost", filter=actual_valid),
            unpriced_estimated=Sum(Case(When(estimated_valid, then=Value(ZERO)), default=F("estimated_hours"), output_field=DecimalField(max_digits=30, decimal_places=2))),
            unpriced_actual=Sum(Case(When(actual_valid, then=Value(ZERO)), default=F("actual_hours"), output_field=DecimalField(max_digits=30, decimal_places=2))),
        )
        if not grouped:
            return qs.aggregate(**aggregates)
        return {row["campaign_id"]: row for row in qs.values("campaign_id").annotate(**aggregates)}

    @classmethod
    def summarize(cls, workspace, currency, campaign_rows):
        if not campaign_rows:
            return []
        ids = [row["pk"] for row in campaign_rows]
        expenses, labor = cls.expense_totals(workspace, currency, ids), cls.labor_totals(workspace, currency, ids)
        result = []
        for row in campaign_rows:
            exp, costs = expenses.get(row["pk"], {}), labor.get(row["pk"], {})
            result.append({
                "campaign_id": row["pk"], "campaign_name": row["name"], "client_id": row["client_id"], "currency": currency,
                **budget_result(budget=row["budget_total"], planned_expenses=exp.get("planned") or ZERO, actual_expenses=exp.get("actual") or ZERO, estimated_labor=costs.get("estimated") or ZERO, actual_labor=costs.get("actual") or ZERO, unpriced_estimated_hours=costs.get("unpriced_estimated") or ZERO, unpriced_actual_hours=costs.get("unpriced_actual") or ZERO),
            })
        return result

    @staticmethod
    def category_breakdown(workspace, currency, campaign_id):
        return list(FinanceSelector.expenses(workspace).filter(campaign_id=campaign_id, currency=currency, is_archived=False).order_by().values("category_id", "category__name", "category__kind").annotate(planned_amount=Sum("planned_amount"), actual_amount=Sum("actual_amount")).order_by("category__name", "category_id"))


class PerformanceSelector:
    @staticmethod
    def aggregates():
        values = {"record_count": Count("pk")}
        for field in PERFORMANCE_FIELDS:
            values[field + "_sum"] = Sum(field)
            values[field + "_count"] = Count(field)
        return values

    @staticmethod
    def summarize_row(row):
        count = row["record_count"]
        metrics, coverage = {}, {}
        for field in PERFORMANCE_FIELDS:
            present = row[field + "_count"]
            coverage[field] = present
            metrics[field] = row[field + "_sum"] if count and present == count else None
            if field in ("impressions", "reach", "clicks", "engagements", "conversions") and metrics[field] is not None:
                metrics[field] = int(metrics[field])
        # Reach is not a deduplicated audience across days or dimensions.
        reach = metrics.pop("reach")
        return {"record_count": count, **metrics, "reported_reach_sum": reach, "coverage": coverage, **performance_kpis(metrics)}

    @classmethod
    def summary(cls, workspace, currency, filters):
        qs = FinanceSelector.performance_list(workspace, {**filters, "is_archived": False}).filter(currency=currency).order_by()
        aggregate = cls.aggregates()
        totals = cls.summarize_row(qs.aggregate(**aggregate))
        grouping = filters.get("grouping", "day")
        if grouping == "week":
            qs = qs.annotate(period=TruncWeek("date", output_field=DateField()))
        elif grouping == "month":
            qs = qs.annotate(period=TruncMonth("date", output_field=DateField()))
        else:
            qs = qs.annotate(period=F("date"))
        series = [{"period": row["period"], **cls.summarize_row(row)} for row in qs.values("period").annotate(**aggregate).order_by("period")]
        return {"currency": currency, "grain": filters["grain"], "date_from": filters["date_from"], "date_to": filters["date_to"], "grouping": grouping, "totals": totals, "series": series}
