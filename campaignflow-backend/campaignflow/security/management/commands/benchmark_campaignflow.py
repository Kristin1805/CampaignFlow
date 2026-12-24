import json
from statistics import median
from math import ceil
from time import perf_counter
from uuid import UUID

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.campaigns.serializers import CampaignOutputSerializer
from campaignflow.tasks.selectors import TaskSelector
from campaignflow.tasks.serializers import TaskOutputSerializer
from campaignflow.content.selectors import ContentSelector
from campaignflow.documents.models import Document
from campaignflow.approvals.selectors import ApprovalRequestSelector
from campaignflow.analytics.selectors import FinanceSelector
from campaignflow.reports.selectors import ReportSelector
from campaignflow.organization.models import Workspace
from campaignflow.dashboard.scope import DashboardScope
from campaignflow.dashboard.services import DashboardService
from campaignflow.core.performance.middleware import QueryMetrics


class Command(BaseCommand):
    help = "Read-only benchmark; run on a staging database with representative data."

    def add_arguments(self, parser):
        parser.add_argument("workspace_id", type=UUID)
        parser.add_argument("--runs", type=int, default=5)
        parser.add_argument("--size", type=int, default=100)
        parser.add_argument("--explain", action="store_true")
        parser.add_argument("--dashboard-user-id", type=UUID, help="Optional authorized management user for live dashboard aggregates.")
        parser.add_argument("--section", choices=("all", "campaigns", "tasks", "content", "documents", "approvals", "analytics", "reports", "dashboard"), default="all")

    def handle(self, *args, **options):
        runs, size = options["runs"], options["size"]
        if not 1 <= runs <= 50 or not 1 <= size <= 1000:
            raise CommandError("Runs must be 1–50 and size 1–1000.")
        workspace = Workspace.objects.filter(pk=options["workspace_id"]).first()
        if workspace is None:
            raise CommandError("Workspace not found.")
        ws = workspace.pk
        campaign = CampaignSelector.get_scoped_queryset(workspace_id=ws).order_by("-created_at", "id")[:size]
        tasks = TaskSelector.get_scoped_queryset(workspace_id=ws).select_related("required_skill").order_by("created_at", "id")[:size]
        qs = {
            "campaigns": (campaign, lambda: CampaignOutputSerializer(list(campaign.all()), many=True).data),
            "tasks": (tasks, lambda: TaskOutputSerializer(list(tasks.all()), many=True).data),
            "content": (ContentSelector.get_scoped_queryset(workspace=workspace).filter(is_archived=False).order_by("pk").values("pk", "status")[:size], None),
            "documents": (Document.objects.filter(campaign__workspace_id=ws, campaign__is_archived=False, is_archived=False).order_by("pk").values("pk", "status")[:size], None),
            "approvals": (ApprovalRequestSelector.get_scoped_queryset(workspace_id=ws).order_by("pk").values("pk", "status")[:size], None),
            "analytics": (FinanceSelector.performance(workspace).filter(is_archived=False).order_by("pk").values("pk", "date")[:size], None),
            "reports": (ReportSelector.runs(ws).order_by("-created_at", "-pk").values("pk", "status")[:size], None),
        }
        if options["dashboard_user_id"]:
            user = get_user_model().objects.filter(pk=options["dashboard_user_id"], is_active=True).first()
            if user is None:
                raise CommandError("Active management user not found.")
            scope = DashboardScope.resolve(workspace_id=ws, user=user, filters={})
            qs["dashboard"] = (None, lambda: DashboardService.overview(scope))
        elif options["section"] == "dashboard":
            raise CommandError("--dashboard-user-id is required for dashboard benchmarking.")
        for name, (queryset, operation) in qs.items():
            if options["section"] not in ("all", name):
                continue
            if operation is None:
                operation = lambda queryset=queryset: list(queryset.all())
            samples, counts, db_times = [], [], []
            for _ in range(runs):
                metrics = QueryMetrics()
                start = perf_counter()
                with connection.execute_wrapper(metrics):
                    result = operation()
                samples.append((perf_counter() - start) * 1000)
                counts.append(metrics.count)
                db_times.append(metrics.seconds * 1000)
            self.stdout.write(json.dumps({"query": name, "size_limit": size if queryset is not None else None, "rows": len(result) if queryset is not None else None, "runs": runs, "median_ms": round(median(samples), 3), "p95_ms": round(sorted(samples)[ceil(len(samples)*.95)-1], 3), "max_ms": round(max(samples), 3), "median_db_ms": round(median(db_times), 3), "query_counts": counts}))
            if options["explain"] and queryset is not None:
                self.stdout.write(queryset.explain())
