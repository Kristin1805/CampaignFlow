from datetime import timedelta
from tempfile import TemporaryFile
from uuid import uuid4
from zoneinfo import ZoneInfo

import structlog
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from campaignflow.media.selectors import MediaSelector
from campaignflow.media.storage import private_storage

from .constants import MAX_ACTIVE_JOBS, MAX_ATTEMPTS, LEASE_SECONDS, record_limit, MAX_CELLS
from .enums import ExportFormat, ExportStatus as S, ExportType as T
from .exceptions import ExportLimitExceeded, ExportNotReady, ExportExpired, ExportStateConflict, LeaseLost
from .generators.csv import CSVExportGenerator
from .generators.excel import ExcelExportGenerator
from .models import ExportJob
from .permissions import ExportPermission
from .providers.registry import ExportProviderRegistry
from .selectors import ExportSelector as Selector
from .serializers import validate_filters
from .storage import file_info, store_export, serve_export
from .utils import fingerprint, json_safe
from ..core.performance.monitoring import monitor_operation

logger = structlog.get_logger(__name__)
TERMINAL = frozenset({S.COMPLETED, S.FAILED, S.CANCELLED, S.EXPIRED})
SYNC_MAX_ROWS = 1000


def log_event(event, job):
    transaction.on_commit(lambda: logger.info(event, workspace_id=str(job.workspace_id), job_id=str(job.pk), status=job.status), robust=True)


def enqueue(workspace_id, job_id):
    try:
        from .tasks import generate_export_job
        generate_export_job.delay(str(workspace_id), str(job_id))
    except Exception:
        # The durable pending job is recoverable by process_export_jobs.
        logger.exception("export_enqueue_failed", workspace_id=str(workspace_id), job_id=str(job_id))


def lock_membership(workspace_id, user):
    ExportPermission.management(workspace_id=workspace_id, user=user)
    workspace = MediaSelector.lock_workspace(workspace_id)
    return workspace, ExportPermission.management(workspace_id=workspace_id, user=user)


def validate_limits(sheets):
    if sum(sheet.count for sheet in sheets) > record_limit() or sum((sheet.count + 1) * len(sheet.columns) for sheet in sheets) > MAX_CELLS:
        raise ExportLimitExceeded("Reduce the filters or select fewer columns/worksheets.")


def remember_scope(manifest, campaign_id, client_id):
    key, value = str(campaign_id), str(client_id) if client_id is not None else None
    if key in manifest and manifest[key] != value:
        raise ExportStateConflict("A campaign changed client. Request a new export.")
    manifest[key] = value


