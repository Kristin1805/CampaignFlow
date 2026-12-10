from django.db import models


class ApprovalTargetType(models.TextChoices):
    CONTENT = "content", "Content"
    DOCUMENT = "document", "Document"


class ApprovalStageType(models.TextChoices):
    INTERNAL = "internal", "Internal"
    CLIENT = "client", "Client"


class ApprovalPolicy(models.TextChoices):
    ANY = "any", "Any Reviewer"
    ALL = "all", "All Reviewers"


class ApprovalRequestStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    IN_PROGRESS = "in_progress", "In Progress"
    APPROVED = "approved", "Approved"
    CHANGES_REQUESTED = "changes_requested", "Changes Requested"
    CANCELLED = "cancelled", "Cancelled"
    SUPERSEDED = "superseded", "Superseded"


class ApprovalStageStatus(models.TextChoices):
    WAITING = "waiting", "Waiting"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    CHANGES_REQUESTED = "changes_requested", "Changes Requested"
    CANCELLED = "cancelled", "Cancelled"
    SKIPPED = "skipped", "Skipped"


class ApprovalDecisionType(models.TextChoices):
    APPROVED = "approved", "Approved"
    CHANGES_REQUESTED = "changes_requested", "Changes Requested"


class ApprovalReviewerStatus(models.TextChoices):
    WAITING = "waiting", "Waiting"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    CHANGES_REQUESTED = "changes_requested", "Changes Requested"
    CANCELLED = "cancelled", "Cancelled"
    SKIPPED = "skipped", "Skipped"