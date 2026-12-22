import uuid

import structlog
from django.core.files.storage import FileSystemStorage, storages
from django.http import FileResponse
from rest_framework.exceptions import NotFound

from .constants import STORAGE_ALIAS

logger = structlog.get_logger(__name__)


class PrivateMediaStorage(FileSystemStorage):
    """No direct public URLs for uploaded originals or derived previews."""

    def url(self, name):
        raise NotImplementedError("Use an authenticated media download endpoint.")


def private_storage():
    return storages[STORAGE_ALIAS]


def storage_key(workspace_id, category, suffix=""):
    return f"{workspace_id}/{category}/{uuid.uuid4().hex}{suffix}"


def cleanup(keys):
    for key in keys:
        try:
            private_storage().delete(key)
        except Exception:
            logger.exception("media_storage_cleanup_failed", storage_key=key)


def serve_version(version, mode):
    blob = version.blob
    if mode == "download":
        key, filename, mime = blob.storage_key, version.original_filename, "application/octet-stream"
    elif mode == "thumbnail":
        key, filename, mime = blob.thumbnail_key, "thumbnail.jpg", "image/jpeg"
    elif mode == "preview":
        key, filename, mime = blob.preview_key or blob.thumbnail_key, "preview.mp4" if blob.preview_key else "preview.jpg", "video/mp4" if blob.preview_key else "image/jpeg"
    else:
        raise NotFound("File not found.")
    if not key:
        raise NotFound("Preview not available.")
    try:
        stream = private_storage().open(key, "rb")
    except FileNotFoundError as exc:
        raise NotFound("File not found.") from exc
    response = FileResponse(stream, as_attachment=(mode == "download"), filename=filename, content_type=mime)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response
