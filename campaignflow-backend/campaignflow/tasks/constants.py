from campaignflow.tasks.enums import TaskStatus


# Pagination
TASK_PAGE_SIZE = 20
TASK_MAX_PAGE_SIZE = 100


# Field limits
TASK_TITLE_MAX_LENGTH = 255
TASK_COMMENT_MAX_LENGTH = 5000
TASK_SKILL_CODE_MAX_LENGTH = 100


# Decimal configuration
TASK_HOURS_MAX_DIGITS = 10
TASK_HOURS_DECIMAL_PLACES = 2


# Ordering
TASK_DEFAULT_ORDERING = ("created_at", "id")
TASK_HISTORY_ORDERING = ("created_at", "id")
TASK_ACTIVITY_ORDERING = ("-created_at", "-id")
TASK_SCHEDULE_ORDERING = ("planned_start", "planned_end", "id")


# Task fields
TASK_PROTECTED_FIELDS = frozenset({
    "id", "campaign", "campaign_id", "status",
    "planned_start", "planned_end", "latest_start_at",
    "is_critical", "slack_hours", "created_at", "updated_at",
})

TASK_CREATE_FIELDS = frozenset({
    "title", "description", "priority", "estimated_hours",
    "actual_hours", "due_at", "assignee_id", "required_skill_id",
})

TASK_UPDATE_FIELDS = TASK_CREATE_FIELDS

TASK_UPDATE_FIELD_MAPPING = {
    "assignee_id": "assignee",
    "required_skill_id": "required_skill",
}

TASK_OPTIMIZER_FIELDS = frozenset({
    "planned_start", "planned_end", "latest_start_at",
    "is_critical", "slack_hours",
})


# Status groups
TASK_TERMINAL_STATUSES = frozenset({
    TaskStatus.COMPLETED, TaskStatus.CANCELLED,
})

TASK_APPROVAL_STATUSES = frozenset({
    TaskStatus.IN_REVIEW, TaskStatus.APPROVED, TaskStatus.CHANGES_REQUESTED,
})


# Status transitions
TASK_ALLOWED_TRANSITIONS = {
    TaskStatus.BACKLOG: frozenset({TaskStatus.TODO, TaskStatus.CANCELLED}),
    TaskStatus.TODO: frozenset({TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED}),
    TaskStatus.IN_PROGRESS: frozenset({TaskStatus.TODO, TaskStatus.IN_REVIEW, TaskStatus.CANCELLED}),
    TaskStatus.IN_REVIEW: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.CHANGES_REQUESTED, TaskStatus.APPROVED, TaskStatus.CANCELLED}),
    TaskStatus.CHANGES_REQUESTED: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED}),
    TaskStatus.APPROVED: frozenset({TaskStatus.COMPLETED, TaskStatus.IN_REVIEW, TaskStatus.CANCELLED}),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.CANCELLED: frozenset(),
}

TASK_EMPTY_TRANSITIONS = frozenset()


# Dependency graph
TASK_DEPENDENCY_GRAPH_CHUNK_SIZE = 2000