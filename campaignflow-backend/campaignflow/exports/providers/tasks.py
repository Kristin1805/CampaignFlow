from django.db.models import Q

from campaignflow.exports.providers.base import BaseExportProvider
from campaignflow.tasks.selectors import TaskSelector


class TaskExportProvider(BaseExportProvider):
    SHEET_NAME = "Tasks"

    COLUMNS = {
        "id": "Task ID",
        "campaign": "Campaign",
        "client": "Client",
        "title": "Task",
        "description": "Description",
        "status": "Status",
        "created_at": "Created at",
        "updated_at": "Updated at",
    }

    DEFAULT_COLUMNS = ("campaign", "client", "title", "description", "status", "created_at", "updated_at")

    FILTER_FIELDS = frozenset({"status", "date_from", "date_to"})
    ORDERING_FIELDS = frozenset({"id", "title", "status", "created_at", "updated_at"})

    def get_queryset(self):
        filters = self.validate_filters(filters=self.job.filters)
        queryset = TaskSelector.get_workspace_tasks(workspace=self.workspace).select_related("campaign", "campaign__client")

        if self.job.client_id:
            queryset = queryset.filter(campaign__client_id=self.job.client_id)

        if self.job.campaign_id:
            queryset = queryset.filter(campaign_id=self.job.campaign_id)

        if filters.get("status"):
            queryset = queryset.filter(status=filters["status"])

        if filters.get("date_from"):
            queryset = queryset.filter(created_at__gte=filters["date_from"])

        if filters.get("date_to"):
            queryset = queryset.filter(created_at__lte=filters["date_to"])

        if self.job.search:
            queryset = queryset.filter(Q(title__icontains=self.job.search) | Q(description__icontains=self.job.search))

        return queryset

    def serialize_record(self, *, record):
        return {
            "id": str(record.id),
            "campaign": record.campaign.name,
            "client": record.campaign.client.name if record.campaign.client_id else "",
            "title": record.title,
            "description": record.description,
            "status": record.get_status_display(),
            "created_at": record.created_at,
            "updated_at": record.updated_at,
        }