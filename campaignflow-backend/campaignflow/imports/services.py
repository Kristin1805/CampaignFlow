from pathlib import PurePosixPath
from uuid import uuid4

import structlog
from django.core.files import File
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, ValidationError

from campaignflow.media.selectors import MediaSelector
from campaignflow.media.storage import private_storage, cleanup
from .constants import BACKGROUND_THRESHOLD, DB_BATCH_SIZE
from .enums import ImportTarget, ImportStatus, ImportAction
from .exceptions import ImportConflict
from .execution import ImportExecutor, RowExecutionError
from .mapping import suggested_mapping, validate_mapping, json_value
from .models import ImportJob, ImportRow
from .parsers import safe_filename, copy_source, inspect_file, read_sheet
from .permissions import ImportPermission
from .planner import ImportPlanner, plan_digest, summary, row_dict, error_detail
from .selectors import ImportSelector as S
from ..core.performance.batches import bulk_create_batched
from ..core.performance.monitoring import monitor_operation
from campaignflow.dashboard.cache import invalidate_workspace

logger = structlog.get_logger(__name__)

EDITABLE = frozenset({ImportStatus.DRAFT, ImportStatus.READY, ImportStatus.INVALID, ImportStatus.FAILED})
CANCELLABLE = EDITABLE | {ImportStatus.QUEUED}


def lock_membership(workspace_id, user):
    ImportPermission.management(workspace_id=workspace_id, user=user)
    workspace = MediaSelector.lock_workspace(workspace_id)
    member = ImportPermission.management(workspace_id=workspace_id, user=user)
    return workspace, member


def locked_destination(job, member):
    campaign = MediaSelector.lock_campaign(job.workspace_id, job.campaign_id)
    table = None
    if job.target == ImportTarget.DOCUMENT_ROWS:
        # All document mutations use Workspace -> Client -> Campaign -> Document -> Table.
        from campaignflow.documents.models import Document
        document = MediaSelector.target(Document, workspace_id=job.workspace_id, target_id=job.document_id, lock=True)
        if document.campaign_id != campaign.pk:
            raise NotFound("Document not found.")
        table = S.table(job.workspace_id, campaign.pk, job.document_id, job.table_id, lock=True)
    ImportPermission.require_target(membership=member, job=job, campaign=campaign, table=table)
    return campaign, table


def enqueue(workspace_id, job_id):
    try:
        from .tasks import execute_import_job
        execute_import_job.delay(str(workspace_id), str(job_id))
    except Exception:
        # Queued status is durable. The command can recover broker failures.
        logger.exception("import_enqueue_failed", workspace_id=str(workspace_id), job_id=str(job_id))


def log_event(event, job):
    transaction.on_commit(lambda: logger.info(event, workspace_id=str(job.workspace_id),
                                               job_id=str(job.pk), target=job.target, status=job.status), robust=True)


