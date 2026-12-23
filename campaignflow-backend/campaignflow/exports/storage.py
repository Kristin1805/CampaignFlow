import hashlib
from pathlib import PurePosixPath

from django.core.files import File
from django.http import FileResponse
from rest_framework.exceptions import NotFound

from campaignflow.media.storage import private_storage
from .constants import file_size_limit, MIME_TYPES
from .exceptions import ExportLimitExceeded


def file_info(stream):
    stream.seek(0)
    sha, size = hashlib.sha256(), 0
    while chunk := stream.read(1024 * 1024):
        size += len(chunk)
        if size > file_size_limit():
            raise ExportLimitExceeded("Generated export exceeds the file size limit.")
        sha.update(chunk)
    if not size:
        raise ExportLimitExceeded("Generated file is empty.")
    stream.seek(0)
    return size, sha.hexdigest()


def store_export(job, token, stream):
    name = f"{job.workspace_id}/exports/{job.pk.hex}_{token.hex}.{job.format}"
    return private_storage().save(name, File(stream, name=PurePosixPath(name).name))


def serve_export(job):
    try:
        stream = private_storage().open(job.storage_key, "rb")
    except FileNotFoundError as exc:
        raise NotFound("Export file is no longer available.") from exc
    response = FileResponse(stream, as_attachment=True, filename=job.filename, content_type=MIME_TYPES[job.format])
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
