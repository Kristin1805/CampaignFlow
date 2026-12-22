from uuid import UUID
import json

from django.db import transaction
from rest_framework.exceptions import APIException, ValidationError
from django.core.exceptions import ValidationError as DjangoValidationError

from campaignflow.content.enums import ContentStatus
from campaignflow.content.serializers import ContentCreateSerializer, ContentUpdateSerializer
from campaignflow.content.services import ContentService
from campaignflow.documents.constants import MAX_TABLE_BULK_ROWS, MAX_TABLE_BULK_CELLS, MAX_TABLE_MUTATION_BYTES
from campaignflow.documents.services import DocumentTableService
from campaignflow.tasks.serializers import TaskCreateInputSerializer, TaskUpdateInputSerializer
from campaignflow.tasks.services import TaskService
from campaignflow.media.services import ContentMediaService

from .constants import EXECUTION_BATCH_SIZE
from .enums import ImportTarget, ImportAction
from .planner import error_detail
from .selectors import ImportSelector as S


class RowExecutionError(Exception):
    def __init__(self, rows, detail):
        self.rows = rows
        self.detail = detail
        super().__init__("Import row failed.")


def domain_data(serializer_class, payload, *, partial=False):
    serializer = serializer_class(data=payload, partial=partial)
    serializer.is_valid(raise_exception=True)
    return dict(serializer.validated_data)


def chunks(rows):
    batch, cells, size = [], 0, 2
    for row in rows:
        count = len(row.payload)
        if count > MAX_TABLE_BULK_CELLS:
            raise RowExecutionError([row.row_number], {"row": "Table cell batch limit exceeded."})
        item = row.payload if row.action == ImportAction.CREATE else {
            "row_id": row.target_id, "expected_revision": int(row.expected_version), "values": row.payload,
        }
        item_size = len(json.dumps(item, default=str).encode("utf-8")) + 2
        if item_size + 2 > MAX_TABLE_MUTATION_BYTES:
            raise RowExecutionError([row.row_number], {"row": "Table mutation payload limit exceeded."})
        if batch and (len(batch) >= min(EXECUTION_BATCH_SIZE, MAX_TABLE_BULK_ROWS)
                      or cells + count > MAX_TABLE_BULK_CELLS or size + item_size > MAX_TABLE_MUTATION_BYTES):
            yield batch
            batch, cells, size = [], 0, 2
        batch.append(row)
        cells += count
        size += item_size
    if batch:
        yield batch


class ImportExecutor:
    @classmethod
    def execute(cls, *, job, workspace, membership, campaign, table, rows, user):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Import execution requires an atomic transaction.")
        actionable = [r for r in rows if r.action in (ImportAction.CREATE, ImportAction.UPDATE)]
        if job.target == ImportTarget.DOCUMENT_ROWS:
            return cls._document_rows(job, table, actionable, user)
        # Reuse target objects and batch-load foreign references for content.
        target_ids = {row.target_id for row in actionable if row.target_id is not None}
        targets = {obj.pk: obj for obj in S.targets(job).filter(pk__in=target_ids)
                   .order_by("pk").select_for_update(of=("self",))}
        results = []
        if job.target == ImportTarget.CONTENT:
            validated = {}
            for row in actionable:
                try:
                    payload = dict(row.payload)
                    media = payload.pop("media_version_ids", None)
                    serializer = ContentCreateSerializer if row.action == ImportAction.CREATE else ContentUpdateSerializer
                    validated[row.pk] = (domain_data(serializer, payload, partial=row.action == ImportAction.UPDATE), media)
                except (APIException, DjangoValidationError) as exc:
                    raise RowExecutionError([row.row_number], error_detail(exc)) from exc
            references = ContentService.load_references(workspace=workspace, items=[data for data, _ in validated.values()])
            for row in actionable:
                try:
                    data, media = validated[row.pk]
                    if row.action == ImportAction.CREATE:
                        obj = ContentService._create_content(
                            membership=membership, campaign=campaign, user=user, data=data, references=references,
                        )
                    else:
                        obj = targets[row.target_id]
                        changed = any(getattr(obj, key) != value for key, value in data.items())
                        if changed and obj.status in (ContentStatus.APPROVED, ContentStatus.SCHEDULED):
                            if not job.config["reopen_approved"]:
                                raise ValidationError({"status": "Explicit reopening is required."})
                            obj = ContentService._change_status(
                                membership=membership, content_item=obj, user=user,
                                new_status=ContentStatus.DRAFT, comment="Reopened by authorized data import.",
                            )
                        if changed:
                            obj = ContentService._update_content(
                                membership=membership, content_item=obj, user=user, data=data, references=references,
                            )
                    if media is not None:
                        # Replaces the complete ordered association through CF-068,
                        # which advances approval_revision and supersedes old approvals.
                        ContentMediaService._replace(
                            workspace=workspace, member=membership, content=obj, user=user,
                            entries=[{"position": n, "version_id": UUID(version)} for n, version in enumerate(media, 1)],
                            expected_revision=obj.approval_revision,
                        )
                    row.result_id = obj.pk
                    results.append(row)
                except (APIException, DjangoValidationError) as exc:
                    raise RowExecutionError([row.row_number], error_detail(exc)) from exc
        else:
            for row in actionable:
                try:
                    if row.action == ImportAction.CREATE:
                        data = domain_data(TaskCreateInputSerializer, row.payload)
                        obj = TaskService.create_task(workspace=workspace, campaign=campaign, data=data, actor=user)
                    else:
                        data = domain_data(TaskUpdateInputSerializer, row.payload, partial=True)
                        obj = TaskService.update_task(workspace=workspace, task_id=row.target_id, data=data, actor=user)
                    row.result_id = obj.pk
                    results.append(row)
                except (APIException, DjangoValidationError) as exc:
                    raise RowExecutionError([row.row_number], error_detail(exc)) from exc
        return results

    @staticmethod
    def _document_rows(job, table, rows, user):
        results = []
        # Keep spreadsheet order within each group. Existing services own
        # row positions, validation, document revision and immutable history.
        for action in (ImportAction.CREATE, ImportAction.UPDATE):
            for batch in chunks([r for r in rows if r.action == action]):
                try:
                    common = {
                        "workspace_id": job.workspace_id, "document_id": job.document_id,
                        "table_id": job.table_id, "user": user,
                        "expected_schema_revision": table.schema_revision,
                    }
                    if action == ImportAction.CREATE:
                        objects = DocumentTableService.create_rows(**common, rows=[r.payload for r in batch])
                    else:
                        objects = DocumentTableService.bulk_update_rows(
                            **common, rows=[{"row_id": r.target_id, "expected_revision": int(r.expected_version), "values": r.payload} for r in batch],
                        )
                    if len(objects) != len(batch):
                        raise RuntimeError("Document row service returned an unexpected result.")
                    for row, obj in zip(batch, objects):
                        row.result_id = obj.pk
                        results.append(row)
                except (APIException, DjangoValidationError) as exc:
                    raise RowExecutionError([r.row_number for r in batch], error_detail(exc)) from exc
        return results
