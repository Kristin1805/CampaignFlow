from rest_framework.pagination import PageNumberPagination

from campaignflow.approvals.constants import APPROVAL_PAGE_SIZE, APPROVAL_MAX_PAGE_SIZE


class ApprovalBasePagination(PageNumberPagination):
    page_size = APPROVAL_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = APPROVAL_MAX_PAGE_SIZE


class TaskApprovalPagination(ApprovalBasePagination):
    pass


class TaskApprovalPendingPagination(ApprovalBasePagination):
    pass