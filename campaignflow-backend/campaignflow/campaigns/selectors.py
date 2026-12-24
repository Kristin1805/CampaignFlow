from django.db.models import QuerySet

from campaignflow.campaigns.models import Campaign
from campaignflow.campaigns.constants import CAMPAIGN_ORDERING_FIELDS, CAMPAIGN_DEFAULT_ORDERING
from campaignflow.core.performance.batches import batches


class CampaignSelector:
    ORDERING_FIELDS = CAMPAIGN_ORDERING_FIELDS
    DEFAULT_ORDERING = CAMPAIGN_DEFAULT_ORDERING
    RELATED_FIELDS = ("workspace", "created_by")

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False) -> QuerySet[Campaign]:
        queryset = Campaign.objects.filter(workspace_id=workspace_id)

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace, include_archived=False) -> QuerySet[Campaign]:
        return cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_by_id(cls, *, workspace, campaign_id, include_archived=False) -> Campaign | None:
        return cls.get_base_queryset(workspace=workspace, include_archived=include_archived).filter(id=campaign_id).first()

    @classmethod
    def get_workspace_campaigns(cls, *, workspace, status=None, client_id=None, search=None, ordering=CAMPAIGN_DEFAULT_ORDERING, include_archived=False) -> QuerySet[Campaign]:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived)

        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)

        if status:
            queryset = queryset.filter(status=status)

        if search:
            search = search.strip()

            if search:
                queryset = queryset.filter(name__icontains=search)

        ordering_field = cls.ORDERING_FIELDS.get(ordering, cls.DEFAULT_ORDERING)

        return queryset.order_by(ordering_field, "id")

    @classmethod
    def get_for_update(cls, *, workspace, campaign_id, include_archived=False) -> Campaign | None:
        queryset = cls.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived)

        return queryset.select_for_update(of=("self",)).filter(id=campaign_id).first()

    @classmethod
    def get_reference_campaigns(cls, *, workspace_id, campaign_ids) -> QuerySet[Campaign]:
        return cls.get_scoped_queryset(workspace_id=workspace_id).filter(id__in=campaign_ids)

    @classmethod
    def get_campaigns_by_ids(cls, *, workspace_id, campaign_ids, include_archived=False) -> dict[str, Campaign]:
        result = {}
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).order_by()

        for batch in batches(campaign_ids):
            for campaign in queryset.filter(id__in=batch).iterator(chunk_size=len(batch)):
                result[str(campaign.id)] = campaign

        return result

    @classmethod
    def exists(cls, *, workspace_id, campaign_id, include_archived=False) -> bool:
        return cls.get_scoped_queryset(workspace_id=workspace_id, include_archived=include_archived).filter(id=campaign_id).exists()