from django.db import models


class ImportTarget(models.TextChoices):
    CONTENT = "content", "Content / posting plan"
    TASKS = "tasks", "Campaign tasks"
    DOCUMENT_ROWS = "document_rows", "Document table rows"


class ImportStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    INVALID = "invalid", "Validation errors"
    READY = "ready", "Ready"
    QUEUED = "queued", "Queued"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"


class DuplicatePolicy(models.TextChoices):
    REJECT = "reject", "Reject"
    SKIP = "skip", "Skip"
    UPDATE = "update", "Update"


class MatchMode(models.TextChoices):
    RECORD_ID = "record_id", "Existing record UUID"
    TITLE = "title", "Title within campaign"
    TABLE_COLUMN = "table_column", "Exact table column value"


class ImportAction(models.TextChoices):
    CREATE = "create", "Create"
    UPDATE = "update", "Update"
    SKIP = "skip", "Skip"
    ERROR = "error", "Error"
