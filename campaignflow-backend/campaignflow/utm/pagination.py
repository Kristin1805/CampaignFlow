from rest_framework.pagination import PageNumberPagination

from .constants import UTM_PAGE_SIZE, UTM_MAX_PAGE_SIZE


class UTMPagination(PageNumberPagination):
    page_size = UTM_PAGE_SIZE
    page_size_query_param = "page_size"
    max_page_size = UTM_MAX_PAGE_SIZE
