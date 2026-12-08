from django.urls import path

from campaignflow.campaigns.apis import CampaignListCreateApi, CampaignDetailApi, CampaignStatusApi


CAMPAIGN_PREFIX = "workspaces/<uuid:workspace_id>/campaigns/"
CAMPAIGN_DETAIL_PREFIX = CAMPAIGN_PREFIX + "<uuid:campaign_id>/"


urlpatterns = [
    path(CAMPAIGN_PREFIX, CampaignListCreateApi.as_view(), name="campaign-list-create"),
    path(CAMPAIGN_DETAIL_PREFIX, CampaignDetailApi.as_view(), name="campaign-detail"),
    path(CAMPAIGN_DETAIL_PREFIX + "status/", CampaignStatusApi.as_view(), name="campaign-status"),
]