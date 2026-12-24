from datetime import timedelta
from zoneinfo import ZoneInfo

import structlog
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.campaigns.services import CampaignService
from campaignflow.content.services import lock_content_campaigns
from campaignflow.organization.selectors import WorkspaceSelector
from campaignflow.utm.selectors import UTMSelector

from .constants import DEFAULT_EXPENSE_CATEGORIES, PERFORMANCE_FIELDS, ZERO, MAX_REPORT_DAYS
from .enums import ExpenseKind, PerformanceGrain, RevisionAction as A, RevisionTarget as T
from .exceptions import FinanceConflict
from .models import FinanceSettings, ExpenseCategory, Expense, MemberHourlyRate, TaskLaborCost, PerformanceRecord, FinanceRevision
from .permissions import FinancePermission
from .selectors import FinanceSelector as S, BudgetSelector, PerformanceSelector, one
from .utils import fingerprint, json_safe, labor_cost
from ..core.performance.monitoring import monitor_operation

logger = structlog.get_logger(__name__)
EXPENSE_FIELDS = frozenset({"category_id", "task_id", "content_item_id", "external_reference", "title", "description", "planned_amount", "actual_amount", "planned_on", "incurred_on"})
EXPENSE_SNAPSHOT = tuple(sorted(EXPENSE_FIELDS)) + ("currency", "is_archived", "archived_at")
PERFORMANCE_SNAPSHOT = PERFORMANCE_FIELDS + ("grain", "date", "currency", "platform_id", "content_item_id", "utm_version_id", "dimension_key", "is_archived", "archived_at")
LABOR_SNAPSHOT = ("task_id", "rate_id", "currency", "hourly_rate", "assignee_id_snapshot", "estimated_hours", "actual_hours", "estimated_cost", "actual_cost", "baseline_confirmed")
CATEGORY_SNAPSHOT = ("code", "name", "kind", "is_archived", "archived_at")


def local_today(workspace):
    return timezone.localdate(timezone=ZoneInfo(workspace.timezone))


def require_fields(data, allowed):
    if not isinstance(data, dict):
        raise ValidationError("Expected an object.")
    unknown = set(data) - allowed
    if unknown:
        raise ValidationError({"fields": "Unsupported fields: " + ", ".join(sorted(unknown))})


