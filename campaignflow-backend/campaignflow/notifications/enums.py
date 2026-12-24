from django.db import models


class NotificationCategory(models.TextChoices):
    TASKS = "tasks", "Tasks"
    CAMPAIGNS = "campaigns", "Campaigns"
    CONTENT = "content", "Content"
    DOCUMENTS = "documents", "Documents"
    APPROVALS = "approvals", "Approvals"
    COMMENTS = "comments", "Comments and mentions"
    MEDIA = "media", "Media"
    ORGANIZATION = "organization", "Organization"
    REPORTS = "reports", "Reports"


class ResourceType(models.TextChoices):
    TASK = "task", "Task"
    CAMPAIGN = "campaign", "Campaign"
    CONTENT = "content", "Content"
    DOCUMENT = "document", "Document"
    APPROVAL = "approval", "Approval request"
    REVIEW = "review", "Review assignment"
    TASK_APPROVAL = "task_approval", "Task approval"
    COMMENT = "comment", "Comment"
    TASK_COMMENT = "task_comment", "Task comment"
    MEDIA = "media", "Media version"
    MEMBERSHIP = "membership", "Workspace membership"
    REPORT = "report", "Report"


class EventType(models.TextChoices):
    TASK_ASSIGNED = "task_assigned", "Task assigned"
    TASK_STATUS = "task_status", "Task status changed"
    TASK_DUE = "task_due", "Task deadline approaching"
    TASK_OVERDUE = "task_overdue", "Task overdue"
    CAMPAIGN_MILESTONE = "campaign_milestone", "Campaign milestone approaching"
    CAMPAIGN_OVERDUE = "campaign_overdue", "Campaign deadline passed"
    CONTENT_ASSIGNED = "content_assigned", "Content assigned"
    CONTENT_STATUS = "content_status", "Content status changed"
    CONTENT_DUE = "content_due", "Publication approaching"
    CONTENT_OVERDUE = "content_overdue", "Publication overdue"
    DOCUMENT_ASSIGNED = "document_assigned", "Document assigned"
    DOCUMENT_VERSION = "document_version", "New document version"
    APPROVAL_REQUESTED = "approval_requested", "New approval request"
    APPROVAL_REVIEW = "approval_review", "Approval stage ready for review"
    APPROVAL_DECISION = "approval_decision", "Approval decision recorded"
    APPROVAL_APPROVED = "approval_approved", "Approval completed"
    APPROVAL_CHANGES = "approval_changes", "Changes requested"
    APPROVAL_CANCELLED = "approval_cancelled", "Approval cancelled"
    APPROVAL_SUPERSEDED = "approval_superseded", "Approval outdated"
    TASK_APPROVAL_REVIEW = "task_approval_review", "Task ready for review"
    TASK_APPROVAL_RESULT = "task_approval_result", "Task approval result"
    COMMENT = "comment", "New comment"
    REPLY = "reply", "New reply"
    MENTION = "mention", "You were mentioned"
    MEDIA_READY = "media_ready", "Media preview ready"
    MEDIA_FAILED = "media_failed", "Media preview failed"
    MEMBER_JOINED = "member_joined", "Workspace member joined"
    REPORT_READY = "report_ready", "Report ready"
    REPORT_FAILED = "report_failed", "Report generation failed"


class Audience(models.TextChoices):
    INTERNAL = "internal", "Internal"
    CLIENT_ALLOWED = "client_allowed", "Authorized client reviewer allowed"
    PERSONAL = "personal", "Personal membership"


class EmailMode(models.TextChoices):
    OFF = "off", "Disabled"
    IMMEDIATE = "immediate", "Immediate"
    DAILY = "daily", "Daily digest"
    WEEKLY = "weekly", "Weekly digest"
    INVITATION = "invitation", "Invitation"


class EventStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    DONE = "done", "Processed"
    FAILED = "failed", "Failed"


class DeliveryStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    SENDING = "sending", "Sending"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"
    SUPPRESSED = "suppressed", "Suppressed"
    UNCERTAIN = "uncertain", "Delivery uncertain"


class AttemptStatus(models.TextChoices):
    STARTED = "started", "Started"
    SENT = "sent", "Sent"
    RETRY = "retry", "Retry scheduled"
    FAILED = "failed", "Failed"
    SUPPRESSED = "suppressed", "Suppressed"
    UNCERTAIN = "uncertain", "Delivery uncertain"
