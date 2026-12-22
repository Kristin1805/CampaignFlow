from .enums import MediaKind

MAX_FILES = 20
MAX_FILE_BYTES = 250 * 1024 * 1024
MAX_BATCH_BYTES = 500 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
MAX_CONTENT_MEDIA = 30
MAX_SLOT = 10000
PAGE_SIZE = 30
MAX_PAGE_SIZE = 100
PREVIEW_LEASE_SECONDS = 900
PREVIEW_MAX_ATTEMPTS = 5
STORAGE_ALIAS = "media_assets"

# Detected MIME, not the browser-provided Content-Type.
SUPPORTED_FILES = {
    ".jpg": ("image/jpeg", MediaKind.IMAGE),
    ".jpeg": ("image/jpeg", MediaKind.IMAGE),
    ".png": ("image/png", MediaKind.IMAGE),
    ".webp": ("image/webp", MediaKind.IMAGE),
    ".gif": ("image/gif", MediaKind.IMAGE),
    ".mp4": ("video/mp4", MediaKind.VIDEO),
    ".mov": ("video/quicktime", MediaKind.VIDEO),
    ".webm": ("video/webm", MediaKind.VIDEO),
    ".pdf": ("application/pdf", MediaKind.DOCUMENT),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", MediaKind.DOCUMENT),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", MediaKind.DOCUMENT),
    ".txt": ("text/plain", MediaKind.DOCUMENT),
    ".csv": ("text/plain", MediaKind.DOCUMENT),
}
