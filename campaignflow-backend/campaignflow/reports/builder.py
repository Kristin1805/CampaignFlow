import base64
import io
import json
from itertools import islice
from django.db.models import Avg, Count, F
from django.utils import timezone
from PIL import Image, ImageOps
from rest_framework.exceptions import ValidationError
from campaignflow.approvals.models import ApprovalRequestStage
from campaignflow.content.enums import ContentStatus
from campaignflow.dashboard.scope import DashboardScope
from campaignflow.dashboard.services import DashboardService as D
from campaignflow.dashboard.selectors import DashboardSelector as DS
from campaignflow.dashboard.workload import DashboardWorkloadService
from campaignflow.media.storage import private_storage
from .constants import *
from .enums import ReportAudience
from .exceptions import ReportLimitExceeded
from .selectors import ReportSelector
from .utils import json_safe


class ReportBuilder:
    def __init__(self, run, membership):
        self.run = run
        self.config = run.config
        self.client = run.audience == ReportAudience.CLIENT
        self.scope = DashboardScope(membership, run.campaign_id, run.client_id, run.date_from, run.date_to, self.config["grouping"], 14, timezone.now())
        self.filters = {k: v for k, v in self.config.items() if k in ("member_id", "platform_id") and v}
        self.sections = []
        self.rows = 0

    def section(self, key, title):
        self.sections.append({"id": key, "title": title, "tables": []})

    def table(self, title, columns, rows, chart=False, numeric=()):
        rows = list(islice(iter(rows), MAX_ROWS + 1))
        self.rows += len(rows)
        if self.rows > MAX_ROWS:
            raise ReportLimitExceeded("Report exceeds the row limit. Narrow the period or scope.")
        self.sections[-1]["tables"].append({"title": title, "columns": list(columns), "rows": [list(row) for row in rows], "chart": chart, "numeric": list(numeric)})

    def metrics(self, title, values, fields=None):
        self.table(title, ("Metric", "Value"), ((key.replace("_", " ").capitalize(), values.get(key)) for key in (fields or values.keys())), numeric=(1,))

    def series(self, title, values, key="count"):
        self.table(title, ("Period", "Value"), ((row["period"], row[key]) for row in values), chart=True, numeric=(1,))

    def campaigns(self):
        self.section("campaigns", "Campaigns")
        result = D.campaigns(self.scope)
        self.metrics("Current active scope", result, ("total", "active", "completed"))
        if not self.client:
            self.metrics("Current status distribution", result["by_status"])
            self.table("Upcoming milestones", ("Campaign", "Milestone", "Date"), ((r["name"], r["type"], r["date"]) for r in result["upcoming_milestones"]))

    def tasks(self):
        self.section("tasks", "Tasks")
        if self.client:
            events = DS.task_completion_events(DS.tasks(self.scope))
            self.metrics("Completed tasks in period", {"completed_tasks": events.filter(created_at__gte=self.scope.period_start, created_at__lt=self.scope.period_end).values("task_id").distinct().count()})
            return
        result = D.tasks(self.scope, self.filters)
        self.metrics("Current state / all-time hours", result, ("total", "open", "completed", "overdue", "unscheduled", "completion_percent", "estimated_hours", "actual_hours", "current_critical"))
        self.metrics("Current status distribution", result["by_status"])
        self.series("Task deadlines", result["due_series"])
        self.series("Completion events", result["completion_events_series"])
        self.table("Overdue tasks (preview)", ("Title", "Status", "Due"), ((r["title"], r["status"], r["due_at"]) for r in result["overdue_preview"]))

    def content(self):
        self.section("content", "Content")
        if self.client:
            source = DS.content(self.scope, self.filters).filter(status=ContentStatus.PUBLISHED, published_at__gte=self.scope.period_start, published_at__lt=self.scope.period_end)
            self.metrics("Published in period", {"published": source.count()})
            self.table("Published by platform", ("Platform", "Count"), ((r["platform__name"], r["count"]) for r in source.order_by().values("platform__name").annotate(count=Count("pk")).order_by("platform__name")), numeric=(1,))
            self.series("Publication history", D.series(source, "published_at", self.scope))
            return
        result = D.content(self.scope, self.filters)
        self.metrics("Current content", result, ("total", "overdue", "upcoming", "unscheduled", "scheduled", "published", "publication_percent"))
        self.metrics("Current status distribution", result["by_status"])
        self.table("Content by platform", ("Platform", "Count"), ((r["platform__name"], r["count"]) for r in result["by_platform"]), numeric=(1,))
        self.table("Content by format", ("Format", "Count"), ((r["content_format__name"], r["count"]) for r in result["by_format"]), numeric=(1,))
        self.series("Publication schedule", result["publication_schedule_series"])
        self.series("Published content", result["published_series"])

    def documents(self):
        self.section("documents", "Documents")
        result = D.documents(self.scope, self.filters)
        self.metrics("Current documents", result, ("total", "completion_percent", "updated_in_period"))
        self.metrics("Current status distribution", result["by_status"])
        self.series("Document creation", result["created_series"])
        self.series("Version activity", result["version_activity_series"])

    def approvals(self):
        self.section("approvals", "Approvals")
        scope = self.scope
        requests = DS.approval_requests(scope)
        if self.client:
            rows = ApprovalRequestStage.objects.filter(request_id__in=requests.filter(target_type="content").order_by().values("pk"), stage_type="client", completed_at__gte=scope.period_start, completed_at__lt=scope.period_end, started_at__isnull=False, status__in=("approved", "changes_requested"))
            self.metrics("Client review decisions in period", dict(rows.order_by().values_list("status").annotate(count=Count("pk"))))
            duration = rows.aggregate(value=Avg(F("completed_at") - F("started_at")))["value"]
        else:
            result = D.approvals(scope)
            self.metrics("Current review assignments", result, ("total_review_assignments", "internal", "client", "task_reviews", "active_requests"))
            self.metrics("Current request statuses", result["requests_by_status"])
            self.metrics("Legacy task approval statuses", result["task_approvals_by_status"])
            self.series("Submitted requests", result["submitted_series"])
            self.series("Approved requests", result["completed_series"])
            duration = requests.filter(status__in=("approved", "changes_requested"), completed_at__gte=scope.period_start, completed_at__lt=scope.period_end).aggregate(value=Avg(F("completed_at") - F("created_at")))["value"]
        self.metrics("Review turnaround in period", {"average_hours": round(duration.total_seconds()/3600, 2) if duration is not None else None})

    def team(self):
        self.section("team", "Team workload")
        rows = list(islice(DashboardWorkloadService.iter_rows(self.scope, self.filters), MAX_TEAM_MEMBERS + 1))
        if len(rows) > MAX_TEAM_MEMBERS:
            raise ReportLimitExceeded("Too many team members. Filter by member.")
        self.table("Current workload and period capacity", ("Member", "Completed tasks", "Open tasks", "Capacity h", "Workload h", "Status"), ((r.get("name"), r.get("completed_tasks"), r.get("open_tasks"), r.get("capacity_hours"), r.get("workload_hours"), r.get("status")) for r in rows), numeric=(1,2,3,4))

    def finance(self):
        self.section("finance", "Finance")
        result = D.finance(self.scope, include_expenses=True)
        if not result or not result["configured"]:
            self.metrics("Configuration", {"finance_settings": "Not configured"})
            return
        self.metrics("All-time budget (" + result["currency"] + ")", {k: v for k, v in result["budget"].items() if not isinstance(v, (dict, list))})
        for key in ("planned", "actual"):
            source = result["expenses"][key]
            self.metrics(key.title() + " expenses in period", {"total": source["total"], "currency": result["currency"]})
            self.series(key.title() + " expenses by period", source["series"], "amount")
            self.table(key.title() + " expenses by category", ("Category", "Amount"), ((r["category__name"], r["amount"]) for r in source["categories"]), numeric=(1,))

    def performance(self):
        self.section("performance", "Marketing performance")
        result = D.performance(self.scope, {"grain": self.config["performance_grain"], **{k: v for k, v in self.filters.items() if k == "platform_id"}}, strict=True)
        if not result or not result["configured"]:
            self.metrics("Configuration", {"performance": "Not configured"})
            return
        fields = CLIENT_PERFORMANCE_FIELDS if self.client else INTERNAL_PERFORMANCE_FIELDS
        self.metrics("Observed totals (" + result["grain"] + " grain)", result["totals"] or {}, fields)
        if not self.client:
            self.metrics("Currency", {"currency": result["currency"]})
        for key in ("impressions", "clicks", "conversions"):
            values = result["series"]
            if values:
                self.series(key.capitalize() + " by period", values, key)
        for start in range(0, len(fields), 5):
            keys = fields[start:start+5]
            self.table("Observed performance by period", ("Period", *(k.replace("_", " ").capitalize() for k in keys)), ((row["period"], *(row.get(k) for k in keys)) for row in result["series"]), numeric=tuple(range(1, len(keys)+1)))

    def logo(self):
        version_id = self.config.get("logo_version_id")
        if not version_id:
            return ""
        version = ReportSelector.logo(self.run.workspace_id, version_id, self.run.client_id, self.run.campaign_id)
        if version is None:
            raise ValidationError("Report logo is no longer available.")
        with private_storage().open(version.blob.storage_key, "rb") as stream:
            raw = stream.read(MAX_LOGO_SOURCE_BYTES + 1)
        if len(raw) > MAX_LOGO_SOURCE_BYTES:
            raise ReportLimitExceeded("Logo source too large.")
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > MAX_LOGO_PIXELS:
                raise ReportLimitExceeded("Logo dimensions too large.")
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((360, 120))
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
        if buffer.tell() > MAX_LOGO_BYTES:
            raise ReportLimitExceeded("Logo exceeds size limit.")
        return base64.b64encode(buffer.getvalue()).decode("ascii")

    def build(self):
        ids = list(DS.scoped_campaigns(self.scope).order_by("id").values_list("pk", flat=True)[:MAX_CAMPAIGNS+1])
        if len(ids) > MAX_CAMPAIGNS:
            raise ReportLimitExceeded("Too many campaigns. Narrow report scope.")
        for section in self.config["sections"]:
            if self.client and section not in CLIENT_SECTIONS:
                raise ValidationError("Section is not client-safe.")
            getattr(self, section)()
        meta = {"name": self.run.name, "brand_name": self.config["brand_name"], "primary_color": self.config["primary_color"], "date_from": self.run.date_from, "date_to": self.run.date_to, "captured_at": self.scope.as_of, "timezone": self.scope.workspace.timezone, "audience": self.run.audience, "report_type": self.run.report_type, "notes": "Current-state figures reflect capture time. Period tables use the selected dates in the workspace timezone. Missing metrics are not zero; reach is not deduplicated."}
        result = json_safe({"schema_version": 1, "meta": meta, "logo_png": self.logo(), "sections": self.sections})
        if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_SNAPSHOT_BYTES:
            raise ReportLimitExceeded("Snapshot size limit exceeded.")
        return result, ids