def validate_model(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc


def lock_finance_workspace(workspace_id):
    """First lock for finance and approval-aware task mutations."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Finance mutations require an atomic transaction.")
    obj = WorkspaceSelector.get_for_update(workspace_id=workspace_id)
    if obj is None:
        raise NotFound("Workspace not found.")
    return obj


def mutation_context(workspace_id, user, *, admin=False, require_settings=True):
    permission = FinancePermission.require_admin if admin else FinancePermission.require_access
    permission(workspace_id=workspace_id, user=user)
    workspace = lock_finance_workspace(workspace_id)
    permission(workspace_id=workspace_id, user=user)
    return workspace, S.settings(workspace, required=require_settings)


def read_context(workspace_id, user, *, require_settings=True):
    membership = FinancePermission.require_access(workspace_id=workspace_id, user=user)
    return membership.workspace, S.settings(membership.workspace, required=require_settings)


def check_revision(obj, expected_revision):
    if obj.revision != expected_revision:
        raise FinanceConflict("The resource revision changed. Refresh and retry.")


def lock_campaign(workspace, campaign_id, *, active=True):
    lock_content_campaigns(workspace=workspace, campaign_ids=[campaign_id])
    return one(S.campaigns(workspace, active=active).filter(pk=campaign_id).select_related("client"), lock=True, message="Campaign not found.")


def lock_task(workspace, task_id, *, active=True):
    reference = one(S.tasks(workspace, active=active).filter(pk=task_id).values("campaign_id"), message="Task not found.")
    campaign = lock_campaign(workspace, reference["campaign_id"], active=active)
    task = one(S.tasks(workspace, active=active).filter(pk=task_id, campaign_id=campaign.pk), lock=True, message="Task not found.")
    task.campaign = campaign
    return task


def emit(event, obj, *, target_type, fields, user, action):
    campaign_id, client_id = getattr(obj, "campaign_id", None), getattr(obj, "client_id", None)
    if event:
        FinanceRevision.objects.create(workspace_id=obj.workspace_id, campaign_id=campaign_id, client_id=client_id, target_type=target_type, resource_id=obj.pk, revision=obj.revision, action=action, payload=json_safe({key: getattr(obj, key) for key in fields}), created_by=user)
    workspace_id, resource_id, revision = str(obj.workspace_id), str(obj.pk), obj.revision
    transaction.on_commit(lambda: logger.info("finance_revision_recorded", workspace_id=workspace_id, resource_id=resource_id, target_type=target_type, revision=revision, action=action), robust=True)


def persist_change(obj, *, data, user, fields, target_type):
    changed = [key for key, value in data.items() if getattr(obj, key) != value]
    if not changed:
        return obj
    for key in changed:
        setattr(obj, key, data[key])
    obj.revision += 1
    obj.updated_by = user
    validate_model(obj)
    obj.save(update_fields=[*changed, "revision", "updated_by", "updated_at"])
    emit(True, obj, target_type=target_type, fields=fields, user=user, action=A.UPDATED)
    return obj


def set_archive(obj, *, archived, user, fields, target_type):
    if obj.is_archived == archived:
        return obj
    obj.is_archived, obj.archived_at = archived, timezone.now() if archived else None
    obj.revision += 1
    obj.updated_by = user
    obj.save(update_fields=["is_archived", "archived_at", "revision", "updated_by", "updated_at"])
    emit(True, obj, target_type=target_type, fields=fields, user=user, action=A.ARCHIVED if archived else A.RESTORED)
    return obj


class FinanceSettingsService:
    @staticmethod
    @transaction.atomic
    def configure(*, workspace_id, user, currency, confirm_existing_budgets=False):
        workspace, existing = mutation_context(workspace_id, user, admin=True, require_settings=False)
        if existing is not None:
            if existing.currency != currency:
                raise FinanceConflict("The workspace currency is immutable. No automatic currency conversion is supported.")
            return existing, False
        budgets = S.campaigns(workspace, active=False).filter(budget_total__isnull=False).order_by("pk")
        if budgets.exists() and not confirm_existing_budgets:
            raise ValidationError({"confirm_existing_budgets": "Confirm that all existing campaign budget amounts are expressed in the selected workspace currency."})
        obj = FinanceSettings(workspace=workspace, currency=currency, created_by=user)
        validate_model(obj)
        obj.save()
        categories = [ExpenseCategory(workspace=workspace, code=code, name=name, kind=kind, created_by=user, updated_by=user) for code, name, kind in DEFAULT_EXPENSE_CATEGORIES]
        ExpenseCategory.objects.bulk_create(categories)
        FinanceRevision.objects.bulk_create([FinanceRevision(workspace=workspace, target_type=T.CATEGORY, resource_id=category.pk, revision=1, action=A.CREATED, payload=json_safe({key: getattr(category, key) for key in CATEGORY_SNAPSHOT}), created_by=user) for category in categories])
        # Snapshot existing budgets in bounded batches under the workspace lock.
        batch = []
        for campaign in budgets.values("pk", "client_id", "budget_total").iterator(chunk_size=200):
            batch.append(FinanceRevision(workspace=workspace, campaign_id=campaign["pk"], client_id=campaign["client_id"], target_type=T.BUDGET, resource_id=campaign["pk"], revision=1, action=A.BASELINE, payload=json_safe({"budget_total": campaign["budget_total"], "currency": currency}), created_by=user))
            if len(batch) == 200:
                FinanceRevision.objects.bulk_create(batch)
                batch.clear()
        if batch:
            FinanceRevision.objects.bulk_create(batch)
        transaction.on_commit(lambda: logger.info("finance_configured", workspace_id=str(workspace.pk), currency=currency), robust=True)
        return obj, True


class BudgetHistoryService:
    @staticmethod
    def current(workspace, campaign_id):
        return S.revisions(workspace, target_type=T.BUDGET, resource_id=campaign_id).first()

    @classmethod
    def record_change(cls, *, workspace, campaign, user, previous_budget=None, creating=False):
        """Internal CampaignService hook. Workspace and campaign must already be locked."""
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Budget history requires an atomic transaction.")
        finance = S.settings(workspace, required=False)
        if finance is None or creating and campaign.budget_total is None:
            return
        if not S.campaigns(workspace, active=False).filter(pk=campaign.pk).exists():
            raise FinanceConflict("Campaign finance scope is invalid.")
        latest = cls.current(workspace, campaign.pk)
        value = json_safe(campaign.budget_total)
        if latest is not None and latest.payload.get("budget_total") == value:
            return
        revision = latest.revision if latest is not None else 0
        if not creating and latest is None and previous_budget is not None:
            FinanceRevision.objects.create(workspace=workspace, campaign=campaign, client_id=campaign.client_id, target_type=T.BUDGET, resource_id=campaign.pk, revision=1, action=A.BASELINE, payload=json_safe({"budget_total": previous_budget, "currency": finance.currency}), created_by=user)
            revision = 1
        FinanceRevision.objects.create(workspace=workspace, campaign=campaign, client_id=campaign.client_id, target_type=T.BUDGET, resource_id=campaign.pk, revision=revision + 1, action=A.CREATED if creating else A.UPDATED, payload={"budget_total": value, "currency": finance.currency}, created_by=user)
        transaction.on_commit(lambda: logger.info("finance_budget_changed", workspace_id=str(workspace.pk), campaign_id=str(campaign.pk)), robust=True)


class BudgetService:
    @staticmethod
    @transaction.atomic
    def update(*, workspace_id, user, campaign_id, budget_total, expected_revision):
        workspace, finance = mutation_context(workspace_id, user)
        campaign = lock_campaign(workspace, campaign_id)
        latest = BudgetHistoryService.current(workspace, campaign_id)
        if (latest.revision if latest else 0) != expected_revision:
            raise FinanceConflict("Campaign budget revision changed.")
        old = campaign.budget_total
        if old != budget_total:
            campaign = CampaignService.update_campaign(workspace=workspace, campaign_id=campaign_id, user=user, data={"budget_total": budget_total})
            # Safe fallback if the normal CampaignService hook is installed:
            # record_change detects the already-recorded identical budget.
            BudgetHistoryService.record_change(workspace=workspace, campaign=campaign, user=user, previous_budget=old)
        return BudgetService.detail(workspace=workspace, finance=finance, campaign_id=campaign_id)

    @staticmethod
    def queryset(workspace, filters):
        qs = S.campaigns(workspace, campaign_id=filters.get("campaign_id"), client_id=filters.get("client_id"))
        if filters.get("search"):
            qs = qs.filter(name__icontains=filters["search"])
        return qs.order_by("name", "id").values("pk", "name", "client_id", "budget_total")

    @staticmethod
    def summarize(workspace, finance, rows):
        summaries = BudgetSelector.summarize(workspace, finance.currency, rows)
        ids = [row["campaign_id"] for row in summaries]
        versions = {row["resource_id"]: row["latest"] for row in FinanceRevision.objects.filter(workspace=workspace, target_type=T.BUDGET, campaign_id__in=ids).order_by().values("resource_id").annotate(latest=Max("revision"))}
        for row in summaries:
            row["budget_revision"] = versions.get(row["campaign_id"], 0)
        return summaries

    @staticmethod
    def detail(*, workspace, finance, campaign_id):
        row = one(S.campaigns(workspace, active=False).filter(pk=campaign_id).values("pk", "name", "client_id", "budget_total", "is_archived"), message="Campaign not found.")
        if row["is_archived"] or not S.campaigns(workspace).filter(pk=campaign_id).exists():
            # Historical budgets are available via history, but active cost summaries
            # deliberately exclude archived campaigns.
            raise ValidationError({"campaign": "Archived resources are not included in active budget summaries."})
        result = BudgetService.summarize(workspace, finance, [row])[0]
        result["expense_categories"] = BudgetSelector.category_breakdown(workspace, finance.currency, campaign_id)
        return result


class CategoryService:
    @staticmethod
    @transaction.atomic
    def create(*, workspace_id, user, data):
        require_fields(data, {"code", "name", "kind"})
        workspace, _ = mutation_context(workspace_id, user)
        from django.db.models import Q
        if S.category_queryset(workspace).filter(Q(code=data["code"]) | Q(name__iexact=data["name"])).exists():
            raise FinanceConflict("Expense category code or name already exists.")
        obj = ExpenseCategory(workspace=workspace, created_by=user, updated_by=user, **data)
        validate_model(obj)
        obj.save(force_insert=True)
        emit(True, obj, target_type=T.CATEGORY, fields=CATEGORY_SNAPSHOT, user=user, action=A.CREATED)
        return obj

    @staticmethod
    @transaction.atomic
    def update(*, workspace_id, user, category_id, name, expected_revision):
        workspace, _ = mutation_context(workspace_id, user)
        category = S.category(workspace, category_id, active=True, lock=True)
        check_revision(category, expected_revision)
        if S.category_queryset(workspace).filter(name__iexact=name).exclude(pk=category.pk).exists():
            raise FinanceConflict("Expense category name already exists.")
        return persist_change(category, data={"name": name}, user=user, fields=CATEGORY_SNAPSHOT, target_type=T.CATEGORY)

    @staticmethod
    @transaction.atomic
    def archive(*, workspace_id, user, category_id, expected_revision, archived):
        workspace, _ = mutation_context(workspace_id, user)
        category = S.category(workspace, category_id, lock=True)
        check_revision(category, expected_revision)
        return set_archive(category, archived=archived, user=user, fields=CATEGORY_SNAPSHOT, target_type=T.CATEGORY)


class ExpenseService:
    @staticmethod
    def validate_values(workspace, campaign, data, *, existing=None):
        values = {key: data.get(key, getattr(existing, key, None) if existing else None) for key in EXPENSE_FIELDS}
        category = S.category(workspace, values["category_id"], active=True, lock=True)
        task_id, content_id = values["task_id"], values["content_item_id"]
        if task_id and content_id:
            raise ValidationError({"target": "An expense can target a task or a content item, not both."})
        if task_id:
            one(S.tasks(workspace).filter(pk=task_id, campaign_id=campaign.pk), lock=True, message="Task not found in campaign.")
        if content_id:
            one(S.content(workspace).filter(pk=content_id, campaign_id=campaign.pk), lock=True, message="Content item not found in campaign.")
        if category.kind == ExpenseKind.EXTERNAL_LABOR and task_id:
            raise ValidationError({"category_id": "External labor or human-resource overhead cannot be allocated to a task. Internal task labor is costed separately."})
        if values["planned_amount"] is None and values["actual_amount"] is None:
            raise ValidationError("Provide at least a planned or actual amount.")
        for amount, date_field in (("planned_amount", "planned_on"), ("actual_amount", "incurred_on")):
            if (values[amount] is None) != (values[date_field] is None):
                raise ValidationError({date_field: "Date and corresponding amount must be provided together."})
        if values["incurred_on"] is not None and values["incurred_on"] > local_today(workspace):
            raise ValidationError({"incurred_on": "Actual expenses cannot be dated in the future."})
        reference = values["external_reference"] or ""
        if reference:
            qs = S.expenses(workspace, active=False).filter(campaign_id=campaign.pk, external_reference__iexact=reference)
            if existing is not None:
                qs = qs.exclude(pk=existing.pk)
            if qs.exists():
                raise FinanceConflict("Expense reference already exists in this campaign.")
        return {**values, "external_reference": reference, "description": values["description"] or ""}

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        require_fields(data, EXPENSE_FIELDS | {"campaign_id", "request_key"})
        workspace, finance = mutation_context(workspace_id, user)
        digest = fingerprint({key: value for key, value in data.items() if key != "request_key"})
        previous = Expense.objects.filter(workspace_id=workspace.pk, request_key=data["request_key"]).first()
        if previous is not None:
            if previous.request_digest != digest or not S.expenses(workspace, active=False).filter(pk=previous.pk).exists():
                raise FinanceConflict("Expense request key is already associated with a different payload or scope.")
            return previous, False
        campaign = lock_campaign(workspace, data["campaign_id"])
        values = cls.validate_values(workspace, campaign, data)
        obj = Expense(workspace=workspace, campaign=campaign, client_id=campaign.client_id, currency=finance.currency, request_key=data["request_key"], request_digest=digest, created_by=user, updated_by=user, **values)
        validate_model(obj)
        obj.save(force_insert=True)
        emit(True, obj, target_type=T.EXPENSE, fields=EXPENSE_SNAPSHOT, user=user, action=A.CREATED)
        return obj, True

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, expense_id, data):
        require_fields(data, EXPENSE_FIELDS | {"expected_revision"})
        workspace, _ = mutation_context(workspace_id, user)
        reference = one(S.expenses(workspace).filter(pk=expense_id), message="Expense not found.")
        campaign = lock_campaign(workspace, reference.campaign_id)
        obj = one(S.expenses(workspace).filter(pk=expense_id, is_archived=False), lock=True, message="Active expense not found.")
        check_revision(obj, data["expected_revision"])
        values = cls.validate_values(workspace, campaign, data, existing=obj)
        return persist_change(obj, data=values, user=user, fields=EXPENSE_SNAPSHOT, target_type=T.EXPENSE)

    @classmethod
    @transaction.atomic
    def archive(cls, *, workspace_id, user, expense_id, expected_revision, archived):
        workspace, _ = mutation_context(workspace_id, user)
        reference = one(S.expenses(workspace, active=False).filter(pk=expense_id), message="Expense not found.")
        campaign = lock_campaign(workspace, reference.campaign_id, active=not archived)
        obj = one(S.expenses(workspace, active=False).filter(pk=expense_id), lock=True)
        check_revision(obj, expected_revision)
        if not archived:
            cls.validate_values(workspace, campaign, {}, existing=obj)
        return set_archive(obj, archived=archived, user=user, fields=EXPENSE_SNAPSHOT, target_type=T.EXPENSE)


class RateService:
    @staticmethod
    @transaction.atomic
    def create(*, workspace_id, user, member_id, hourly_rate, expected_revision, effective_from=None):
        workspace, finance = mutation_context(workspace_id, user, admin=True)
        member = S.member(workspace, member_id)
        today = local_today(workspace)
        effective_from = effective_from or today
        if effective_from < today or effective_from > today + timedelta(days=366):
            raise ValidationError({"effective_from": "Date must be today or within the next 366 days."})
        last = S.rates(workspace, member_id=member_id).order_by("-revision").first()
        revision = last.revision if last is not None else 0
        if revision != expected_revision:
            raise FinanceConflict("Hourly rate revision changed.")
        if last is not None and last.hourly_rate == hourly_rate and last.effective_from == effective_from:
            return last, False
        rate = MemberHourlyRate(workspace=workspace, member_id=member.pk, member_user_id=member.user_id, currency=finance.currency, hourly_rate=hourly_rate, effective_from=effective_from, revision=revision + 1, created_by=user)
        validate_model(rate)
        rate.save()
        transaction.on_commit(lambda: logger.info("finance_hourly_rate_version_created", workspace_id=str(workspace.pk), rate_id=str(rate.pk)), robust=True)
        return rate, True


class LaborService:
    @classmethod
    def sync_locked(cls, *, workspace, task, user, previous_actual_hours=None, creating=False, explicit=False, confirm_existing_hours=False):
        """TaskService hook: workspace/campaign/task already locked. Never reprice a pinned task."""
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Labor synchronization requires an atomic transaction.")
        finance = S.settings(workspace, required=False)
        if finance is None:
            return None
        if not S.tasks(workspace).filter(pk=task.pk, campaign_id=task.campaign_id).exists():
            if explicit:
                raise NotFound("Active task not found.")
            return None
        ledger = S.labor(workspace).filter(task_id=task.pk).select_for_update(of=("self",)).first()
        if ledger is None:
            if not task.assignee_id:
                if explicit:
                    raise ValidationError({"task_id": "Assign the task to an internal member before costing."})
                return None
            if task.actual_hours > ZERO and not creating and (previous_actual_hours is None or previous_actual_hours > ZERO) and not confirm_existing_hours:
                if explicit:
                    raise ValidationError({"confirm_existing_hours": "Confirm using the current member rate to value all existing cumulative hours; historical time entries are not available."})
                return None
            try:
                S.member(workspace, task.assignee_id)
            except NotFound:
                if explicit:
                    raise
                return None
            rate = S.effective_rate(workspace, task.assignee_id, local_today(workspace), finance.currency)
            if rate is None or rate.hourly_rate is None:
                if explicit:
                    raise ValidationError({"task_id": "The assignee has no active hourly rate."})
                return None
            values = {"assignee_id_snapshot": task.assignee_id, "estimated_hours": task.estimated_hours, "actual_hours": task.actual_hours, "estimated_cost": labor_cost(task.estimated_hours, rate.hourly_rate), "actual_cost": labor_cost(task.actual_hours, rate.hourly_rate)}
            ledger = TaskLaborCost(workspace=workspace, campaign_id=task.campaign_id, client_id=task.campaign.client_id, task=task, rate=rate, currency=finance.currency, hourly_rate=rate.hourly_rate, baseline_confirmed=bool(confirm_existing_hours and task.actual_hours > ZERO), created_by=user, updated_by=user, **values)
            validate_model(ledger)
            ledger.save(force_insert=True)
            emit(True, ledger, target_type=T.LABOR, fields=LABOR_SNAPSHOT, user=user, action=A.BASELINE if ledger.baseline_confirmed else A.CREATED)
            return ledger
        values = {"assignee_id_snapshot": task.assignee_id, "estimated_hours": task.estimated_hours, "actual_hours": task.actual_hours, "estimated_cost": labor_cost(task.estimated_hours, ledger.hourly_rate), "actual_cost": labor_cost(task.actual_hours, ledger.hourly_rate)}
        return persist_change(ledger, data=values, user=user, fields=LABOR_SNAPSHOT, target_type=T.LABOR)

    @classmethod
    @transaction.atomic
    def capture(cls, *, workspace_id, user, task_id, confirm_existing_hours=False):
        workspace, _ = mutation_context(workspace_id, user)
        task = lock_task(workspace, task_id)
        return cls.sync_locked(workspace=workspace, task=task, user=user, explicit=True, confirm_existing_hours=confirm_existing_hours)


class PerformanceService:
    @staticmethod
    def target(workspace, campaign, data):
        grain = data["grain"]
        required = {PerformanceGrain.CAMPAIGN: set(), PerformanceGrain.PLATFORM: {"platform_id"}, PerformanceGrain.CONTENT: {"content_item_id"}, PerformanceGrain.UTM: {"utm_version_id"}}.get(grain)
        if required is None or set(data) & {"platform_id", "content_item_id", "utm_version_id"} != required:
            raise ValidationError({"grain": "Provide the single dimension required by the selected grain."})
        platform_id = content_id = version_id = None
        dimension_key = campaign.pk
        if grain == PerformanceGrain.PLATFORM:
            platform = S.platform(workspace, data["platform_id"])
            dimension_key = platform_id = platform.pk
        elif grain == PerformanceGrain.CONTENT:
            content = one(S.content(workspace).filter(pk=data["content_item_id"], campaign_id=campaign.pk), lock=True, message="Content item not found in campaign.")
            dimension_key = content_id = content.pk
            platform_id = content.platform_id
        elif grain == PerformanceGrain.UTM:
            version = one(UTMSelector.versions(workspace).filter(pk=data["utm_version_id"], link__campaign_id=campaign.pk, link__is_archived=False, is_archived=False).select_related("link"), message="Active UTM link version not found in campaign.")
            version_id = dimension_key = version.pk
            if version.link.content_item_id:
                content = one(S.content(workspace).filter(pk=version.link.content_item_id, campaign_id=campaign.pk), lock=True, message="UTM content item is unavailable.")
                content_id, platform_id = content.pk, content.platform_id
        return {"grain": grain, "dimension_key": dimension_key, "platform_id": platform_id, "content_item_id": content_id, "utm_version_id": version_id}

    @staticmethod
    def validate_metrics(workspace, date, data, existing=None):
        if date > local_today(workspace):
            raise ValidationError({"date": "Observed performance cannot be recorded in the future."})
        values = {key: data.get(key, getattr(existing, key, None) if existing else None) for key in PERFORMANCE_FIELDS}
        if all(value is None for value in values.values()):
            raise ValidationError("Provide at least one observed performance metric.")
        return values

    @staticmethod
    def require_active_dimensions(workspace, obj):
        if obj.platform_id:
            S.platform(workspace, obj.platform_id)
        if obj.content_item_id:
            one(S.content(workspace).filter(pk=obj.content_item_id, campaign_id=obj.campaign_id), lock=True, message="Active content item not found.")
        if obj.utm_version_id:
            one(UTMSelector.versions(workspace).filter(pk=obj.utm_version_id, link__campaign_id=obj.campaign_id, link__is_archived=False, is_archived=False), message="Active UTM link version not found.")

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        require_fields(data, set(PERFORMANCE_FIELDS) | {"campaign_id", "grain", "date", "platform_id", "content_item_id", "utm_version_id"})
        workspace, finance = mutation_context(workspace_id, user)
        campaign = lock_campaign(workspace, data["campaign_id"])
        dimensions = cls.target(workspace, campaign, data)
        values = cls.validate_metrics(workspace, data["date"], data)
        if S.performance(workspace, active=False).filter(campaign=campaign, grain=dimensions["grain"], dimension_key=dimensions["dimension_key"], date=data["date"]).exists():
            raise FinanceConflict("A daily performance record already exists for this grain and dimension. Update or restore it instead.")
        obj = PerformanceRecord(workspace=workspace, campaign=campaign, client_id=campaign.client_id, date=data["date"], currency=finance.currency, created_by=user, updated_by=user, **dimensions, **values)
        validate_model(obj)
        obj.save(force_insert=True)
        emit(True, obj, target_type=T.PERFORMANCE, fields=PERFORMANCE_SNAPSHOT, user=user, action=A.CREATED)
        return obj

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, record_id, data):
        require_fields(data, set(PERFORMANCE_FIELDS) | {"expected_revision"})
        workspace, _ = mutation_context(workspace_id, user)
        reference = one(S.performance(workspace).filter(pk=record_id), message="Performance record not found.")
        lock_campaign(workspace, reference.campaign_id)
        obj = one(S.performance(workspace).filter(pk=record_id, is_archived=False), lock=True, message="Active performance record not found.")
        check_revision(obj, data["expected_revision"])
        cls.require_active_dimensions(workspace, obj)
        values = cls.validate_metrics(workspace, obj.date, data, existing=obj)
        return persist_change(obj, data=values, user=user, fields=PERFORMANCE_SNAPSHOT, target_type=T.PERFORMANCE)

    @classmethod
    @transaction.atomic
    def archive(cls, *, workspace_id, user, record_id, expected_revision, archived):
        workspace, _ = mutation_context(workspace_id, user)
        reference = one(S.performance(workspace, active=False).filter(pk=record_id), message="Performance record not found.")
        lock_campaign(workspace, reference.campaign_id, active=not archived)
        obj = one(S.performance(workspace, active=False).filter(pk=record_id), lock=True)
        check_revision(obj, expected_revision)
        if not archived:
            cls.require_active_dimensions(workspace, obj)
        return set_archive(obj, archived=archived, user=user, fields=PERFORMANCE_SNAPSHOT, target_type=T.PERFORMANCE)

    @staticmethod
    @monitor_operation("analytics.summary")
    def summary(*, workspace, finance, filters):
        filters = dict(filters)
        today = local_today(workspace)
        if "date_from" not in filters:
            filters.update(date_from=today - timedelta(days=29), date_to=today)
        if not filters["date_from"] <= filters["date_to"] <= today or (filters["date_to"] - filters["date_from"]).days + 1 > MAX_REPORT_DAYS:
            raise ValidationError({"date_range": "Select an observed date range of up to 366 days."})
        return PerformanceSelector.summary(workspace, finance.currency, filters)


class FinanceDashboardService:
    @staticmethod
    @monitor_operation("analytics.budget_overview")
    def budget_overview(*, workspace, finance, filters):
        """Aggregate all active campaigns in the requested scope without loading rows."""
        from django.db.models import Sum, Count
        campaigns = S.campaigns(workspace, campaign_id=filters.get("campaign_id"), client_id=filters.get("client_id")).order_by()
        if filters.get("search"):
            campaigns = campaigns.filter(name__icontains=filters["search"])
        ids = campaigns.values("pk")
        totals = campaigns.aggregate(campaign_count=Count("pk"), budget_count=Count("budget_total"), budget=Sum("budget_total"))
        expenses = S.expenses(workspace).filter(campaign_id__in=ids, is_archived=False, currency=finance.currency).aggregate(planned=Sum("planned_amount"), actual=Sum("actual_amount"))
        costs = BudgetSelector.labor_totals(workspace, finance.currency, ids, grouped=False)
        labor = {key: costs.get(key) or ZERO for key in ("estimated", "actual", "unpriced_estimated", "unpriced_actual")}
        from .utils import budget_result
        budget = totals["budget"] if totals["campaign_count"] and totals["campaign_count"] == totals["budget_count"] else None
        return {"currency": finance.currency, "campaign_count": totals["campaign_count"], "budget_count": totals["budget_count"], "configured_budget_sum": totals["budget"], **budget_result(budget=budget, planned_expenses=expenses["planned"] or ZERO, actual_expenses=expenses["actual"] or ZERO, estimated_labor=labor["estimated"], actual_labor=labor["actual"], unpriced_estimated_hours=labor["unpriced_estimated"], unpriced_actual_hours=labor["unpriced_actual"])}

    @staticmethod
    @monitor_operation("analytics.expense_overview")
    def expense_overview(*, workspace, finance, filters):
        from django.db.models import Sum, F, DateField
        from django.db.models.functions import TruncWeek, TruncMonth
        today = local_today(workspace)
        start = filters.get("date_from", today - timedelta(days=29))
        end = filters.get("date_to", today)
        if not start <= end or (end - start).days + 1 > MAX_REPORT_DAYS:
            raise ValidationError({"date_range": "Select a date range of up to 366 days."})
        qs = S.expenses(workspace).filter(currency=finance.currency, is_archived=False).order_by()
        qs = S.dimensions(qs, filters, ("campaign_id", "client_id", "category_id"))
        grouping = filters.get("grouping", "month")
        results = {}
        # Separate date axes: planned future spend and actual incurred spend.
        for key, amount, date_field in (("planned", "planned_amount", "planned_on"), ("actual", "actual_amount", "incurred_on")):
            source = qs.filter(**{date_field + "__range": (start, end), amount + "__isnull": False})
            period = TruncWeek(date_field, output_field=DateField()) if grouping == "week" else TruncMonth(date_field, output_field=DateField()) if grouping == "month" else F(date_field)
            categories = list(source.values("category_id", "category__name", "category__kind").annotate(amount=Sum(amount)).order_by("category__name", "category_id"))
            results[key] = {"total": sum((row["amount"] for row in categories), ZERO), "series": list(source.annotate(period=period).values("period").annotate(amount=Sum(amount)).order_by("period")), "categories": categories}
        return {"currency": finance.currency, "date_from": start, "date_to": end, "grouping": grouping, "includes_task_labor": False, **results}
