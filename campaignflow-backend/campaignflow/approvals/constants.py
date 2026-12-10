from .models import ApprovalStatus
from .enums import ApprovalTargetType, ApprovalStageType, ApprovalPolicy, ApprovalRequestStatus, ApprovalStageStatus, ApprovalReviewerStatus, ApprovalDecisionType

from campaignflow.tasks.enums import TaskStatus
from campaignflow.tasks.models import TaskActivityType


# Field limits
APPROVAL_MESSAGE_MAX_LENGTH = 5000
APPROVAL_COMMENT_MAX_LENGTH = 5000
APPROVAL_CANCELLATION_REASON_MAX_LENGTH = 5000

APPROVAL_WORKFLOW_NAME_MAX_LENGTH = 150
APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH = 5000
APPROVAL_STAGE_NAME_MAX_LENGTH = 150
APPROVAL_SEARCH_MAX_LENGTH = 255


# Workflow limits

APPROVAL_WORKFLOW_MAX_STAGES = 20
APPROVAL_STAGE_MAX_REVIEWERS = 20
APPROVAL_WORKFLOW_MAX_REVIEWERS = 200
APPROVAL_WORKFLOW_INITIAL_REVISION = 1
APPROVAL_STAGE_INITIAL_POSITION = 1

APPROVAL_DEFAULT_STAGE_TYPE = ApprovalStageType.INTERNAL
APPROVAL_DEFAULT_POLICY = ApprovalPolicy.ALL


# Pagination
APPROVAL_PAGE_SIZE = 20
APPROVAL_MAX_PAGE_SIZE = 100

APPROVAL_WORKFLOW_PAGE_SIZE = 20
APPROVAL_REQUEST_PAGE_SIZE = 20
APPROVAL_HISTORY_PAGE_SIZE = 20
APPROVAL_REVIEW_QUEUE_PAGE_SIZE = 20
APPROVAL_CLIENT_ACCESS_PAGE_SIZE = 20

APPROVAL_ADMIN_PAGE_SIZE = 50


# Ordering
APPROVAL_DEFAULT_ORDERING = ("-created_at", "-id")
APPROVAL_WORKFLOW_ORDERING = ("name", "id")
APPROVAL_STAGE_ORDERING = ("position", "id")
APPROVAL_REVIEWER_ORDERING = ("created_at", "id")
APPROVAL_REQUEST_ORDERING = ("-created_at", "-id")
APPROVAL_DECISION_ORDERING = ("created_at", "id")
APPROVAL_CLIENT_ACCESS_ORDERING = ("created_at", "id")
APPROVAL_REVIEW_QUEUE_ORDERING = ("activated_at", "id")


# Task approval status groups

APPROVAL_TERMINAL_STATUSES = frozenset({
    ApprovalStatus.APPROVED,
    ApprovalStatus.CHANGES_REQUESTED,
    ApprovalStatus.CANCELLED,
})

APPROVAL_DECISION_STATUSES = frozenset({
    ApprovalStatus.APPROVED,
    ApprovalStatus.CHANGES_REQUESTED,
})


# Task approval status transitions

APPROVAL_ALLOWED_TRANSITIONS = {
    ApprovalStatus.PENDING: APPROVAL_TERMINAL_STATUSES,
    ApprovalStatus.APPROVED: frozenset(),
    ApprovalStatus.CHANGES_REQUESTED: frozenset(),
    ApprovalStatus.CANCELLED: frozenset(),
}


# Task status integration
APPROVAL_SUBMISSION_TASK_STATUS = TaskStatus.IN_PROGRESS
APPROVAL_PENDING_TASK_STATUS = TaskStatus.IN_REVIEW


# Task decision configuration

APPROVAL_DECISION_CONFIG = {
    ApprovalStatus.APPROVED: (TaskStatus.APPROVED, TaskActivityType.APPROVAL_APPROVED),
    ApprovalStatus.CHANGES_REQUESTED: (TaskStatus.CHANGES_REQUESTED, TaskActivityType.APPROVAL_CHANGES_REQUESTED),
    ApprovalStatus.CANCELLED: (TaskStatus.IN_PROGRESS, TaskActivityType.APPROVAL_CANCELLED),
}


# Task approval database update fields

APPROVAL_DECISION_UPDATE_FIELDS = (
    "status", "decision_comment", "decided_by", "decided_at",
)

APPROVAL_CANCELLATION_UPDATE_FIELDS = (
    "status", "decision_comment", "decided_by", "cancelled_at",
)


# Approval request status groups

