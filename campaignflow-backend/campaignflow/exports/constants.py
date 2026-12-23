MAX_SHEETS = 10
MAX_COLUMNS = 100
MAX_ROWS = 50_000
MAX_CELLS = 1_000_000
MAX_SELECTED_IDS = 1000
MAX_REQUEST_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 50 * 1024 * 1024
MAX_TEXT_BYTES = 100 * 1024 * 1024
MAX_ACTIVE_JOBS = 10
MAX_ATTEMPTS = 3
LEASE_SECONDS = 1800
BATCH_SIZE = 200
DEFAULT_EXPIRY_HOURS = 24 * 7
MAX_EXPIRY_HOURS = 24 * 30
MIN_EXPIRY_HOURS = 1
PAGE_SIZE = 30
MAX_PAGE_SIZE = 100
CSV_DELIMITERS = (",", ";", "\t", "|")
MIME_TYPES = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
}


def record_limit():
    from django.conf import settings
    return min(MAX_ROWS, max(1, int(getattr(settings, "EXPORT_MAX_RECORDS", MAX_ROWS))))


def file_size_limit():
    from django.conf import settings
    return min(MAX_OUTPUT_BYTES, max(1, int(getattr(settings, "EXPORT_MAX_FILE_BYTES", MAX_OUTPUT_BYTES))))
