import hashlib
import re
import unicodedata
import zipfile
from pathlib import PurePosixPath

from rest_framework.exceptions import ValidationError

from .constants import MAX_FILE_BYTES, MAX_IMAGE_PIXELS, MAX_SLOT, MAX_CONTENT_MEDIA, SUPPORTED_FILES
from .enums import MediaKind


NAME_PATTERN = re.compile(
    r"(?:(?P<carousel>carousel)_post(?P<carousel_number>[1-9][0-9]{0,4})\.(?P<slide>[1-9][0-9]?)|"
    r"(?:(?P<format>reel|story)_)?post(?P<number>[1-9][0-9]{0,4}))",
    re.IGNORECASE | re.ASCII,
)


def parse_mapping_name(filename):
    match = NAME_PATTERN.fullmatch(PurePosixPath(filename).stem)
    if not match:
        return None
    data = match.groupdict()
    number = int(data["carousel_number"] or data["number"])
    position = int(data["slide"] or 1)
    if number > MAX_SLOT or position > MAX_CONTENT_MEDIA:
        return None
    return {"number": number, "position": position,
            "format": "carousel" if data["carousel"] else (data["format"] or "post").lower()}


def validate_upload(upload):
    import magic
    from PIL import Image, UnidentifiedImageError
    import warnings

    filename = unicodedata.normalize("NFC", upload.name.replace("\\", "/").rsplit("/", 1)[-1])
    if not filename or len(filename) > 255 or any(unicodedata.category(c).startswith("C") for c in filename):
        raise ValidationError({"file": "Invalid filename."})
    ext = PurePosixPath(filename).suffix.lower()
    if ext not in SUPPORTED_FILES:
        raise ValidationError({"file": "Unsupported file extension."})
    if not 0 < upload.size <= MAX_FILE_BYTES:
        raise ValidationError({"file": "File must be between 1 byte and 250 MiB."})
    mime, kind = SUPPORTED_FILES[ext]
    upload.seek(0)
    detected = magic.from_buffer(upload.read(65536), mime=True)
    upload.seek(0)
    office = ext in (".docx", ".xlsx")
    if detected != mime and not (ext == ".csv" and detected == "text/csv") and not (office and detected == "application/zip"):
        raise ValidationError({"file": "Detected file type does not match the extension."})
    if office:
        try:
            with zipfile.ZipFile(upload) as archive:
                members = archive.infolist()
                names = {item.filename for item in members}
                main = "word/document.xml" if ext == ".docx" else "xl/workbook.xml"
                other = "xl/workbook.xml" if ext == ".docx" else "word/document.xml"
                if (len(members) > 10000 or len(names) != len(members)
                        or sum(item.file_size for item in members) > 500 * 1024 * 1024
                        or "[Content_Types].xml" not in names or main not in names or other in names
                        or any(name.startswith("/") or ".." in PurePosixPath(name).parts or "\\" in name
                               or "vbaproject" in name.lower() for name in names)
                        or any(item.flag_bits & 1 for item in members)):
                    raise ValueError("Unsafe or invalid Office container")
        except (ValueError, OSError, zipfile.BadZipFile) as exc:
            raise ValidationError({"file": "Invalid or unsupported Office document."}) from exc
    if kind == MediaKind.IMAGE:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(upload) as image:
                    if image.width * image.height > MAX_IMAGE_PIXELS:
                        raise ValueError("Too many pixels")
                    image.verify()
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombWarning, Image.DecompressionBombError) as exc:
            raise ValidationError({"file": "Invalid or oversized image."}) from exc
    upload.seek(0)
    digest = hashlib.sha256()
    size = 0
    for chunk in upload.chunks():
        size += len(chunk)
        if size > MAX_FILE_BYTES:
            raise ValidationError({"file": "File exceeds upload limit."})
        digest.update(chunk)
    upload.seek(0)
    if size != upload.size or size == 0:
        raise ValidationError({"file": "Invalid file size."})
    return {"filename": filename, "mime_type": mime, "kind": kind, "size": size, "sha256": digest.hexdigest()}
