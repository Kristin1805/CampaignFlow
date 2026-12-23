from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test import SimpleTestCase, TransactionTestCase, override_settings
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.campaigns.models import Campaign
from campaignflow.campaigns.services import CampaignService
from campaignflow.organization.models import Workspace, WorkspaceMember
from campaignflow.tasks.services import TaskService

from .enums import RevisionTarget
from .exceptions import FinanceConflict
from .models import Expense, FinanceRevision
from .selectors import FinanceSelector
from .services import FinanceSettingsService, BudgetService, ExpenseService, RateService, LaborService, PerformanceService, FinanceDashboardService, local_today, read_context
from .utils import budget_result, labor_cost, performance_kpis


D = Decimal


class FinanceMathTests(SimpleTestCase):
    def test_metrics_and_decimal_precision(self):
        result = performance_kpis({"impressions": 1000, "clicks": 50, "conversions": 5, "ad_spend": D("100"), "revenue": D("300"), "attributed_cost": D("200")})
        self.assertEqual(result, {"ctr_percent": D("5.00"), "conversion_rate_percent": D("10.00"), "engagement_rate_percent": None, "cpc": D("2.00"), "cpm": D("100.00"), "cpa": D("20.00"), "roas": D("3.00"), "roi_percent": D("50.00")})
        self.assertEqual(performance_kpis({"impressions": 0, "clicks": 0, "ad_spend": D("0")}), {key: None for key in result})
        self.assertEqual(labor_cost(D("1.25"), D("33.33")), D("41.66"))

    def test_budget_missing_hourly_rate(self):
        result = budget_result(budget=D("100"), planned_expenses=D("80"), actual_expenses=D("120"), estimated_labor=D("10"), actual_labor=D("5"), unpriced_estimated_hours=D("1"), unpriced_actual_hours=D("2"))
        self.assertEqual(result["planned_cost_known"], D("90"))
        self.assertEqual(result["actual_cost_known"], D("125"))
        self.assertIsNone(result["actual_total_cost"])
        self.assertIsNone(result["remaining_budget"])
        self.assertTrue(result["budget_overrun"])


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class FinanceIntegrationTests(TransactionTestCase):
    def make_user(self, label):
        return get_user_model().objects.create_user(email=f"{label}@example.com", nickname=label, first_name="Finance", last_name="Test", password="ExampleOnly123!")

    def setUp(self):
        self.admin = self.make_user("admin")
        self.member = self.make_user("member")
        self.workspace = Workspace.objects.create(name="Agency", created_by=self.admin)
        self.other = Workspace.objects.create(name="Other", created_by=self.admin)
        WorkspaceMember.objects.create(workspace=self.workspace, user=self.admin, role=WorkspaceMember.Role.ADMIN)
        WorkspaceMember.objects.create(workspace=self.other, user=self.admin, role=WorkspaceMember.Role.ADMIN)
        self.assignee = WorkspaceMember.objects.create(workspace=self.workspace, user=self.member, role=WorkspaceMember.Role.MEMBER)
        self.actor = {"workspace_id": self.workspace.pk, "user": self.admin}
        self.campaign = Campaign.objects.create(workspace=self.workspace, created_by=self.admin, name="December", budget_total=D("1000.00"))
        self.other_campaign = Campaign.objects.create(workspace=self.other, created_by=self.admin, name="Private")
        self.finance, _ = FinanceSettingsService.configure(**self.actor, currency="EUR", confirm_existing_budgets=True)
        self.category = FinanceSelector.category_queryset(self.workspace).get(code="advertising")
        self.today = local_today(self.workspace)

    def expense_data(self):
        return {"campaign_id": self.campaign.pk, "category_id": self.category.pk, "request_key": uuid4(), "title": "Media buy", "planned_amount": D("100.00"), "planned_on": self.today, "actual_amount": D("80.00"), "incurred_on": self.today}

    def test_expense_idempotency_history_and_budget(self):
        data = self.expense_data()
        expense, created = ExpenseService.create(**self.actor, data=data)
        self.assertTrue(created)
        again, created = ExpenseService.create(**self.actor, data=data)
        self.assertFalse(created)
        self.assertEqual(again.pk, expense.pk)
        with self.assertRaises(FinanceConflict):
            ExpenseService.create(**self.actor, data={**data, "title": "Other title"})
        ExpenseService.update(**self.actor, expense_id=expense.pk, data={"expected_revision": 1, "actual_amount": D("90.00")})
        with self.assertRaises(FinanceConflict):
            ExpenseService.update(**self.actor, expense_id=expense.pk, data={"expected_revision": 1, "actual_amount": D("91.00")})
        summary = BudgetService.detail(workspace=self.workspace, finance=self.finance, campaign_id=self.campaign.pk)
        self.assertEqual(summary["remaining_budget"], D("910.00"))
        ExpenseService.archive(**self.actor, expense_id=expense.pk, expected_revision=2, archived=True)
        self.assertEqual(FinanceSelector.revisions(self.workspace, target_type=RevisionTarget.EXPENSE, resource_id=expense.pk).count(), 3)
        self.assertEqual(BudgetService.detail(workspace=self.workspace, finance=self.finance, campaign_id=self.campaign.pk)["actual_expenses"], D("0.00"))

    def test_scope_and_currency(self):
        with self.assertRaises(PermissionDenied):
            read_context(self.workspace.pk, self.member)
        with self.assertRaises(NotFound):
            ExpenseService.create(**self.actor, data={**self.expense_data(), "campaign_id": self.other_campaign.pk})
        with self.assertRaises(FinanceConflict):
            FinanceSettingsService.configure(**self.actor, currency="USD")

    def test_budget_history_from_legacy_campaign_api(self):
        CampaignService.update_campaign(workspace=self.workspace, campaign_id=self.campaign.pk, user=self.admin, data={"budget_total": D("1500.00")})
        history = FinanceSelector.revisions(self.workspace, target_type=RevisionTarget.BUDGET, resource_id=self.campaign.pk)
        self.assertEqual(history.count(), 2)
        self.assertEqual(history.first().payload["budget_total"], "1500.00")
        current = BudgetService.update(**self.actor, campaign_id=self.campaign.pk, budget_total=D("1700.00"), expected_revision=2)
        self.assertEqual(current["budget_revision"], 3)
        self.assertEqual(history.count(), 3)

    def test_pinned_rate_and_task_hooks(self):
        RateService.create(**self.actor, member_id=self.assignee.pk, hourly_rate=D("25.00"), expected_revision=0)
        task = TaskService.create_task(workspace=self.workspace, campaign=self.campaign, actor=self.admin, data={"title": "Design", "assignee_id": self.assignee.pk, "estimated_hours": D("4.00"), "actual_hours": D("1.00")})
        cost = FinanceSelector.labor(self.workspace).get(task=task)
        self.assertEqual(cost.actual_cost, D("25.00"))
        RateService.create(**self.actor, member_id=self.assignee.pk, hourly_rate=D("50.00"), expected_revision=1)
        TaskService.update_task(workspace=self.workspace, task_id=task.pk, actor=self.admin, data={"actual_hours": D("2.00")})
        cost.refresh_from_db()
        self.assertEqual(cost.actual_cost, D("50.00"))
        self.assertEqual(cost.hourly_rate, D("25.00"))
        summary = BudgetService.detail(workspace=self.workspace, finance=self.finance, campaign_id=self.campaign.pk)
        self.assertEqual(summary["actual_labor_cost_known"], D("50.00"))
        with self.assertRaises(ValidationError):
            TaskService.delete_task(workspace=self.workspace, task_id=task.pk, actor=self.admin)

    def test_unpriced_task_is_not_zero_cost(self):
        TaskService.create_task(workspace=self.workspace, campaign=self.campaign, actor=self.admin, data={"title": "Unpriced", "estimated_hours": D("3.00"), "actual_hours": D("1.00")})
        summary = BudgetService.detail(workspace=self.workspace, finance=self.finance, campaign_id=self.campaign.pk)
        self.assertEqual(summary["unpriced_actual_hours"], D("1.00"))
        self.assertFalse(summary["actual_cost_complete"])
        self.assertIsNone(summary["remaining_budget"])
        overview = FinanceDashboardService.budget_overview(workspace=self.workspace, finance=self.finance, filters={})
        self.assertEqual(overview["unpriced_estimated_hours"], D("3.00"))

    def test_performance_grains_and_missing_coverage(self):
        from campaignflow.content.models import ContentPlatform
        from datetime import timedelta
        platform, _ = ContentPlatform.objects.get_or_create(workspace=self.workspace, code="instagram", defaults={"name": "Instagram"})
        common = {"campaign_id": self.campaign.pk, "date": self.today, "impressions": 1000, "clicks": 20}
        PerformanceService.create(**self.actor, data={**common, "grain": "campaign"})
        PerformanceService.create(**self.actor, data={**common, "grain": "platform", "platform_id": platform.pk, "clicks": 10})
        PerformanceService.create(**self.actor, data={"campaign_id": self.campaign.pk, "date": self.today - timedelta(days=1), "grain": "campaign", "impressions": 500})
        args = {"workspace": self.workspace, "finance": self.finance}
        summary = PerformanceService.summary(**args, filters={"grain": "campaign", "grouping": "day"})
        self.assertEqual(summary["totals"]["impressions"], 1500)
        self.assertIsNone(summary["totals"]["clicks"])
        self.assertIsNone(summary["totals"]["ctr_percent"])
        platform_summary = PerformanceService.summary(**args, filters={"grain": "platform"})
        self.assertEqual(platform_summary["totals"]["clicks"], 10)

    def test_history_append_only(self):
        revision = FinanceRevision.objects.filter(workspace=self.workspace).first()
        with self.assertRaises(TypeError):
            revision.delete()
        with self.assertRaises(TypeError):
            FinanceRevision.objects.filter(pk=revision.pk).update(revision=100)
        if connection.vendor == "postgresql":
            with self.assertRaises(IntegrityError):
                with transaction.atomic(), connection.cursor() as cursor:
                    cursor.execute("UPDATE analytics_financerevision SET revision = 100 WHERE id = %s", [revision.pk])

    def test_concurrent_expense_replay(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL row locking required")
        data = self.expense_data()
        gate = Barrier(2)
        user_id, workspace_id = self.admin.pk, self.workspace.pk

        def submit():
            close_old_connections()
            try:
                user = get_user_model().objects.get(pk=user_id)
                gate.wait(timeout=10)
                row, created = ExpenseService.create(workspace_id=workspace_id, user=user, data=data)
                return row.pk, created
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(submit) for _ in range(2)]
            results = [future.result(timeout=30) for future in futures]
        self.assertEqual(results[0][0], results[1][0])
        self.assertEqual(sorted(created for _, created in results), [False, True])
        self.assertEqual(Expense.objects.filter(workspace=self.workspace, request_key=data["request_key"]).count(), 1)
