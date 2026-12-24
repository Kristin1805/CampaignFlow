import hashlib
from django.core.files import File
from django.http import FileResponse
from django.utils import timezone
from rest_framework.exceptions import NotFound
from campaignflow.media.storage import private_storage
from .constants import MIME_TYPES, MAX_FILE_BYTES
from .exceptions import ReportLimitExceeded
from .enums import ReportStatus


def store(run, claim, stream):
    digest = hashlib.sha256()
    size = 0
    stream.seek(0)
    while chunk := stream.read(1024 * 1024):
        size += len(chunk)
        if size > MAX_FILE_BYTES:
            raise ReportLimitExceeded("Report file too large.")
        digest.update(chunk)
    stream.seek(0)
    key = f"{run.workspace_id}/reports/{run.pk}_{claim}.{run.format}"
    return private_storage().save(key, File(stream)), size, digest.hexdigest()


def serve(run):
    if run.status != ReportStatus.READY or not run.storage_key or not run.expires_at or run.expires_at <= timezone.now():
        raise NotFound("Report file is not available.")
    try:
        stream = private_storage().open(run.storage_key, "rb")
    except FileNotFoundError as exc:
        raise NotFound("Report file is not available.") from exc
    response = FileResponse(stream, as_attachment=True, filename=f"report-{run.pk}.{run.format}", content_type=MIME_TYPES[run.format])
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