class ImportService:
    @staticmethod
    def upload(*, workspace_id, user, file, campaign_id, target, document_id=None, table_id=None):
        ImportPermission.management(workspace_id=workspace_id, user=user)
        name, file_type = safe_filename(file.name)
        if (target == ImportTarget.DOCUMENT_ROWS) != (document_id is not None and table_id is not None):
            raise ValidationError({"target": "Both document_id and table_id are required for document rows."})
        if target != ImportTarget.DOCUMENT_ROWS and (document_id is not None or table_id is not None):
            raise ValidationError({"target": "Document IDs are not allowed for this target."})
        if target not in ImportTarget.values:
            raise ValidationError({"target": "Unsupported import target."})
        keys = []
        file.seek(0)
        with copy_source(file) as (source, checksum, size):
            sheets = inspect_file(source, file_type)
            if not sheets:
                raise ValidationError({"file": "No visible worksheets."})
            source.seek(0)
            try:
                # The API is explicitly non-atomic, so the file cleanup covers
                # even a commit failure at this durable transaction boundary.
                with transaction.atomic(durable=True):
                    workspace, member = lock_membership(workspace_id, user)
                    campaign = MediaSelector.lock_campaign(workspace_id, campaign_id)
                    job = ImportJob(
                        workspace=workspace, campaign=campaign, client_id=campaign.client_id, target=target,
                        document_id=document_id, table_id=table_id, source_filename=name,
                        source_sha256=checksum, source_size=size, file_type=file_type, sheets=sheets, created_by=user,
                    )
                    locked_destination(job, member)
                    key = f"{workspace_id}/imports/{uuid4().hex}.{file_type}"
                    stored_key = private_storage().save(key, File(source, name=PurePosixPath(key).name))
                    keys.append(stored_key)
                    job.source_key = stored_key
                    job.save(force_insert=True)
                    log_event("import_created", job)
                return job
            except Exception:
                cleanup(keys)
                raise

    @staticmethod
    def _read_job(job, config):
        sheet = config.get("sheet")
        if sheet is None:
            if len(job.sheets) != 1:
                raise ValidationError({"sheet": "Choose a worksheet."})
            sheet = job.sheets[0]
        if sheet not in job.sheets:
            raise ValidationError({"sheet": "Unknown worksheet."})
        config = {**config, "sheet": sheet}
        try:
            with private_storage().open(job.source_key, "rb") as stream:
                with copy_source(stream, expected_hash=job.source_sha256, expected_size=job.source_size) as (source, _, _):
                    headers, records = read_sheet(
                        source, file_type=job.file_type, sheet=sheet,
                        header_row=config.get("header_row"), delimiter=config["delimiter"], encoding=config["encoding"],
                    )
        except FileNotFoundError as exc:
            raise NotFound("Import source not found.") from exc
        return config, headers, records

    @classmethod
    def inspect(cls, *, workspace_id, user, job_id, config):
        member = ImportPermission.management(workspace_id=workspace_id, user=user)
        job = S.job(workspace_id, job_id)
        config, headers, records = cls._read_job(job, config)
        with transaction.atomic():
            workspace, member = lock_membership(workspace_id, user)
            job = S.job(workspace_id, job_id, lock=True)
            _, table = locked_destination(job, member)
            return {
                "sheet": config["sheet"], "headers": headers, "row_count": len(records),
                "suggested_mapping": suggested_mapping(job.target, headers, table),
                "sample": [{"row_number": number, "values": values, "errors": errors} for number, values, errors in records[:10]],
            }

    @classmethod
    @monitor_operation("imports.validate")
    def validate(cls, *, workspace_id, user, job_id, expected_revision, config):
        ImportPermission.management(workspace_id=workspace_id, user=user)
        job = S.job(workspace_id, job_id)
        if job.preview_revision != expected_revision or job.status not in EDITABLE:
            raise ImportConflict()
        config, headers, records = cls._read_job(job, config)
        with transaction.atomic():
            workspace, member = lock_membership(workspace_id, user)
            job = S.job(workspace_id, job_id, lock=True)
            if job.preview_revision != expected_revision or job.status not in EDITABLE:
                raise ImportConflict()
            if job.preview_revision >= 20:
                raise ValidationError({"preview_revision": "Maximum 20 previews per job. Create a new import job."})
            _, table = locked_destination(job, member)
            config["mapping"] = validate_mapping(job.target, headers, config, table)
            config = json_value(config)
            rows = ImportPlanner.prepare(job=job, workspace=workspace, membership=member, config=config, records=records, table=table)
            schema_revision = table.schema_revision if table is not None else None
            counts = summary(rows)
            job.preview_revision += 1
            job.config = config
            job.target_schema_revision = schema_revision
            job.plan_digest = plan_digest(config, schema_revision, rows)
            job.summary = counts
            job.status = ImportStatus.INVALID if counts["error"] else ImportStatus.READY
            job.error = ""
            job.executed_by = None
            job.queued_at = None
            job.finished_at = None
            bulk_create_batched(ImportRow,
                                (ImportRow(job=job, preview_revision=job.preview_revision, **row_dict(row)) for row in
                                 rows), batch_size=DB_BATCH_SIZE)
            job.save(update_fields=["preview_revision", "config", "target_schema_revision", "plan_digest",
                                    "summary", "status", "error", "executed_by", "queued_at", "finished_at", "updated_at"])
            log_event("import_validated", job)
            return job

    @classmethod
    def schedule(cls, *, workspace_id, user, job_id, expected_revision, background=False):
        with transaction.atomic():
            _, member = lock_membership(workspace_id, user)
            job = S.job(workspace_id, job_id, lock=True)
            if job.preview_revision != expected_revision or expected_revision < 1:
                raise ImportConflict()
            if job.status in (ImportStatus.COMPLETED, ImportStatus.QUEUED):
                return job
            if job.status != ImportStatus.READY or job.summary.get("error"):
                raise ImportConflict("Validate and correct all errors before executing.")
            locked_destination(job, member)
            job.status = ImportStatus.QUEUED
            job.executed_by = user
            job.queued_at = timezone.now()
            job.finished_at = None
            job.error = ""
            job.save(update_fields=["status", "executed_by", "queued_at", "finished_at", "error", "updated_at"])
            background = background or job.summary.get("total", 0) > BACKGROUND_THRESHOLD
            log_event("import_queued", job)
            if background:
                transaction.on_commit(lambda: enqueue(workspace_id, job_id), robust=True)
        # Synchronous execution uses a separate durable transaction. The API
        # is non-atomic; nested usage leaves the job queued for the worker.
        if not background and not transaction.get_connection().in_atomic_block:
            return cls.run_queued(workspace_id=workspace_id, job_id=job_id)
        if not background:
            transaction.on_commit(lambda: enqueue(workspace_id, job_id), robust=True)
        return job

    @classmethod
    @monitor_operation("imports.run_queued")
    def run_queued(cls, *, workspace_id, job_id):
        # Only worker/internal usage. All data writes and completed state share
        # one transaction; worker crash -> DB rollback -> job remains queued.
        with transaction.atomic():
            workspace = MediaSelector.lock_workspace(workspace_id)
            job = S.job(workspace_id, job_id, lock=True)
            if job.status != ImportStatus.QUEUED:
                return job
            try:
                with transaction.atomic():
                    member = ImportPermission.management(workspace_id=workspace_id, user=job.executed_by)
                    campaign, table = locked_destination(job, member)
                    if table is not None and table.schema_revision != job.target_schema_revision:
                        raise ImportConflict("Document table schema changed.")
                    saved = list(S.rows(job))
                    if not saved or len(saved) != job.summary.get("total"):
                        raise ImportConflict("Stored preview is incomplete.")
                    if any(row.errors or row.action == ImportAction.ERROR for row in saved):
                        raise ImportConflict("Stored preview has validation errors.")
                    previous = [dict(row_number=r.row_number, raw_values=r.raw_values, payload=r.payload,
                                     action=r.action, match_key=r.match_key, target_id=r.target_id,
                                     expected_version=r.expected_version, errors=r.errors) for r in saved]
                    if plan_digest(job.config, job.target_schema_revision, previous) != job.plan_digest:
                        raise ImportConflict("Stored preview integrity check failed.")
                    current = ImportPlanner.prepare(
                        job=job, workspace=workspace, membership=member, config=job.config,
                        records=[(r.row_number, r.raw_values, {}) for r in saved], table=table, lock=True,
                    )
                    if plan_digest(job.config, job.target_schema_revision, current) != job.plan_digest:
                        raise ImportConflict("Destination, match, or reference changed. Validate again.")
                    changes = ImportExecutor.execute(
                        job=job, workspace=workspace, membership=member, campaign=campaign,
                        table=table, rows=saved, user=job.executed_by,
                    )
                    ImportRow.objects.bulk_update(changes, ["result_id"], batch_size=DB_BATCH_SIZE)
                invalidate_workspace(workspace_id)
                job.status = ImportStatus.COMPLETED
                job.summary = {**job.summary, "imported": len(changes)}
                job.error = ""
            except RowExecutionError as exc:
                job.status = ImportStatus.FAILED
                job.error = "One or more rows failed during execution. No records were imported."
                job.summary = {**job.summary, "imported": 0, "execution_error": {
                    "rows": exc.rows, "detail": json_value(exc.detail),
                }}
            except (APIException, DjangoValidationError) as exc:
                job.status = ImportStatus.FAILED
                job.error = "Import could not be committed. No records were imported."
                job.summary = {**job.summary, "imported": 0, "execution_error": error_detail(exc)}
            except Exception:
                logger.exception("import_execution_failed", workspace_id=str(workspace_id), job_id=str(job_id))
                job.status = ImportStatus.FAILED
                job.error = "Unexpected import failure. No records were imported."
                job.summary = {**job.summary, "imported": 0}
            job.finished_at = timezone.now()
            job.save(update_fields=["status", "summary", "error", "finished_at", "updated_at"])
            log_event("import_finished", job)
            return job

    @staticmethod
    @transaction.atomic
    def cancel(*, workspace_id, user, job_id, expected_revision):
        _, member = lock_membership(workspace_id, user)
        job = S.job(workspace_id, job_id, lock=True)
        if job.preview_revision != expected_revision:
            raise ImportConflict()
        if job.status == ImportStatus.CANCELLED:
            return job
        if job.status not in CANCELLABLE:
            raise ImportConflict("Completed imports cannot be cancelled.")
        job.status = ImportStatus.CANCELLED
        job.cancelled_by = user
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "cancelled_by", "finished_at", "updated_at"])
        log_event("import_cancelled", job)
        return job
