MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_EXPANDED_BYTES = 100 * 1024 * 1024
MAX_ZIP_ENTRIES = 2000
MAX_SHEETS = 20
MAX_ROWS = 2000
MAX_COLUMNS = 100
MAX_CELLS = 100_000
MAX_SHEET_SCAN_ROWS = MAX_ROWS + 25
MAX_HEADER_SCAN = 20
MAX_HEADER_LENGTH = 255
MAX_CELL_LENGTH = 50_000
MAX_PAYLOAD_BYTES = 20 * 1024 * 1024
MAX_ERROR_LENGTH = 1000
DB_BATCH_SIZE = 200
EXECUTION_BATCH_SIZE = 50
BACKGROUND_THRESHOLD = 100
PAGE_SIZE = 30
MAX_PAGE_SIZE = 100

# The destination campaign is selected once, not taken from arbitrary cells.
CONTENT_FIELDS = frozenset({
    "title", "topic", "description", "copy", "creative_instructions", "cta",
    "destination_url", "utm_url", "hashtags", "internal_notes", "publication_at",
    "platform_id", "content_format_id", "assignee_id", "related_task_id",
    "status", "media_version_ids", "record_id",
})
TASK_FIELDS = frozenset({
    "title", "description", "priority", "estimated_hours", "actual_hours",
    "due_at", "assignee_id", "required_skill_id", "record_id",
})
CONTENT_ALIASES = {
    "name": "title", "post title": "title", "caption": "copy", "copywriting": "copy",
    "date": "publication_at", "publication date": "publication_at", "post date": "publication_at",
    "platform": "platform_id", "format": "content_format_id", "content format": "content_format_id",
    "assignee": "assignee_id", "assigned to": "assignee_id",
    "visual": "media_version_ids", "media": "media_version_ids", "media versions": "media_version_ids",
    "post id": "record_id", "id": "record_id", "record id": "record_id",
    "дата": "publication_at", "заглавие": "title", "копирайтинг": "copy",
    "платформа": "platform_id", "формат": "content_format_id", "визия": "media_version_ids",
}
TASK_ALIASES = {
    "name": "title", "task": "title", "task title": "title", "deadline": "due_at",
    "due date": "due_at", "assignee": "assignee_id", "assigned to": "assignee_id",
    "skill": "required_skill_id", "required skill": "required_skill_id",
    "task id": "record_id", "id": "record_id", "record id": "record_id",
    "задача": "title", "краен срок": "due_at", "заглавие": "title",
}
DATE_FORMATS = {
    "iso": None, "dmy_dot": "%d.%m.%Y", "dmy_slash": "%d/%m/%Y", "mdy_slash": "%m/%d/%Y",
}
CSV_DELIMITERS = (",", ";", "\t", "|")
CSV_ENCODINGS = ("utf-8-sig", "utf-8", "cp1251")
