from dataclasses import dataclass

from .enums import ExportType as T


@dataclass(frozen=True)
class Column:
    key: str
    label: str
    path: str
    default: bool = True


def col(key, label, path=None, default=True):
    return Column(key, label, path or key, default)


CAMPAIGNS = (
    col("record_id", "Campaign ID", "pk"),
    col("name", "Campaign"),
    col("client", "Client", "client__name"),
    col("client_id", "Client ID", default=False),
    col("description", "Description"),
    col("goal", "Goal"),
    col("status", "Status"),
    col("starts_on", "Start date"),
    col("ends_on", "End date"),
    col("launch_at", "Launch time"),
    col("budget_total", "Budget"),
    col("revision", "Revision", default=False),
    col("created_at", "Created at", default=False),
    col("updated_at", "Updated at", default=False),
)
TASKS = (
    col("record_id", "Task ID", "pk"),
    col("campaign", "Campaign", "campaign__name"),
    col("client", "Client", "campaign__client__name"),
    col("title", "Title"),
    col("description", "Description"),
    col("status", "Status"),
    col("priority", "Priority"),
    col("assignee", "Assignee email", "export_assignee"),
    col("assignee_id", "Assignee ID", "export_assignee_id", default=False),
    col("required_skill", "Skill", "required_skill__name"),
    col("estimated_hours", "Estimated hours"),
    col("actual_hours", "Actual hours"),
    col("due_at", "Deadline"),
    col("planned_start", "Planned start"),
    col("planned_end", "Planned end"),
    col("latest_start_at", "Latest start", default=False),
    col("slack_hours", "Slack hours", default=False),
    col("is_critical", "Critical", default=False),
    col("latest_approval_id", "Latest approval ID", "export_approval_id", default=False),
    col("latest_approval_status", "Latest approval status", "export_approval_status"),
    col("has_active_approval", "Pending approval", "export_has_active"),
    col("created_at", "Created at", default=False),
    col("updated_at", "Updated at", default=False),
)
CONTENT = (
    col("record_id", "Content ID", "pk"),
    col("publication_at", "Publication date"),
    col("campaign", "Campaign", "campaign__name"),
    col("client", "Client", "campaign__client__name"),
    col("platform", "Platform", "platform__name"),
    col("platform_id", "Platform ID", default=False),
    col("content_format", "Format", "content_format__name"),
    col("content_format_id", "Format ID", default=False),
    col("title", "Title"),
    col("topic", "Topic"),
    col("copy", "Copywriting"),
    col("description", "Description", default=False),
    col("creative_instructions", "Visual concept"),
    col("cta", "CTA"),
    col("destination_url", "Destination URL", default=False),
    col("utm_url", "UTM URL", default=False),
    col("hashtags", "Hashtags", default=False),
    col("internal_notes", "Internal notes", default=False),
    col("assignee", "Assignee email", "export_assignee"),
    col("assignee_id", "Assignee ID", "export_assignee_id", default=False),
    col("related_task_id", "Related task ID", "export_task_id", default=False),
    col("status", "Status"),
    col("approval_revision", "Content revision", default=False),
    col("latest_approval_id", "Latest approval ID", default=False),
    col("latest_approval_status", "Latest approval status"),
    col("latest_approval_revision", "Submitted content revision", default=False),
    col("has_active_approval", "Active approval"),
    col("approved_revision_matches", "Latest approved revision matches", "export_currently_approved"),
    col("media_filenames", "Visuals", "export_media_filenames"),
    col("media_version_ids", "Media version IDs", "export_media_versions"),
    col("media_references", "Authenticated media references", "export_media_references", default=False),
    col("published_at", "Published at", default=False),
    col("created_at", "Created at", default=False),
    col("updated_at", "Updated at", default=False),
)

STATIC_COLUMNS = {
    T.CAMPAIGNS: CAMPAIGNS,
    T.TASKS: TASKS,
    T.CONTENT: CONTENT,
    T.POSTING_PLAN: CONTENT,
    T.CONTENT_CALENDAR: CONTENT,
}
DEFAULT_SHEET_NAMES = {
    T.CAMPAIGNS: "Campaigns", T.TASKS: "Tasks", T.CONTENT: "Content",
    T.POSTING_PLAN: "Posting plan", T.CONTENT_CALENDAR: "Calendar", T.DOCUMENT_TABLE: "Document table",
}


def document_columns(table):
    # Prefix data columns to avoid collisions with row metadata IDs.
    return (col("record_id", "Row ID", "pk"), col("position", "Row position", default=False),
            col("revision", "Row revision", default=False),
            col("document_title", "Document", default=False),
            col("document_revision", "Document revision", default=False),
            col("latest_approval_id", "Latest approval ID", default=False),
            col("latest_approval_status", "Latest document approval status", default=False),
            col("latest_approval_version_id", "Submitted document version ID", default=False),
            col("has_active_approval", "Active document approval", default=False),
            *(col("column:" + c["id"], c.get("label") or c.get("name") or c["id"],
                   "column:" + c["id"]) for c in table.columns))
