from rest_framework.pagination import PageNumberPagination

from campaignflow.documents.constants import (
    DOCUMENT_TEMPLATE_PAGE_SIZE,
    DOCUMENT_TEMPLATE_MAX_PAGE_SIZE,
    DOCUMENT_PAGE_SIZE,
    DOCUMENT_MAX_PAGE_SIZE,
    TABLE_PAGE_SIZE,
    TABLE_MAX_PAGE_SIZE,
    DOCUMENT_VERSION_PAGE_SIZE,
    DOCUMENT_VERSION_MAX_PAGE_SIZE,
    DOCUMENT_VERSION_CHANGE_PAGE_SIZE,
    DOCUMENT_VERSION_CHANGE_MAX_PAGE_SIZE,
    DOCUMENT_VERSION_ROW_PAGE_SIZE,
    DOCUMENT_VERSION_ROW_MAX_PAGE_SIZE,
    DOCUMENT_VERSION_COMPARISON_PAGE_SIZE,
    DOCUMENT_VERSION_COMPARISON_MAX_PAGE_SIZE,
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


class DocumentVersionPagination(DocumentBasePagination):
    page_size = DOCUMENT_VERSION_PAGE_SIZE
    max_page_size = DOCUMENT_VERSION_MAX_PAGE_SIZE


class DocumentVersionChangePagination(DocumentBasePagination):
    page_size = DOCUMENT_VERSION_CHANGE_PAGE_SIZE
    max_page_size = DOCUMENT_VERSION_CHANGE_MAX_PAGE_SIZE


class DocumentVersionRowPagination(DocumentBasePagination):
    page_size = DOCUMENT_VERSION_ROW_PAGE_SIZE
    max_page_size = DOCUMENT_VERSION_ROW_MAX_PAGE_SIZE


class DocumentVersionComparisonPagination(DocumentBasePagination):
    page_size = DOCUMENT_VERSION_COMPARISON_PAGE_SIZE
    max_page_size = DOCUMENT_VERSION_COMPARISON_MAX_PAGE_SIZE