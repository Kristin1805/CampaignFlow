from rest_framework.pagination import PageNumberPagination

from campaignflow.campaigns.constants import CAMPAIGN_PAGE_SIZE, CAMPAIGN_MAX_PAGE_SIZE


class CampaignPagination(PageNumberPagination):
    page_size = CAMPAIGN_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = CAMPAIGN_MAX_PAGE_SIZE