class ExportService:
    @classmethod
    def create(cls, *, workspace_id, user, data):
        data = dict(data)
        background = data.pop("background", True)
        request_key = data.pop("request_key")
        digest = fingerprint(data)
        with transaction.atomic():
            workspace, membership = lock_membership(workspace_id, user)
            existing = Selector.jobs(workspace_id, user).filter(request_key=request_key).first()
            if existing is not None:
                if existing.request_digest != digest:
                    raise ExportStateConflict("This request key belongs to a different export configuration.")
                return existing
            if Selector.active_count(workspace_id) >= MAX_ACTIVE_JOBS:
                raise ExportLimitExceeded("Too many pending or processing exports in this workspace.")
            campaign_id, client_id = data.get("campaign_id"), data.get("client_id")
            Selector.validate_scope(workspace, campaign_id=campaign_id, client_id=client_id)
            manifest = {}
            if campaign_id:
                campaign = Selector.campaigns(workspace, campaign_id=campaign_id, client_id=client_id).values("pk", "client_id").get()
                client_id = campaign["client_id"]
                remember_scope(manifest, campaign_id, client_id)
            sheets, specs = [], []
            for incoming in data["worksheets"]:
                spec = dict(incoming)
                filters = dict(spec["filters"])
                # Freeze relative day/week/month selection at request time.
                if spec["export_type"] in (T.POSTING_PLAN, T.CONTENT_CALENDAR) and filters.get("view") in ("day", "week", "month") and "reference_date" not in filters:
                    filters["reference_date"] = timezone.localdate(timezone=ZoneInfo(workspace.timezone))
                spec["filters"] = filters
                provider = ExportProviderRegistry.get(workspace=workspace, membership=membership, spec=spec, campaign_id=campaign_id, client_id=client_id)
                if provider.table is not None:
                    spec["schema_revision"] = provider.table.schema_revision
                    spec["document_campaign_id"] = str(provider.table.document.campaign_id)
                    remember_scope(manifest, provider.table.document.campaign_id, provider.table.document.campaign.client_id)
                prepared = provider.prepare()
                spec["columns"] = [column.key for column in prepared.columns]
                spec["name"] = prepared.name
                specs.append(spec)
                sheets.append(prepared)
            validate_limits(sheets)
            estimate = sum(sheet.count for sheet in sheets)
            job = ExportJob.objects.create(workspace=workspace, requested_by=user, campaign_id=campaign_id, client_id=client_id, request_key=request_key, request_digest=digest, format=data["format"], config=json_safe({"worksheets": specs, "delimiter": data["delimiter"]}), timezone_name=workspace.timezone, expiry_hours=data["expiry_hours"], rows_estimated=estimate, scope_manifest=manifest)
            log_event("export_created", job)
            background = background or estimate > SYNC_MAX_ROWS
            if background:
                transaction.on_commit(lambda: enqueue(workspace_id, job.pk), robust=True)
        if not background and not transaction.get_connection().in_atomic_block:
            return cls.run_queued(workspace_id=workspace_id, job_id=job.pk)
        if not background:
            transaction.on_commit(lambda: enqueue(workspace_id, job.pk), robust=True)
        return job

    @staticmethod
    @transaction.atomic
    def claim(*, workspace_id, job_id):
        job = Selector.worker_job(workspace_id, job_id, lock=True)
        if job.status in TERMINAL:
            return job, None
        now = timezone.now()
        if job.status == S.PROCESSING and job.heartbeat_at and job.heartbeat_at >= now - timedelta(seconds=LEASE_SECONDS):
            return job, None
        if job.attempts >= MAX_ATTEMPTS:
            job.status, job.error, job.finished_at, job.run_token = S.FAILED, "Export retry limit reached.", now, None
            job.save(update_fields=["status", "error", "finished_at", "run_token", "updated_at"])
            return job, None
        token = uuid4()
        job.status, job.run_token, job.heartbeat_at = S.PROCESSING, token, now
        job.attempts += 1
        job.rows_processed = job.sheets_completed = 0
        job.started_at, job.finished_at, job.error = now, None, ""
        job.save(update_fields=["status", "run_token", "heartbeat_at", "attempts", "rows_processed", "sheets_completed", "started_at", "finished_at", "error", "updated_at"])
        log_event("export_claimed", job)
        return job, token

    @staticmethod
    def heartbeat(job, token, *, rows=0, sheets=0, estimate=None):
        # This update is fenced by run_token; duplicates and cancelled workers cannot publish.
        from django.db.models import F
        updates = {"heartbeat_at": timezone.now(), "updated_at": timezone.now(), "rows_processed": F("rows_processed") + rows, "sheets_completed": F("sheets_completed") + sheets}
        if estimate is not None:
            updates["rows_estimated"] = estimate
        if not ExportJob.objects.filter(pk=job.pk, workspace_id=job.workspace_id, status=S.PROCESSING, run_token=token).update(**updates):
            raise LeaseLost()
        ExportPermission.management(workspace_id=job.workspace_id, user=job.requested_by)

    @staticmethod
    @monitor_operation("exports.prepare")
    def prepare(job, membership):
        workspace = membership.workspace
        if workspace.timezone != job.timezone_name:
            raise ExportStateConflict("Workspace timezone changed. Generate a new export.")
        Selector.validate_scope(workspace, campaign_id=job.campaign_id, client_id=job.client_id)
        Selector.validate_manifest(workspace, job.scope_manifest)
        sheets = []
        for saved in job.config["worksheets"]:
            spec = dict(saved)
            spec["filters"] = validate_filters(spec["export_type"], spec["filters"])
            provider = ExportProviderRegistry.get(workspace=workspace, membership=membership, spec=spec, campaign_id=job.campaign_id, client_id=job.client_id)
            if provider.table is not None and str(provider.table.document.campaign_id) != spec["document_campaign_id"]:
                raise ExportStateConflict("Document campaign changed. Generate a new export.")
            sheets.append(provider.prepare())
        validate_limits(sheets)
        return sheets

    @staticmethod
    def validate_final_scope(job, workspace, membership, manifest):
        Selector.validate_scope(workspace, campaign_id=job.campaign_id, client_id=job.client_id)
        Selector.validate_manifest(workspace, manifest)
        if workspace.timezone != job.timezone_name:
            raise ExportStateConflict("Workspace timezone changed. Generate a new export.")
        for spec in job.config["worksheets"]:
            if spec["export_type"] == T.DOCUMENT_TABLE:
                table = Selector.table(workspace, membership, spec, job.campaign_id, job.client_id)
                if table.schema_revision != spec["schema_revision"] or str(table.document.campaign_id) != spec["document_campaign_id"]:
                    raise ExportStateConflict("Document table scope or schema changed. Generate a new export.")

    @classmethod
    @monitor_operation("exports.run_queued")
    def run_queued(cls, *, workspace_id, job_id):
        if transaction.get_connection().in_atomic_block:
            raise RuntimeError("Export generation must run outside an atomic transaction.")
        job, token = cls.claim(workspace_id=workspace_id, job_id=job_id)
        if token is None:
            return job
        key = None
        try:
            membership = ExportPermission.management(workspace_id=workspace_id, user=job.requested_by)
            sheets = cls.prepare(job, membership)
            cls.heartbeat(job, token, estimate=sum(sheet.count for sheet in sheets))
            manifest, summaries = dict(job.scope_manifest), []

            def progress(rows, sheet_finished):
                cls.heartbeat(job, token, rows=rows, sheets=int(sheet_finished))

            worksheets = [sheet.worksheet(progress, manifest, summaries) for sheet in sheets]
            with TemporaryFile(mode="w+b") as output:
                generator = ExcelExportGenerator() if job.format == ExportFormat.XLSX else CSVExportGenerator()
                extra = {"delimiter": job.config["delimiter"]} if job.format == ExportFormat.CSV else {}
                total = generator.generate(destination=output, worksheets=worksheets, timezone_name=job.timezone_name, **extra)
                cls.heartbeat(job, token)
                size, checksum = file_info(output)
                key = store_export(job, token, output)
            return cls.complete(job=job, token=token, key=key, size=size, checksum=checksum, total=total, manifest=manifest, summaries=summaries)
        except LeaseLost:
            logger.info("export_lease_lost", job_id=str(job.pk))
        except APIException as exc:
            cls.fail(job, token, str(exc.detail)[:1000])
        except Exception:
            logger.exception("export_generation_failed", workspace_id=str(workspace_id), job_id=str(job_id))
            cls.fail(job, token, "Export generation failed. Request a new export or contact an administrator.")
        finally:
            # Never delete an object after an uncertain DB commit. Unreferenced keys
            # are removed by cleanup_export_orphans instead.
            if key is not None:
                try:
                    if not ExportJob.objects.filter(pk=job.pk, storage_key=key).exists():
                        private_storage().delete(key)
                except Exception:
                    logger.exception("export_orphan_cleanup_deferred", job_id=str(job.pk))
        return Selector.worker_job(workspace_id, job_id)

    @classmethod
    @monitor_operation("exports.complete")
    def complete(cls, *, job, token, key, size, checksum, total, manifest, summaries):
        with transaction.atomic():
            workspace, membership = lock_membership(job.workspace_id, job.requested_by)
            current = Selector.worker_job(job.workspace_id, job.pk, lock=True)
            if current.status != S.PROCESSING or current.run_token != token:
                raise LeaseLost()
            cls.validate_final_scope(current, workspace, membership, manifest)
            now = timezone.now()
            current.status, current.run_token, current.finished_at = S.COMPLETED, None, now
            current.expires_at = now + timedelta(hours=current.expiry_hours)
            current.storage_key, current.file_size, current.sha256 = key, size, checksum
            current.filename = f"campaignflow-export-{current.pk}.{current.format}"
            current.rows_processed = current.rows_estimated = total
            current.sheets_completed = len(summaries)
            current.scope_manifest, current.summary = manifest, {"rows": total, "worksheets": summaries}
            current.save(update_fields=["status", "run_token", "finished_at", "expires_at", "storage_key", "file_size", "sha256", "filename", "rows_processed", "rows_estimated", "sheets_completed", "scope_manifest", "summary", "updated_at"])
            log_event("export_completed", current)
            return current

    @staticmethod
    def fail(job, token, error):
        changed = ExportJob.objects.filter(workspace_id=job.workspace_id, pk=job.pk, status=S.PROCESSING, run_token=token).update(status=S.FAILED, run_token=None, finished_at=timezone.now(), updated_at=timezone.now(), error=error[:1000])
        if changed:
            logger.warning("export_failed", workspace_id=str(job.workspace_id), job_id=str(job.pk))

    @staticmethod
    @transaction.atomic
    def cancel(*, workspace_id, user, job_id):
        _, _ = lock_membership(workspace_id, user)
        job = Selector.job(workspace_id, user, job_id, lock=True)
        if job.status == S.CANCELLED:
            return job
        if job.status not in (S.PENDING, S.PROCESSING):
            raise ExportStateConflict("Only pending or processing exports may be cancelled.")
        job.status, job.run_token, job.finished_at = S.CANCELLED, None, timezone.now()
        job.save(update_fields=["status", "run_token", "finished_at", "updated_at"])
        log_event("export_cancelled", job)
        return job

    @classmethod
    @transaction.atomic
    def download(cls, *, workspace_id, user, job_id):
        workspace, membership = lock_membership(workspace_id, user)
        job = Selector.job(workspace_id, user, job_id, lock=True)
        if job.status == S.EXPIRED or job.expires_at is not None and job.expires_at <= timezone.now():
            raise ExportExpired()
        if job.status != S.COMPLETED or not job.storage_key:
            raise ExportNotReady()
        # Revalidate scope and owner authorization at download; do not expose storage keys.
        Selector.validate_scope(workspace, campaign_id=job.campaign_id, client_id=job.client_id)
        Selector.validate_manifest(workspace, job.scope_manifest)
        for spec in job.config["worksheets"]:
            if spec["export_type"] == T.DOCUMENT_TABLE:
                table = Selector.table(workspace, membership, spec, job.campaign_id, job.client_id)
                if str(table.document.campaign_id) != spec["document_campaign_id"]:
                    raise ExportStateConflict("Document scope changed. Generate a new export.")
        return serve_export(job)

    @staticmethod
    def expire(*, workspace_id, job_id):
        # First mark unavailable durably, then delete; failed deletes remain retryable.
        with transaction.atomic():
            job = Selector.worker_job(workspace_id, job_id, lock=True)
            if job.status == S.COMPLETED and job.expires_at <= timezone.now():
                job.status = S.EXPIRED
                job.save(update_fields=["status", "updated_at"])
                log_event("export_expired", job)
            if job.status != S.EXPIRED or not job.storage_key:
                return False
            key = job.storage_key
        try:
            private_storage().delete(key)
        except FileNotFoundError:
            pass
        except Exception:
            logger.exception("export_file_cleanup_failed", job_id=str(job_id))
            return False
        ExportJob.objects.filter(workspace_id=workspace_id, pk=job_id, status=S.EXPIRED, storage_key=key).update(storage_key=None, updated_at=timezone.now())
        return True
