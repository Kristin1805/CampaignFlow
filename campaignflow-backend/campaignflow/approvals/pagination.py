
from rest_framework.pagination import PageNumberPagination

from campaignflow.approvals.constants import (
    APPROVAL_PAGE_SIZE,
    APPROVAL_MAX_PAGE_SIZE,
)


class ApprovalBasePagination(PageNumberPagination):
    page_size = APPROVAL_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = APPROVAL_MAX_PAGE_SIZE


# Legacy Task Approvals


class TaskApprovalPagination(ApprovalBasePagination):
    pass


class TaskApprovalPendingPagination(ApprovalBasePagination):
    pass


# Approval Workflows


class ApprovalWorkflowPagination(ApprovalBasePagination):
    pass


# Client Reviewer Access


class ClientReviewerAccessPagination(ApprovalBasePagination):
    pass


# Approval Requests


class ApprovalRequestPagination(ApprovalBasePagination):
    pass


# Approval History


class ApprovalHistoryPagination(ApprovalBasePagination):
    pass


class ApprovalDecisionPagination(ApprovalBasePagination):
    pass


# Approval Queues


class ApprovalPersonalQueuePagination(ApprovalBasePagination):
    pass


class ApprovalManagementQueuePagination(ApprovalBasePagination):
    pass
