from rest_framework.pagination import PageNumberPagination
from campaignflow.optimizer.constants import HISTORY_PAGE_SIZE, HISTORY_MAX_PAGE_SIZE

class OptimizationHistoryPagination(PageNumberPagination):
    page_size = HISTORY_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = HISTORY_MAX_PAGE_SIZE
