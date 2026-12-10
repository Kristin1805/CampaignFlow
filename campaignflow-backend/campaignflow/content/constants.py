from campaignflow.content.enums import ContentStatus


DEFAULT_CONTENT_PLATFORMS = {
    "facebook": "Facebook",
    "instagram": "Instagram",
    "linkedin": "LinkedIn",
    "tiktok": "TikTok",
    "youtube": "YouTube",
    "threads": "Threads",
    "pinterest": "Pinterest",
    "website": "Website",
    "blog": "Blog",
    "newsletter": "Newsletter",
    "other": "Other",
}

DEFAULT_CONTENT_FORMATS = {
    "post": "Post",
    "reel": "Reel",
    "story": "Story",
    "carousel": "Carousel",
    "video": "Video",
    "article": "Article",
    "blog-post": "Blog post",
    "newsletter": "Newsletter",
    "banner": "Banner",
    "advertisement": "Advertisement",
    "other": "Other",
}


CONTENT_STATUS_TRANSITIONS = {
    ContentStatus.IDEA: frozenset({
        ContentStatus.DRAFT,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.DRAFT: frozenset({
        ContentStatus.IDEA,
        ContentStatus.IN_PROGRESS,
        ContentStatus.IN_REVIEW,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.IN_PROGRESS: frozenset({
        ContentStatus.DRAFT,
        ContentStatus.IN_REVIEW,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.IN_REVIEW: frozenset({
        ContentStatus.CHANGES_REQUESTED,
        ContentStatus.APPROVED,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.CHANGES_REQUESTED: frozenset({
        ContentStatus.DRAFT,
        ContentStatus.IN_PROGRESS,
        ContentStatus.IN_REVIEW,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.APPROVED: frozenset({
        ContentStatus.SCHEDULED,
        ContentStatus.DRAFT,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.SCHEDULED: frozenset({
        ContentStatus.PUBLISHED,
        ContentStatus.APPROVED,
        ContentStatus.DRAFT,
        ContentStatus.CANCELLED,
    }),
    ContentStatus.PUBLISHED: frozenset(),
    ContentStatus.CANCELLED: frozenset({
        ContentStatus.DRAFT,
    }),
}


INITIAL_CONTENT_STATUSES = frozenset({
    ContentStatus.IDEA,
    ContentStatus.DRAFT,
})

EDITABLE_CONTENT_STATUSES = frozenset({
    ContentStatus.IDEA,
    ContentStatus.DRAFT,
    ContentStatus.IN_PROGRESS,
    ContentStatus.CHANGES_REQUESTED,
})

MEMBER_CONTENT_TRANSITIONS = frozenset({
    ContentStatus.IDEA,
    ContentStatus.DRAFT,
    ContentStatus.IN_PROGRESS,
    ContentStatus.IN_REVIEW,
})

PUBLICATION_DATE_REQUIRED_STATUSES = frozenset({
    ContentStatus.SCHEDULED,
    ContentStatus.PUBLISHED,
})


# Content limits

CONTENT_PAGE_SIZE = 20
CONTENT_MAX_PAGE_SIZE = 100

MAX_CONTENT_TITLE_LENGTH = 255
MAX_CONTENT_TOPIC_LENGTH = 255
MAX_CONTENT_DESCRIPTION_LENGTH = 20000
MAX_CONTENT_COPY_LENGTH = 50000
MAX_CONTENT_CREATIVE_INSTRUCTIONS_LENGTH = 20000
MAX_CONTENT_INTERNAL_NOTES_LENGTH = 20000
MAX_CONTENT_CTA_LENGTH = 255
MAX_CONTENT_URL_LENGTH = 2048
MAX_CONTENT_HASHTAGS = 100
MAX_CONTENT_HASHTAG_LENGTH = 100
MAX_CONTENT_STATUS_COMMENT_LENGTH = 5000


# Calendar configuration

MAX_CALENDAR_RANGE_DAYS = 93
MAX_BULK_RESCHEDULE_ITEMS = 100
MAX_CALENDAR_FILTER_ITEMS = 100

CALENDAR_TERMINAL_STATUSES = frozenset({
    ContentStatus.PUBLISHED,
    ContentStatus.CANCELLED,
})

CALENDAR_RESCHEDULABLE_STATUSES = EDITABLE_CONTENT_STATUSES


# Posting plan configuration

MAX_POSTING_PLAN_BULK_ITEMS = 100

POSTING_PLAN_PAGE_SIZE = 50
POSTING_PLAN_MAX_PAGE_SIZE = 200

POSTING_PLAN_MIN_COLUMN_WIDTH = 50
POSTING_PLAN_MAX_COLUMN_WIDTH = 1500

POSTING_PLAN_DEFAULT_ORDERING = "publication_at"


POSTING_PLAN_ORDERING_FIELDS = {
    "publication_at": "publication_at",
    "created_at": "created_at",
    "updated_at": "updated_at",
    "campaign": "campaign__name",
    "platform": "platform__name",
    "content_format": "content_format__name",
    "title": "title",
    "status": "status",
    "assignee": "assignee__user__email",
}

POSTING_PLAN_ORDERING_CHOICES = tuple(
    value
    for field in POSTING_PLAN_ORDERING_FIELDS
    for value in (field, f"-{field}")
)


# Mapping between posting plan columns and ordering parameters

POSTING_PLAN_COLUMN_ORDERING_FIELDS = {
    "publication_at": "publication_at",
    "campaign_id": "campaign",
    "platform_id": "platform",
    "content_format_id": "content_format",
    "title": "title",
    "status": "status",
    "assignee_id": "assignee",
    "created_at": "created_at",
    "updated_at": "updated_at",
}


# Mapping between posting plan columns and supported filter parameters

POSTING_PLAN_COLUMN_FILTER_FIELDS = {
    "campaign_id": "campaign_ids",
    "platform_id": "platform_ids",
    "content_format_id": "format_ids",
    "assignee_id": "assignee_ids",
    "status": "statuses",
}


POSTING_PLAN_SEARCH_FIELDS = (
    "title",
    "topic",
    "description",
    "copy",
)


# Column definition:
# field, label, data_type, editable, required,
# sortable, filterable, default_visible

POSTING_PLAN_COLUMN_DEFINITIONS = (
    ("publication_at", "Publication date", "datetime", True, False, True, True, True),
    ("campaign_id", "Campaign", "reference", False, True, True, True, True),
    ("platform_id", "Platform", "reference", True, True, True, True, True),
    ("content_format_id", "Format", "reference", True, True, True, True, True),
    ("title", "Title", "text", True, True, True, True, True),
    ("topic", "Topic", "text", True, False, False, True, True),
    ("description", "Description", "long_text", True, False, False, True, False),
    ("copy", "Caption", "long_text", True, False, False, True, True),
    ("creative_instructions", "Visual concept", "long_text", True, False, False, False, True),
    ("cta", "Call to action", "text", True, False, False, False, True),
    ("destination_url", "Destination URL", "url", True, False, False, False, False),
    ("utm_url", "UTM URL", "url", True, False, False, False, False),
    ("hashtags", "Hashtags", "list", True, False, False, False, False),
    ("internal_notes", "Internal notes", "long_text", True, False, False, False, False),
    ("assignee_id", "Assignee", "reference", True, False, True, True, True),
    ("related_task_id", "Related task", "reference", True, False, False, False, False),
    ("status", "Status", "choice", True, True, True, True, True),
    ("published_at", "Published at", "datetime", False, False, False, False, False),
    ("created_by", "Created by", "reference", False, False, False, False, False),
    ("updated_by", "Updated by", "reference", False, False, False, False, False),
    ("created_at", "Created at", "datetime", False, False, True, False, False),
    ("updated_at", "Updated at", "datetime", False, False, True, False, False),
)


POSTING_PLAN_COLUMN_IDS = tuple(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
)

POSTING_PLAN_DEFAULT_VISIBLE_COLUMNS = tuple(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
    if column[7]
)

POSTING_PLAN_EDITABLE_COLUMN_IDS = frozenset(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
    if column[3]
)

POSTING_PLAN_REQUIRED_COLUMN_IDS = frozenset(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
    if column[4]
)

POSTING_PLAN_SORTABLE_COLUMN_IDS = frozenset(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
    if column[5]
)

POSTING_PLAN_FILTERABLE_COLUMN_IDS = frozenset(
    column[0]
    for column in POSTING_PLAN_COLUMN_DEFINITIONS
    if column[6]
)
# Content approval configuration

CONTENT_APPROVAL_SUBMISSION_STATUSES = frozenset({
    ContentStatus.DRAFT,
    ContentStatus.IN_PROGRESS,
    ContentStatus.CHANGES_REQUESTED,
})

CONTENT_APPROVAL_PENDING_STATUS = ContentStatus.IN_REVIEW
CONTENT_APPROVAL_APPROVED_STATUS = ContentStatus.APPROVED
CONTENT_APPROVAL_CHANGES_REQUESTED_STATUS = ContentStatus.CHANGES_REQUESTED
CONTENT_APPROVAL_CANCELLED_STATUS = ContentStatus.IN_PROGRESS
CONTENT_APPROVAL_SUPERSEDED_STATUS = ContentStatus.IN_PROGRESS


CONTENT_APPROVAL_PROTECTED_STATUSES = frozenset({
    ContentStatus.APPROVED,
    ContentStatus.SCHEDULED,
    ContentStatus.PUBLISHED,
})


CONTENT_APPROVAL_MANAGED_STATUSES = frozenset({
    ContentStatus.IN_REVIEW,
    ContentStatus.APPROVED,
    ContentStatus.CHANGES_REQUESTED,
})


CONTENT_APPROVAL_INVALIDATABLE_STATUSES = frozenset({
    ContentStatus.IN_REVIEW,
    ContentStatus.APPROVED,
    ContentStatus.SCHEDULED,
})


CONTENT_APPROVAL_SNAPSHOT_FIELDS = frozenset({
    "title",
    "topic",
    "description",
    "copy",
    "creative_instructions",
    "cta",
    "destination_url",
    "utm_url",
    "hashtags",
    "platform_id",
    "content_format_id",
    "publication_at",
})


CONTENT_APPROVAL_NON_MATERIAL_FIELDS = frozenset({
    "internal_notes",
    "assignee_id",
    "related_task_id",
})


CONTENT_APPROVAL_STATUS_UPDATE_FIELDS = (
    "status",
    "updated_by",
    "updated_at",
)


CONTENT_APPROVAL_HISTORY_COMMENTS = {
    "submitted": "Content submitted for approval.",
    "approved": "Content approved through approval workflow.",
    "changes_requested": "Changes requested through approval workflow.",
    "cancelled": "Content approval request cancelled.",
    "superseded": "Approval invalidated because the content has changed.",
    "approval_invalidated": "Content has changed since its last approval.",
}


CONTENT_APPROVAL_LIFECYCLE_TRANSITIONS = {
    ContentStatus.DRAFT: frozenset({
        ContentStatus.IN_REVIEW,
    }),
    ContentStatus.IN_PROGRESS: frozenset({
        ContentStatus.IN_REVIEW,
    }),
    ContentStatus.CHANGES_REQUESTED: frozenset({
        ContentStatus.IN_REVIEW,
    }),
    ContentStatus.IN_REVIEW: frozenset({
        ContentStatus.APPROVED,
        ContentStatus.CHANGES_REQUESTED,
        ContentStatus.IN_PROGRESS,
    }),
    ContentStatus.APPROVED: frozenset({
        ContentStatus.IN_PROGRESS,
    }),
    ContentStatus.SCHEDULED: frozenset({
        ContentStatus.IN_PROGRESS,
    }),
}