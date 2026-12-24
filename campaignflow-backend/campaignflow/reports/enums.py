from django.db import models


class ReportType(models.TextChoices):
    CAMPAIGN = "campaign", "Campaign performance"
    CLIENT = "client", "Client report"
    TEAM = "team", "Team performance"
    CONTENT = "content", "Content performance"
    FINANCE = "finance", "Financial report"
    APPROVAL = "approval", "Approval report"
    WORKSPACE = "workspace", "Workspace overview"


class ReportAudience(models.TextChoices):
    INTERNAL = "internal", "Internal"
    CLIENT = "client", "Client-facing"


class ReportSection(models.TextChoices):
    CAMPAIGNS = "campaigns", "Campaigns"
    TASKS = "tasks", "Tasks"
    CONTENT = "content", "Content"
    DOCUMENTS = "documents", "Documents"
    APPROVALS = "approvals", "Approvals"
    TEAM = "team", "Team workload"
    FINANCE = "finance", "Finance"
    PERFORMANCE = "performance", "Marketing performance"


class ReportFormat(models.TextChoices):
    PDF = "pdf", "PDF"
    XLSX = "xlsx", "Excel"
    CSV = "csv", "CSV"


class ReportStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    READY = "ready", "Ready"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"
    EXPIRED = "expired", "File expired"


class ReportFrequency(models.TextChoices):
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class PeriodMode(models.TextChoices):
    PREVIOUS_PERIOD = "previous_period", "Previous complete calendar period"
    ROLLING_DAYS = "rolling_days", "Previous N complete days"


class AttemptStatus(models.TextChoices):
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"
    LEASE_EXPIRED = "lease_expired", "Lease expired"
