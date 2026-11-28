from rest_framework.pagination import PageNumberPagination

from campaignflow.documents.constants import (
    DOCUMENT_TEMPLATE_PAGE_SIZE,
    DOCUMENT_TEMPLATE_MAX_PAGE_SIZE,
    DOCUMENT_PAGE_SIZE,
    DOCUMENT_MAX_PAGE_SIZE,
    TABLE_PAGE_SIZE,
    TABLE_MAX_PAGE_SIZE,
)


class DocumentBasePagination(PageNumberPagination):
    page_size_query_param = "page_size"
    page_query_param = "page"


class DocumentTemplatePagination(DocumentBasePagination):
    page_size = DOCUMENT_TEMPLATE_PAGE_SIZE
    max_page_size = DOCUMENT_TEMPLATE_MAX_PAGE_SIZE


class DocumentPagination(DocumentBasePagination):
    page_size = DOCUMENT_PAGE_SIZE
    max_page_size = DOCUMENT_MAX_PAGE_SIZE


class DocumentTableRowPagination(DocumentBasePagination):
    page_size = TABLE_PAGE_SIZE
    max_page_size = TABLE_MAX_PAGE_SIZE