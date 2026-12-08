from rest_framework.pagination import PageNumberPagination

from .constants import CLIENT_PAGE_SIZE, CLIENT_MAX_PAGE_SIZE


class ClientBasePagination(PageNumberPagination):
    page_size = CLIENT_PAGE_SIZE
    max_page_size = CLIENT_MAX_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"


class ClientPagination(ClientBasePagination):
    pass