from collections import defaultdict
from datetime import datetime, time, timedelta, date
from zoneinfo import ZoneInfo
from uuid import UUID

from django.db.models import Q, F, Case, When, Value, Exists, OuterRef, Subquery, CharField, UUIDField, BooleanField
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.approvals.enums import ApprovalTargetType, ApprovalRequestStatus
from campaignflow.approvals.models import ApprovalStatus
from campaignflow.approvals.selectors import ApprovalRequestSelector, TaskApprovalSelector
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.clients.selectors import ClientSelector
from campaignflow.content.calendar import CalendarPeriod
from campaignflow.content.selectors import ContentSelector, PostingPlanSelector, ContentCalendarSelector
from campaignflow.documents.models import DocumentTable
from campaignflow.documents.selectors import DocumentTableSelector, DocumentReferenceSelector
from campaignflow.documents.permissions import DocumentTablePermission
from campaignflow.media.models import MediaCollection, MediaCollectionEntry
from campaignflow.media.selectors import MediaSelector
from campaignflow.tasks.selectors import TaskSelector

from .constants import LEASE_SECONDS, BATCH_SIZE
from .enums import ExportType as T, ExportStatus as S
from .models import ExportJob
from .exceptions import ExportStateConflict


def one(queryset, *, lock=False, message="Export resource not found."):
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    obj = queryset.first()
    if obj is None:
        raise NotFound(message)
    return obj


def local_day_bounds(filters, timezone_name, field):
    zone = ZoneInfo(timezone_name)
    bounds = {}
    if filters.get("date_from"):
        bounds[field + "__gte"] = datetime.combine(filters["date_from"], time.min, tzinfo=zone)
    if filters.get("date_to"):
        if filters["date_to"] == date.max:
            bounds[field + "__isnull"] = False
        else:
            bounds[field + "__lt"] = datetime.combine(filters["date_to"] + timedelta(days=1), time.min, tzinfo=zone)
    return bounds


