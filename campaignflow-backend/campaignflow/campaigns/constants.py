from campaignflow.campaigns.models import Campaign


CAMPAIGN_PAGE_SIZE = 20
CAMPAIGN_MAX_PAGE_SIZE = 100
CAMPAIGN_NAME_MAX_LENGTH = 255
CAMPAIGN_DEFAULT_ORDERING = "-created_at"

CAMPAIGN_ORDERING_FIELDS = {
    "created_at": "created_at",
    "-created_at": "-created_at",
    "starts_on": "starts_on",
    "-starts_on": "-starts_on",
    "launch_at": "launch_at",
    "-launch_at": "-launch_at",
    "name": "name",
    "-name": "-name",
}

CAMPAIGN_ALLOWED_TRANSITIONS = {
    Campaign.Status.DRAFT: frozenset({Campaign.Status.PLANNING, Campaign.Status.CANCELLED}),
    Campaign.Status.PLANNING: frozenset({Campaign.Status.ACTIVE, Campaign.Status.CANCELLED}),
    Campaign.Status.ACTIVE: frozenset({Campaign.Status.PAUSED, Campaign.Status.COMPLETED, Campaign.Status.CANCELLED}),
    Campaign.Status.PAUSED: frozenset({Campaign.Status.ACTIVE, Campaign.Status.CANCELLED}),
    Campaign.Status.COMPLETED: frozenset(),
    Campaign.Status.CANCELLED: frozenset(),
}

CAMPAIGN_PROTECTED_FIELDS = frozenset({
    "id", "workspace", "workspace_id", "created_by", "created_by_id",
    "created_at", "updated_at", "revision", "status", "is_archived", "archived_at",
})

CAMPAIGN_CREATE_FIELDS = frozenset({
    "client_id", "name", "description", "goal",
    "starts_on", "ends_on", "launch_at", "budget_total",
})

CAMPAIGN_UPDATE_FIELDS = CAMPAIGN_CREATE_FIELDS

CAMPAIGN_REVISION_FIELDS = frozenset({"launch_at"})

CAMPAIGN_UPDATE_FIELD_MAPPING = {
    "client_id": "client",
}