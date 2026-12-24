import tempfile
import uuid
from datetime import timedelta
import structlog
from celery.exceptions import SoftTimeLimitExceeded
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound
from campaignflow.media.storage import private_storage
from campaignflow.exports.exceptions import ExportLimitExceeded
from .builder import ReportBuilder
from .constants import *
from .enums import AttemptStatus
from .exceptions import ReportLimitExceeded
from .models import ReportRun, ReportAttempt, ReportSnapshot, ReportRunCampaign
from .selectors import ReportSelector as S
from .services import emit_report_events
from .storage import store
from .renderers import render
from .utils import fingerprint, retry_delay

logger = structlog.get_logger(__name__)


class ReportJobService:
    @staticmethod
    @transaction.atomic
    def claim():
        run = S.next_run()
        if run is None:
            return None
        token = uuid.uuid4()
        now = timezone.now()
        run.status, run.claim_id, run.lease_until = ReportStatus.RUNNING, token, now + timedelta(seconds=LEASE_SECONDS)
        run.attempts += 1
        run.cycle_attempts += 1
        run.progress = max(20, run.progress)
        run.save(update_fields=["status", "claim_id", "lease_until", "attempts", "cycle_attempts", "progress", "updated_at"])
        ReportAttempt.objects.create(run=run, claim_id=token, number=run.attempts)
        return run.pk, token

    @staticmethod
    def locked_claim(pk, token):
        return ReportRun.objects.select_for_update(of=("self",)).filter(pk=pk, status=ReportStatus.RUNNING, claim_id=token, lease_until__gte=timezone.now()).first()

    @staticmethod
    def authorize(run):
        member = S.manager(run.workspace_id, run.requested_by_id)
        if member is None or not S.valid_scope(member.workspace, run.client_id, run.campaign_id) or not S.runs(run.workspace_id).filter(pk=run.pk).exists():
            raise PermissionDenied("Report scope or requester no longer eligible.")
        return member

    @classmethod
    @transaction.atomic
    def capture(cls, pk, token):
        # A stable PostgreSQL snapshot for every aggregate in this report.
        # This method is an independent transaction in the worker.
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        run = cls.locked_claim(pk, token)
        if run is None:
            return None
        member = cls.authorize(run)
        snapshot = ReportSnapshot.objects.filter(run=run).first()
        if snapshot is None:
            payload, campaign_ids = ReportBuilder(run, member).build()
            snapshot = ReportSnapshot.objects.create(run=run, payload=payload, sha256=fingerprint(payload))
            ReportRunCampaign.objects.bulk_create([ReportRunCampaign(run=run, campaign_id=pk) for pk in campaign_ids], batch_size=500)
        elif fingerprint(snapshot.payload) != snapshot.sha256:
            raise ValidationError("Report snapshot checksum mismatch.")
        run.progress = 45
        run.lease_until = timezone.now()+timedelta(seconds=LEASE_SECONDS)
        run.save(update_fields=["progress", "lease_until", "updated_at"])
        return run, snapshot.payload

    @classmethod
    @transaction.atomic
    def publish(cls, pk, token, key, size, digest):
        run = cls.locked_claim(pk, token)
        if run is None:
            return False
        cls.authorize(run)
        now = timezone.now()
        run.status, run.progress, run.finished_at = ReportStatus.READY, 100, now
        run.storage_key, run.file_size, run.file_sha256 = key, size, digest
        run.expires_at = now + timedelta(days=DEFAULT_FILE_RETENTION_DAYS)
        run.claim_id, run.lease_until, run.error_code = None, None, ""
        run.save(update_fields=["status", "progress", "finished_at", "storage_key", "file_size", "file_sha256", "expires_at", "claim_id", "lease_until", "error_code", "updated_at"])
        ReportAttempt.objects.filter(run=run, claim_id=token, status=AttemptStatus.RUNNING).update(status=AttemptStatus.SUCCEEDED, finished_at=now)
        emit_report_events(run)
        return True

    @classmethod
    def fail_locked(cls, run, token, code, terminal=False, lease=False):
        now = timezone.now()
        ReportAttempt.objects.filter(run=run, claim_id=token, status=AttemptStatus.RUNNING).update(status=AttemptStatus.LEASE_EXPIRED if lease else AttemptStatus.FAILED, finished_at=now, error_code=code)
        run.claim_id, run.lease_until, run.error_code = None, None, code
        if terminal or run.cycle_attempts >= MAX_ATTEMPTS:
            run.status, run.finished_at = ReportStatus.FAILED, now
        else:
            run.status, run.available_at = ReportStatus.QUEUED, now+retry_delay(run.cycle_attempts)
        run.save(update_fields=["status", "finished_at", "available_at", "claim_id", "lease_until", "error_code", "updated_at"])
        if run.status == ReportStatus.FAILED:
            emit_report_events(run)

    @classmethod
    @transaction.atomic
    def fail(cls, pk, token, code, terminal=False):
        run = cls.locked_claim(pk, token)
        if run:
            cls.fail_locked(run, token, code, terminal=terminal)

    @classmethod
    @transaction.atomic
    def reap_one(cls):
        run = ReportRun.objects.filter(status=ReportStatus.RUNNING, lease_until__lt=timezone.now()).order_by("lease_until", "pk").select_for_update(skip_locked=True, of=("self",)).first()
        if run is None:
            return False
        cls.fail_locked(run, run.claim_id, "lease_expired", lease=True)
        return True

    @staticmethod
    def discard(key):
        if key and not ReportRun.objects.filter(storage_key=key).exists():
            private_storage().delete(key)

    @classmethod
    def process_one(cls):
        claim = cls.claim()
        if claim is None:
            return False
        pk, token = claim
        key = None
        try:
            captured = cls.capture(pk, token)
            if captured is None:
                return True
            run, payload = captured
            with tempfile.SpooledTemporaryFile(max_size=4*1024*1024, mode="w+b") as output:
                render(output, payload, run.format)
                key, size, digest = store(run, token, output)
            if not cls.publish(pk, token, key, size, digest):
                cls.discard(key)
            logger.info("report_job_processed", report_id=str(pk))
        except Exception as exc:
            logger.exception("report_job_failed", report_id=str(pk), error_type=type(exc).__name__)
            terminal = isinstance(exc, (ReportLimitExceeded, ExportLimitExceeded, ValidationError, PermissionDenied, NotFound))
            code = "generation_limit" if isinstance(exc, (ReportLimitExceeded, ExportLimitExceeded)) else "scope_or_configuration" if terminal else "generation_failed"
            try:
                cls.fail(pk, token, code, terminal)
            finally:
                if key:
                    try:
                        cls.discard(key)
                    except Exception:
                        logger.exception("report_file_cleanup_failed", report_id=str(pk))
            if isinstance(exc, SoftTimeLimitExceeded):
                raise
        return True

    @classmethod
    def process(cls):
        for _ in range(50):
            if not cls.reap_one():
                break
        count = 0
        for _ in range(WORKER_BATCH):
            if not cls.process_one():
                break
            count += 1
        return count

    @staticmethod
    @transaction.atomic
    def mark_expired():
        ids = list(ReportRun.objects.filter(status=ReportStatus.READY, expires_at__lte=timezone.now()).order_by("expires_at", "id").select_for_update(skip_locked=True, of=("self",)).values_list("pk", flat=True)[:100])
        ReportRun.objects.filter(pk__in=ids).update(status=ReportStatus.EXPIRED, updated_at=timezone.now())
        return len(ids)

    @classmethod
    def expire_files(cls):
        cls.mark_expired()
        count = 0
        for pk, key in list(ReportRun.objects.filter(status=ReportStatus.EXPIRED).exclude(storage_key="").order_by("expires_at", "id").values_list("pk", "storage_key")[:100]):
            try:
                private_storage().delete(key)
                ReportRun.objects.filter(pk=pk, status=ReportStatus.EXPIRED, storage_key=key).update(storage_key="", updated_at=timezone.now())
                count += 1
            except Exception:
                logger.exception("report_retention_cleanup_failed", report_id=str(pk))
        return count