class ExportSelector:
    """All source querysets are scoped before projection or ID selection."""
    @staticmethod
    def jobs(workspace_id, user):
        return ExportJob.objects.filter(workspace_id=workspace_id, requested_by=user).order_by("-created_at", "-id")

    @classmethod
    def job(cls, workspace_id, user, job_id, *, lock=False):
        return one(cls.jobs(workspace_id, user).filter(pk=job_id), lock=lock)

    @staticmethod
    def worker_job(workspace_id, job_id, *, lock=False):
        return one(ExportJob.objects.filter(workspace_id=workspace_id, pk=job_id).select_related("requested_by", "workspace"), lock=lock)

    @staticmethod
    def active_count(workspace_id):
        return ExportJob.objects.filter(workspace_id=workspace_id, status__in=(S.PENDING, S.PROCESSING)).count()

    @staticmethod
    def pending(limit=20):
        stale = timezone.now() - timedelta(seconds=LEASE_SECONDS)
        return list(ExportJob.objects.filter(Q(status=S.PENDING) | Q(status=S.PROCESSING, heartbeat_at__lt=stale)).order_by("created_at", "pk").values_list("workspace_id", "pk")[:limit])

    @staticmethod
    def expires(limit=100):
        return list(ExportJob.objects.filter(Q(status=S.COMPLETED, expires_at__lte=timezone.now()) | Q(status=S.EXPIRED, storage_key__isnull=False)).order_by("expires_at", "pk").values_list("workspace_id", "pk")[:limit])

    @staticmethod
    def campaigns(workspace, *, campaign_id=None, client_id=None):
        qs = CampaignSelector.get_scoped_queryset(workspace_id=workspace.pk).filter(Q(client__isnull=True) | Q(client__workspace_id=workspace.pk, client__is_archived=False))
        if campaign_id is not None:
            qs = qs.filter(pk=campaign_id)
        if client_id is not None:
            qs = qs.filter(client_id=client_id)
        return qs

    @classmethod
    def validate_scope(cls, workspace, *, campaign_id=None, client_id=None):
        if client_id is not None and ClientSelector.get_by_id(workspace=workspace, client_id=client_id) is None:
            raise NotFound("Active client not found.")
        if campaign_id is not None and not cls.campaigns(workspace, campaign_id=campaign_id, client_id=client_id).exists():
            raise NotFound("Active campaign not found in this scope.")

    @classmethod
    def validate_manifest(cls, workspace, manifest):
        # A file is a historical snapshot. Do not serve it after any included campaign
        # was reassigned, archived or removed, even to its original requester.
        ids = list(manifest)
        for start in range(0, len(ids), BATCH_SIZE):
            selected = ids[start:start + BATCH_SIZE]
            actual = {str(pk): str(client) if client is not None else None for pk, client in cls.campaigns(workspace).filter(pk__in=selected).values_list("pk", "client_id")}
            if actual != {pk: manifest[pk] for pk in selected}:
                raise ExportStateConflict("The export's campaign scope changed. Generate a new export.")

    @classmethod
    def table(cls, workspace, membership, spec, campaign_id=None, client_id=None):
        table = one(DocumentTable.objects.filter(pk=spec["table_id"], document_id=spec["document_id"], document__is_archived=False, document__campaign__in=cls.campaigns(workspace, campaign_id=campaign_id, client_id=client_id)).select_related("document__campaign__client").defer("document__content", "document__structure_snapshot", "document__description"), message="Document table not found.")
        DocumentTablePermission.require_view(membership=membership, document=table.document, table=table)
        return table

    @staticmethod
    def safe_assignees(qs, workspace):
        safe = Q(assignee__workspace_id=workspace.pk, assignee__user__is_active=True)
        return qs.annotate(export_assignee=Case(When(safe, then=F("assignee__user__email")), default=Value(None), output_field=CharField()), export_assignee_id=Case(When(safe, then=F("assignee_id")), default=Value(None), output_field=UUIDField()))

    @classmethod
    def source(cls, workspace, membership, spec, *, campaign_id=None, client_id=None, table=None):
        export_type, filters = spec["export_type"], dict(spec["filters"])
        campaigns = cls.campaigns(workspace, campaign_id=campaign_id, client_id=client_id).order_by()
        if export_type == T.CAMPAIGNS:
            qs = campaigns
            if filters.get("status"):
                qs = qs.filter(status=filters["status"])
            if filters.get("search"):
                qs = qs.filter(name__icontains=filters["search"].strip())
            if filters.get("date_from"):
                qs = qs.filter(Q(ends_on__gte=filters["date_from"]) | Q(ends_on__isnull=True))
            if filters.get("date_to"):
                qs = qs.filter(Q(starts_on__lte=filters["date_to"]) | Q(starts_on__isnull=True))
            qs = qs.order_by(filters["ordering"], "pk")
        elif export_type == T.TASKS:
            qs = TaskSelector.get_scoped_queryset(workspace_id=workspace.pk).filter(campaign__in=campaigns)
            for key in ("status", "priority", "required_skill_id", "is_critical"):
                if key in filters:
                    qs = qs.filter(**{key: filters[key]})
            if "assignee_id" in filters:
                qs = qs.filter(assignee_id=filters["assignee_id"], assignee__workspace=workspace)
            if filters.get("search"):
                qs = qs.filter(Q(title__icontains=filters["search"]) | Q(description__icontains=filters["search"]))
            qs = qs.filter(**local_day_bounds(filters, workspace.timezone, "due_at")).order_by(filters["ordering"], "pk")
            qs = cls.safe_assignees(qs, workspace)
            latest = TaskApprovalSelector.get_scoped_queryset(workspace=workspace).filter(task_id=OuterRef("pk")).order_by("-created_at", "-pk")
            qs = qs.annotate(export_approval_id=Subquery(latest.values("pk")[:1]), export_approval_status=Subquery(latest.values("status")[:1]), export_has_active=Exists(latest.filter(status=ApprovalStatus.PENDING)))
        elif export_type in (T.CONTENT, T.POSTING_PLAN, T.CONTENT_CALENDAR):
            if export_type == T.CONTENT:
                qs = ContentSelector.get_content(workspace=workspace, filters=filters)
            elif export_type == T.POSTING_PLAN:
                qs = PostingPlanSelector.get_queryset(workspace=workspace, filters=filters)
            else:
                period = CalendarPeriod.resolve(workspace=workspace, view=filters["view"], reference_date=filters.get("reference_date"), date_from=filters.get("date_from"), date_to=filters.get("date_to"))
                # Export full requested fields, not calendar API's lightweight copy preview.
                qs = ContentCalendarSelector.get_filtered_queryset(workspace=workspace, filters=filters).filter(publication_at__gte=period["start_at"], publication_at__lt=period["end_at"]).order_by("publication_at", "pk")
                qs = ContentSelector.with_approval_summary(workspace=workspace, queryset=qs)
            qs = cls.safe_assignees(qs.filter(campaign__in=campaigns, platform__workspace_id=workspace.pk, content_format__workspace_id=workspace.pk), workspace)
            qs = qs.annotate(export_task_id=Case(When(related_task__campaign_id=F("campaign_id"), then=F("related_task_id")), default=Value(None), output_field=UUIDField()))
            # Historical approval status and freshness are separate.
            qs = qs.annotate(export_currently_approved=Case(When(latest_approval_status=ApprovalRequestStatus.APPROVED, latest_approval_revision=F("approval_revision"), has_active_approval=False, then=Value(True)), default=Value(False), output_field=BooleanField()))
            latest_collection = MediaCollection.objects.filter(content_item_id=OuterRef("pk"), target_revision__lte=OuterRef("approval_revision")).order_by("-target_revision")
            qs = qs.annotate(export_collection_id=Subquery(latest_collection.values("pk")[:1]))
        else:
            qs = DocumentTableSelector.get_filtered_rows(table=table, filters=filters.get("filters"), sorting=filters.get("sorting"), search=filters.get("search"))
        if "selected_ids" in spec:
            qs = qs.filter(pk__in=spec["selected_ids"])
            if qs.count() != len(spec["selected_ids"]):
                raise ValidationError({"selected_ids": "One or more selected records are unavailable or do not match the filters."})
        return qs

    @staticmethod
    def media(workspace_id, rows):
        ids = {row["export_collection_id"] for row in rows if row.get("export_collection_id")}
        if not ids:
            return {}
        # Read the immutable collection selected in the same SQL row as the revision.
        valid_versions = MediaSelector.versions(workspace_id, include_archived=True).order_by().values("pk")
        entries = MediaCollectionEntry.objects.filter(collection_id__in=ids, version_id__in=valid_versions, collection__content_item__campaign__workspace_id=workspace_id).filter(Q(version__asset__campaign__isnull=True, version__asset__client__isnull=True) | Q(version__asset__campaign_id=F("collection__content_item__campaign_id"))).order_by("collection_id", "position", "pk").values("collection_id", "version_id", "version__original_filename")
        result = defaultdict(list)
        for entry in entries:
            result[entry["collection_id"]].append((str(entry["version_id"]), entry["version__original_filename"]))
        return result

    @staticmethod
    def document_references(workspace, table, column, values):
        ids = set()
        for value in values:
            try:
                ids.add(UUID(str(value)))
            except (ValueError, TypeError, AttributeError):
                continue
        if not ids:
            return {}
        kind = column.get("reference_type")
        qs = DocumentReferenceSelector.get_references(workspace=workspace, reference_type=kind, reference_ids=ids)
        if kind == "campaign":
            qs = qs.filter(pk=table.document.campaign_id)
            field = "name"
        elif kind in ("task", "content_item"):
            qs = qs.filter(campaign_id=table.document.campaign_id)
            field = "title"
        elif kind == "workspace_member":
            field = "user__email"
        else:
            return {}
        return {str(pk): name for pk, name in qs.order_by().values_list("pk", field)}

    @staticmethod
    def document_approval(workspace, table):
        requests = ApprovalRequestSelector.get_scoped_queryset(workspace_id=workspace.pk, include_archived=True).filter(target_type=ApprovalTargetType.DOCUMENT, document_id=table.document_id)
        latest = requests.order_by("-created_at", "-pk").values("pk", "status", "document_version_id").first()
        # This is deliberately labelled latest request status, not current approval.
        return {"document_title": table.document.title, "document_revision": table.document.revision, "latest_approval_id": latest["pk"] if latest else None, "latest_approval_status": latest["status"] if latest else None, "latest_approval_version_id": latest["document_version_id"] if latest else None, "has_active_approval": requests.filter(status__in=(ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS)).exists()}
