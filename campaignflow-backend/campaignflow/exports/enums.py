from django.db import models


class ExportFormat(models.TextChoices):
    XLSX = "xlsx", "Excel"
    CSV = "csv", "CSV"


class ExportType(models.TextChoices):
    CAMPAIGNS = "campaigns", "Campaigns"
    TASKS = "tasks", "Campaign tasks"
    CONTENT = "content", "Content items"
    POSTING_PLAN = "posting_plan", "Posting plan"
    CONTENT_CALENDAR = "content_calendar", "Content calendar"
    DOCUMENT_TABLE = "document_table", "Document table"


class ExportStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"
    EXPIRED = "expired", "Expired"
