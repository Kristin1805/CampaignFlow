from collections import defaultdict
from uuid import UUID

from django.db.models import F, Q, Count
from django.db.models.functions import Lower, Trim
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.content.models import ContentItem, ContentPlatform, ContentFormat
from campaignflow.documents.models import DocumentTable, DocumentTableRow
from campaignflow.organization.models import WorkspaceMember, Skill
from campaignflow.tasks.models import Task
from campaignflow.media.selectors import MediaSelector
from .models import ImportJob, ImportRow
from .enums import ImportTarget, ImportStatus


def as_uuid(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def one(queryset, *, lock=False):
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    obj = queryset.first()
    if obj is None:
        raise NotFound("Import resource not found.")
    return obj


class ImportSelector:
    @staticmethod
    def jobs(workspace_id):
        return ImportJob.objects.filter(
            workspace_id=workspace_id, campaign__workspace_id=workspace_id,
        ).filter(
            Q(client__isnull=True, campaign__client__isnull=True)
            | Q(client__workspace_id=workspace_id, client_id=F("campaign__client_id"))
        ).order_by("-created_at", "-id")

    @classmethod
    def job(cls, workspace_id, job_id, *, lock=False):
        return one(cls.jobs(workspace_id).filter(pk=job_id), lock=lock)

    @staticmethod
    def rows(job, *, revision=None):
        return ImportRow.objects.filter(job=job, preview_revision=job.preview_revision if revision is None else revision).order_by("row_number", "id")

    @staticmethod
    def table(workspace_id, campaign_id, document_id, table_id, *, lock=False):
        return one(DocumentTable.objects.select_related("document__campaign__client").filter(
            pk=table_id, document_id=document_id, document__campaign_id=campaign_id,
            document__campaign__workspace_id=workspace_id, document__is_archived=False,
        ), lock=lock)

    @staticmethod
    def targets(job):
        if job.target == ImportTarget.CONTENT:
            return ContentItem.objects.filter(campaign_id=job.campaign_id, campaign__workspace_id=job.workspace_id).select_related(
                "campaign__client", "platform", "content_format", "assignee", "related_task",
            )
        if job.target == ImportTarget.TASKS:
            return Task.objects.filter(campaign_id=job.campaign_id, campaign__workspace_id=job.workspace_id).select_related(
                "campaign__client", "assignee", "required_skill",
            )
        return DocumentTableRow.objects.filter(
            table_id=job.table_id, table__document_id=job.document_id,
            table__document__campaign_id=job.campaign_id,
            table__document__campaign__workspace_id=job.workspace_id,
        )

    @classmethod
    def match_targets(cls, job, *, record_ids, titles, table_column, lock=False):
        qs = cls.targets(job)
        if table_column:
            # The existing document table has its own hard row limit. Read
            # matching values from a single bounded table and lock if executing.
            pass
        elif titles:
            qs = qs.annotate(import_title=Lower(Trim("title"))).filter(import_title__in=titles)
        else:
            qs = qs.filter(pk__in=record_ids)
        if lock:
            qs = qs.select_for_update(of=("self",))
        return list(qs.order_by("pk"))

    @staticmethod
    def campaign_has_import_history(workspace_id, campaign_id):
        return ImportJob.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()

    @staticmethod
    def document_row_capacity(job):
        from campaignflow.documents.constants import MAX_DOCUMENT_TABLE_ROWS, MAX_DOCUMENT_TOTAL_ROWS

        rows = DocumentTableRow.objects.filter(table__document_id=job.document_id,
                                               table__document__campaign_id=job.campaign_id,
                                               table__document__campaign__workspace_id=job.workspace_id)

        counts = rows.aggregate(total=Count("pk"), table_total=Count("pk", filter=Q(table_id=job.table_id)))

        return max(0, min(MAX_DOCUMENT_TOTAL_ROWS - counts["total"], MAX_DOCUMENT_TABLE_ROWS - counts["table_total"]))

    @staticmethod
    def queued(limit):
        return list(ImportJob.objects.filter(status=ImportStatus.QUEUED).order_by("queued_at", "pk").values_list("workspace_id", "pk")[:limit])

    @staticmethod
    def _lookup(queryset, tokens, fields, *, id_field="pk"):
        """Bulk exact UUID or case-insensitive name/code resolution."""
        tokens = {str(v).strip() for v in tokens if v is not None and str(v).strip()}
        if not tokens:
            return {}
        uuid_values = {v for token in tokens if (v := as_uuid(token)) is not None}
        names = {token.lower() for token in tokens if as_uuid(token) is None}
        aliases = {f"_imp_ref_{i}": Lower(field) for i, field in enumerate(fields)}
        qs = queryset.annotate(**aliases)
        query = Q(**{f"{id_field}__in": uuid_values})
        for alias in aliases:
            query |= Q(**{f"{alias}__in": names})
        candidates = defaultdict(set)
        for obj in qs.filter(query).order_by().distinct():
            pk = obj.pk
            if pk in uuid_values:
                candidates[str(pk)].add(pk)
            for alias in aliases:
                value = getattr(obj, alias)
                if value in names:
                    candidates[value].add(pk)
        return candidates

    @classmethod
    def references(cls, job, tokens):
        workspace_id = job.workspace_id
        definitions = {
            "platform_id": (ContentPlatform.objects.filter(workspace_id=workspace_id), ("code", "name")),
            "content_format_id": (ContentFormat.objects.filter(workspace_id=workspace_id), ("code", "name")),
            "assignee_id": (WorkspaceMember.objects.filter(workspace_id=workspace_id, user__is_active=True).exclude(role=WorkspaceMember.Role.GUEST), ("user__email",)),
            "related_task_id": (Task.objects.filter(campaign_id=job.campaign_id, campaign__workspace_id=workspace_id), ("title",)),
            "required_skill_id": (Skill.objects.all(), ("code", "name")),
        }
        result = {field: cls._lookup(qs, tokens.get(field, ()), names)
                  for field, (qs, names) in definitions.items() if tokens.get(field)}
        media = tokens.get("media_version_ids", ())
        if media:
            # UUID selects the exact immutable version (including older active
            # versions); filename selects only an active asset's current version.
            qs = MediaSelector.versions(workspace_id, include_archived=False).filter(
                Q(asset__campaign_id=job.campaign_id) | Q(asset__campaign__isnull=True),
                blob__kind__in=["image", "video"],
            )
            ids = {v for token in media if (v := as_uuid(token)) is not None}
            names = {str(token).strip().lower() for token in media if as_uuid(token) is None}
            match = Q(pk__in=ids) | Q(revision=F("asset__latest_revision"), import_filename__in=names)
            candidates = defaultdict(set)
            for version in qs.annotate(import_filename=Lower("original_filename")).filter(match).order_by("pk"):
                if version.pk in ids:
                    candidates[str(version.pk)].add(version.pk)
                if version.revision == version.asset.latest_revision and version.import_filename in names:
                    candidates[version.import_filename].add(version.pk)
            result["media_version_ids"] = candidates
        return result

    @staticmethod
    def resolve(references, field, token):
        if token is None:
            return None
        parsed = as_uuid(token)
        key = str(parsed) if parsed else str(token).strip().lower()
        matches = references.get(field, {}).get(key, set())
        if len(matches) != 1:
            raise ValidationError({field: "Reference is missing, unavailable, or ambiguous. Use its UUID."})
        return next(iter(matches))
