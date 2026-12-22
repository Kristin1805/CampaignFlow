import os
import subprocess
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

import structlog
from django.core.files import File
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps

from .constants import PREVIEW_LEASE_SECONDS, PREVIEW_MAX_ATTEMPTS, MAX_IMAGE_PIXELS, MAX_FILE_BYTES
from .enums import MediaKind, PreviewStatus
from .models import MediaBlob
from .storage import private_storage, storage_key, cleanup

logger = structlog.get_logger(__name__)


def claim(blob_id):
    with transaction.atomic():
        blob = MediaBlob.objects.select_for_update().filter(pk=blob_id).first()
        if blob is None or blob.preview_status in (PreviewStatus.READY, PreviewStatus.NOT_REQUIRED):
            return None
        expired = timezone.now() - timedelta(seconds=PREVIEW_LEASE_SECONDS)
        if blob.preview_status == PreviewStatus.PROCESSING and blob.preview_started_at and blob.preview_started_at > expired:
            return None
        if blob.preview_attempts >= PREVIEW_MAX_ATTEMPTS:
            if blob.preview_status == PreviewStatus.PROCESSING:
                blob.preview_status = PreviewStatus.FAILED
                blob.preview_error = "Preview retry limit reached."
                blob.preview_token = None
                blob.preview_started_at = None
                blob.save(update_fields=["preview_status", "preview_error", "preview_token", "preview_started_at"])
            return None
        blob.preview_status = PreviewStatus.PROCESSING
        blob.preview_token = uuid.uuid4()
        blob.preview_started_at = timezone.now()
        blob.preview_attempts += 1
        blob.preview_error = ""
        blob.save(update_fields=["preview_status", "preview_token", "preview_started_at", "preview_attempts", "preview_error"])
        return blob


def _ffmpeg(*args):
    subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
         "-protocol_whitelist", "file,pipe", "-threads", "2", *args],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=120, check=True,
    )


def _generate(blob, directory):
    source = directory / "source"
    thumb = directory / "thumb.jpg"
    clip = directory / "preview.mp4"
    total = 0
    with private_storage().open(blob.storage_key, "rb") as stream, source.open("wb") as target:
        while chunk := stream.read(1024 * 1024):
            total += len(chunk)
            if total > blob.size or total > MAX_FILE_BYTES:
                raise ValueError("Invalid source size")
            target.write(chunk)
    if total != blob.size:
        raise ValueError("Incomplete source")
    if blob.kind == MediaKind.IMAGE:
        with Image.open(source) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError("Oversized image")
            image = ImageOps.exif_transpose(image)
            image.thumbnail((600, 600))
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                rgb = Image.new("RGB", rgba.size, "white")
                rgb.paste(rgba, mask=rgba.getchannel("A"))
                image = rgb
            else:
                image = image.convert("RGB")
            image.save(thumb, "JPEG", quality=85, optimize=True)
        return thumb, None
    _ffmpeg("-i", str(source), "-map", "0:v:0", "-frames:v", "1",
            "-vf", "scale=600:600:force_original_aspect_ratio=decrease", str(thumb))
    _ffmpeg("-i", str(source), "-map", "0:v:0", "-t", "8", "-an",
            "-vf", "scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
            "-movflags", "+faststart", "-fs", "8000000", str(clip))
    if not thumb.is_file() or not clip.is_file() or thumb.stat().st_size == 0 or clip.stat().st_size == 0:
        raise ValueError("Preview missing")
    return thumb, clip


def process_preview(blob_id):
    blob = claim(blob_id)
    if blob is None:
        return False
    keys = []
    try:
        with tempfile.TemporaryDirectory(prefix="cf-media-") as directory:
            thumb, clip = _generate(blob, Path(directory))
            for path, suffix in ((thumb, ".jpg"), (clip, ".mp4")):
                if path is None:
                    continue
                with path.open("rb") as stream:
                    keys.append(private_storage().save(storage_key(blob.workspace_id, "preview", suffix), File(stream)))
        with transaction.atomic():
            updated = MediaBlob.objects.filter(pk=blob.pk, preview_token=blob.preview_token,
                                               preview_status=PreviewStatus.PROCESSING).update(
                thumbnail_key=keys[0], preview_key=keys[1] if len(keys) > 1 else "",
                preview_status=PreviewStatus.READY, preview_token=None, preview_started_at=None,
                preview_error="",
            )
        if not updated:
            cleanup(keys)
            return False
        return True
    except Exception:
        cleanup(keys)
        MediaBlob.objects.filter(pk=blob.pk, preview_token=blob.preview_token).update(
            preview_status=PreviewStatus.FAILED, preview_token=None, preview_started_at=None,
            preview_error="Unable to generate preview.",
        )
        logger.exception("media_preview_failed", blob_id=str(blob.pk))
        return False