APPROVAL_REQUEST_ACTIVE_STATUSES = frozenset({
    ApprovalRequestStatus.PENDING,
    ApprovalRequestStatus.IN_PROGRESS,
})

APPROVAL_REQUEST_TERMINAL_STATUSES = frozenset({
    ApprovalRequestStatus.APPROVED,
    ApprovalRequestStatus.CHANGES_REQUESTED,
    ApprovalRequestStatus.CANCELLED,
    ApprovalRequestStatus.SUPERSEDED,
})

APPROVAL_REQUEST_RESUBMISSION_STATUSES = frozenset({
    ApprovalRequestStatus.CHANGES_REQUESTED,
    ApprovalRequestStatus.CANCELLED,
    ApprovalRequestStatus.SUPERSEDED,
})

APPROVAL_REQUEST_CANCELLABLE_STATUSES = APPROVAL_REQUEST_ACTIVE_STATUSES


# Approval request transitions

APPROVAL_REQUEST_ALLOWED_TRANSITIONS = {
    ApprovalRequestStatus.PENDING: frozenset({
        ApprovalRequestStatus.IN_PROGRESS,
        ApprovalRequestStatus.CANCELLED,
        ApprovalRequestStatus.SUPERSEDED,
    }),
    ApprovalRequestStatus.IN_PROGRESS: APPROVAL_REQUEST_TERMINAL_STATUSES,
    ApprovalRequestStatus.APPROVED: frozenset(),
    ApprovalRequestStatus.CHANGES_REQUESTED: frozenset(),
    ApprovalRequestStatus.CANCELLED: frozenset(),
    ApprovalRequestStatus.SUPERSEDED: frozenset(),
}


# Approval stage status groups

APPROVAL_STAGE_ACTIVE_STATUSES = frozenset({
    ApprovalStageStatus.WAITING,
    ApprovalStageStatus.PENDING,
})

APPROVAL_STAGE_TERMINAL_STATUSES = frozenset({
    ApprovalStageStatus.APPROVED,
    ApprovalStageStatus.CHANGES_REQUESTED,
    ApprovalStageStatus.CANCELLED,
    ApprovalStageStatus.SKIPPED,
})

APPROVAL_STAGE_DECISION_STATUSES = frozenset({
    ApprovalStageStatus.APPROVED,
    ApprovalStageStatus.CHANGES_REQUESTED,
})


# Approval stage transitions

APPROVAL_STAGE_ALLOWED_TRANSITIONS = {
    ApprovalStageStatus.WAITING: frozenset({
        ApprovalStageStatus.PENDING,
        ApprovalStageStatus.CANCELLED,
        ApprovalStageStatus.SKIPPED,
    }),
    ApprovalStageStatus.PENDING: APPROVAL_STAGE_TERMINAL_STATUSES,
    ApprovalStageStatus.APPROVED: frozenset(),
    ApprovalStageStatus.CHANGES_REQUESTED: frozenset(),
    ApprovalStageStatus.CANCELLED: frozenset(),
    ApprovalStageStatus.SKIPPED: frozenset(),
}


# Approval reviewer status groups

APPROVAL_REVIEWER_ACTIVE_STATUSES = frozenset({
    ApprovalReviewerStatus.WAITING,
    ApprovalReviewerStatus.PENDING,
})

APPROVAL_REVIEWER_TERMINAL_STATUSES = frozenset({
    ApprovalReviewerStatus.APPROVED,
    ApprovalReviewerStatus.CHANGES_REQUESTED,
    ApprovalReviewerStatus.CANCELLED,
    ApprovalReviewerStatus.SKIPPED,
})

APPROVAL_REVIEWER_DECISION_STATUSES = frozenset({
    ApprovalReviewerStatus.APPROVED,
    ApprovalReviewerStatus.CHANGES_REQUESTED,
})


# Approval reviewer transitions

APPROVAL_REVIEWER_ALLOWED_TRANSITIONS = {
    ApprovalReviewerStatus.WAITING: frozenset({
        ApprovalReviewerStatus.PENDING,
        ApprovalReviewerStatus.CANCELLED,
        ApprovalReviewerStatus.SKIPPED,
    }),
    ApprovalReviewerStatus.PENDING: APPROVAL_REVIEWER_TERMINAL_STATUSES,
    ApprovalReviewerStatus.APPROVED: frozenset(),
    ApprovalReviewerStatus.CHANGES_REQUESTED: frozenset(),
    ApprovalReviewerStatus.CANCELLED: frozenset(),
    ApprovalReviewerStatus.SKIPPED: frozenset(),
}


# Runtime decision configuration

