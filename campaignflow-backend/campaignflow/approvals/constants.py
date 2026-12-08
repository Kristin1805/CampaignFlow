from campaignflow.approvals.models import ApprovalStatus
from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import TaskActivityType


# Field limits
APPROVAL_MESSAGE_MAX_LENGTH = 5000


# Pagination
APPROVAL_PAGE_SIZE = 20
APPROVAL_MAX_PAGE_SIZE = 100


# Ordering
APPROVAL_DEFAULT_ORDERING = ("-created_at", "-id")


# Status groups
APPROVAL_TERMINAL_STATUSES = frozenset({
    ApprovalStatus.APPROVED,
    ApprovalStatus.CHANGES_REQUESTED,
    ApprovalStatus.CANCELLED,
})

APPROVAL_DECISION_STATUSES = frozenset({
    ApprovalStatus.APPROVED,
    ApprovalStatus.CHANGES_REQUESTED,
})


# Status transitions
APPROVAL_ALLOWED_TRANSITIONS = {
    ApprovalStatus.PENDING: APPROVAL_TERMINAL_STATUSES,
    ApprovalStatus.APPROVED: frozenset(),
    ApprovalStatus.CHANGES_REQUESTED: frozenset(),
    ApprovalStatus.CANCELLED: frozenset(),
}


# Task status integration
APPROVAL_SUBMISSION_TASK_STATUS = TaskStatus.IN_PROGRESS
APPROVAL_PENDING_TASK_STATUS = TaskStatus.IN_REVIEW


# Decision configuration
APPROVAL_DECISION_CONFIG = {
    ApprovalStatus.APPROVED: (TaskStatus.APPROVED, TaskActivityType.APPROVAL_APPROVED),
    ApprovalStatus.CHANGES_REQUESTED: (TaskStatus.CHANGES_REQUESTED, TaskActivityType.APPROVAL_CHANGES_REQUESTED),
    ApprovalStatus.CANCELLED: (TaskStatus.IN_PROGRESS, TaskActivityType.APPROVAL_CANCELLED),
}


# Database update fields
APPROVAL_DECISION_UPDATE_FIELDS = (
    "status", "decision_comment", "decided_by", "decided_at",
)

APPROVAL_CANCELLATION_UPDATE_FIELDS = (
    "status", "decision_comment", "decided_by", "cancelled_at",
)