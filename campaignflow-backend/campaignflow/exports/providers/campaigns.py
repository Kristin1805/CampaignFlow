from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.exports.providers.base import BaseExportProvider


class CampaignExportProvider(BaseExportProvider):
    SHEET_NAME = "Campaigns"

    COLUMNS = {
        "id": "Campaign ID",
        "name": "Campaign",
        "client": "Client",
        "status": "Status",
        "created_at": "Created at",
        "updated_at": "Updated at",
    }

    DEFAULT_COLUMNS = ("name", "client", "status", "created_at", "updated_at")

    FILTER_FIELDS = frozenset({"status", "include_archived", "date_from", "date_to"})
    ORDERING_FIELDS = frozenset({"id", "name", "status", "created_at", "updated_at"})

    def get_queryset(self):
        filters = self.validate_filters(filters=self.job.filters)

        queryset = CampaignSelector.get_workspace_campaigns(
            workspace=self.workspace,
            status=filters.get("status"),
            client_id=self.job.client_id,
            search=self.job.search,
            include_archived=filters.get("include_archived", False),
        ).select_related("client")

        if self.job.campaign_id:
            queryset = queryset.filter(id=self.job.campaign_id)

        if filters.get("date_from"):
            queryset = queryset.filter(created_at__gte=filters["date_from"])

        if filters.get("date_to"):
            queryset = queryset.filter(created_at__lte=filters["date_to"])

        return queryset

    def serialize_record(self, *, record):
        return {
            "id": str(record.id),
            "name": record.name,
            "client": record.client.name if record.client_id else "",
            "status": record.get_status_display(),
            "created_at": record.created_at,
            "updated_at": record.updated_at,
        }