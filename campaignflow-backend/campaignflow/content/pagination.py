from rest_framework.pagination import PageNumberPagination

from campaignflow.content.constants import (
    CONTENT_PAGE_SIZE, CONTENT_MAX_PAGE_SIZE,
    POSTING_PLAN_PAGE_SIZE, POSTING_PLAN_MAX_PAGE_SIZE,
)


class ContentBasePagination(PageNumberPagination):
    page_size_query_param = "page_size"
    page_query_param = "page"


class ContentPagination(ContentBasePagination):
    page_size = CONTENT_PAGE_SIZE
    max_page_size = CONTENT_MAX_PAGE_SIZE


class PostingPlanPagination(ContentBasePagination):
    page_size = POSTING_PLAN_PAGE_SIZE
    max_page_size = POSTING_PLAN_MAX_PAGE_SIZE