APPROVAL_RUNTIME_DECISION_TYPES = frozenset(ApprovalDecisionType.values)

APPROVAL_DECISIONS_REQUIRING_COMMENT = frozenset({
    ApprovalDecisionType.CHANGES_REQUESTED,
})

APPROVAL_DECISION_REVIEWER_STATUS_MAPPING = {
    ApprovalDecisionType.APPROVED: ApprovalReviewerStatus.APPROVED,
    ApprovalDecisionType.CHANGES_REQUESTED: ApprovalReviewerStatus.CHANGES_REQUESTED,
}

APPROVAL_STAGE_REQUEST_STATUS_MAPPING = {
    ApprovalStageStatus.CHANGES_REQUESTED: ApprovalRequestStatus.CHANGES_REQUESTED,
}


# Workflow writable fields

APPROVAL_WORKFLOW_CREATE_FIELDS = frozenset({
    "name", "description", "target_type", "client_id", "stages",
})

APPROVAL_WORKFLOW_UPDATE_FIELDS = frozenset({
    "name", "description", "stages",
})

APPROVAL_WORKFLOW_PROTECTED_FIELDS = frozenset({
    "id", "workspace", "workspace_id", "created_by", "created_by_id",
    "client", "client_id", "target_type", "revision", "is_active",
    "created_at", "updated_at",
})

APPROVAL_WORKFLOW_STAGE_FIELDS = frozenset({
    "name", "position", "stage_type", "policy", "reviewer_ids",
})

APPROVAL_WORKFLOW_REVISION_FIELDS = frozenset({
    "name", "description", "stages",
})


# Approval request writable fields

APPROVAL_REQUEST_CREATE_FIELDS = frozenset({
    "workflow_id", "target_type", "content_item_id", "document_id",
    "document_version_id", "previous_request_id", "submission_message",
})

APPROVAL_REQUEST_DECISION_FIELDS = frozenset({
    "decision", "comment",
})

APPROVAL_REQUEST_CANCELLATION_FIELDS = frozenset({
    "reason",
})


# Approval target configuration

APPROVAL_SUPPORTED_TARGET_TYPES = frozenset(ApprovalTargetType.values)

APPROVAL_TARGET_FIELD_MAPPING = {
    ApprovalTargetType.CONTENT: "content_item_id",
    ApprovalTargetType.DOCUMENT: "document_id",
}


# Content snapshot configuration

APPROVAL_CONTENT_SNAPSHOT_SCHEMA_VERSION = 1
APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES = 2 * 1024 * 1024
APPROVAL_CONTENT_SNAPSHOT_HASH_ALGORITHM = "sha256"
APPROVAL_CONTENT_SNAPSHOT_HASH_LENGTH = 64
APPROVAL_CONTENT_SNAPSHOT_ENCODING = "utf-8"


# Workflow database update fields

APPROVAL_WORKFLOW_REVISION_UPDATE_FIELDS = (
    "revision", "updated_at",
)

APPROVAL_WORKFLOW_ACTIVE_UPDATE_FIELDS = (
    "is_active", "revision", "updated_at",
)


# Approval request database update fields

APPROVAL_REQUEST_STATUS_UPDATE_FIELDS = (
    "status", "updated_at",
)

APPROVAL_REQUEST_COMPLETION_UPDATE_FIELDS = (
    "status", "completed_at", "updated_at",
)

APPROVAL_REQUEST_CANCELLATION_UPDATE_FIELDS = (
    "status", "completed_at", "cancelled_by", "cancellation_reason", "updated_at",
)


# Approval stage database update fields

APPROVAL_STAGE_ACTIVATION_UPDATE_FIELDS = (
    "status", "started_at", "updated_at",
)

APPROVAL_STAGE_COMPLETION_UPDATE_FIELDS = (
    "status", "completed_at", "updated_at",
)


# Approval reviewer database update fields

APPROVAL_REVIEWER_ACTIVATION_UPDATE_FIELDS = (
    "status", "activated_at", "updated_at",
)

APPROVAL_REVIEWER_COMPLETION_UPDATE_FIELDS = (
    "status", "completed_at", "updated_at",
)


# Client reviewer access database update fields

APPROVAL_CLIENT_ACCESS_UPDATE_FIELDS = (
    "is_active", "revoked_at", "updated_at",
)


# Database performance

APPROVAL_BULK_CREATE_BATCH_SIZE = 200
APPROVAL_BULK_UPDATE_BATCH_SIZE = 200
APPROVAL_QUERY_ITERATOR_CHUNK_SIZE = 1000