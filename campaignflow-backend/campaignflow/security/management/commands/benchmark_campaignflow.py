import json
from statistics import median
from time import perf_counter
from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.tasks.selectors import TaskSelector
from campaignflow.core.performance.middleware import QueryMetrics

class Command(BaseCommand):
    help = "Read-only benchmark of workspace-scoped listing queries."

    def add_arguments(self, parser):
        parser.add_argument("workspace_id", type=UUID)
        parser.add_argument("--runs", type=int, default=5)
        parser.add_argument("--explain", action="store_true")

    def handle(self, *args, **options):
        runs = options["runs"]
        if not 1 <= runs <= 50:
            raise CommandError("Runs must be between 1 and 50.")
        workspace_id = options["workspace_id"]
        queries = {"campaigns": CampaignSelector.get_scoped_queryset(workspace_id=workspace_id).order_by("-created_at", "id")[:100], "tasks": TaskSelector.get_scoped_queryset(workspace_id=workspace_id).select_related("required_skill").order_by("created_at", "id")[:100]}
        for name, queryset in queries.items():
            samples, counts = [], []
            for _ in range(runs):
                metrics, start = QueryMetrics(), perf_counter()
                with connection.execute_wrapper(metrics):
                    rows = list(queryset.all())
                samples.append((perf_counter() - start) * 1000)
                counts.append(metrics.count)
            self.stdout.write(json.dumps({"query": name, "rows": len(rows), "median_ms": round(median(samples), 3), "max_ms": round(max(samples), 3), "query_counts": counts}))
            if options["explain"]:
                self.stdout.write(queryset.explain())
