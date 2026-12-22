from django.urls import path

from campaignflow.approvals.apis import (
    # Legacy Task Approval APIs
    TaskApprovalListCreateApi,
    TaskApprovalDetailApi,
    TaskApprovalApproveApi,
    TaskApprovalRequestChangesApi,
    TaskApprovalCancelApi,
    TaskApprovalPendingApi,

    # Workflow APIs
    ApprovalWorkflowListCreateApi,
    ApprovalWorkflowDetailApi,
    ApprovalWorkflowSetActiveApi,

    # Client reviewer access APIs
    ClientReviewerAccessListCreateApi,
    ClientReviewerAccessRevokeApi,
    ClientReviewerAccessReactivateApi,

    # Approval request APIs
    ApprovalRequestListCreateApi,
    ApprovalRequestDetailApi,
    ApprovalRequestDecisionApi,
    ApprovalRequestCancelApi,
    ApprovalRequestResubmitApi,
    ApprovalRequestSnapshotApi,
    ApprovalBlockedRequestCancelApi,

    # History APIs
    ApprovalRequestHistoryApi,
    ApprovalRequestDecisionListApi,

    # Queue APIs
    ApprovalPersonalQueueApi,
    ApprovalManagementQueueApi,
    ApprovalQueueSummaryApi,
)


urlpatterns = [
    # Legacy Task Approval endpoints

    path(
        "workspaces/<uuid:workspace_id>/approvals/pending/",
        TaskApprovalPendingApi.as_view(),
        name="task-approvals-pending",
    ),
    path(
        "workspaces/<uuid:workspace_id>/tasks/<uuid:task_id>/approvals/",
        TaskApprovalListCreateApi.as_view(),
        name="task-approval-list-create",
    ),
    path(
        "workspaces/<uuid:workspace_id>/tasks/<uuid:task_id>/approvals/<uuid:approval_id>/",
        TaskApprovalDetailApi.as_view(),
        name="task-approval-detail",
    ),
    path(
        "workspaces/<uuid:workspace_id>/tasks/<uuid:task_id>/approvals/<uuid:approval_id>/approve/",
        TaskApprovalApproveApi.as_view(),
        name="task-approval-approve",
    ),
    path(
        "workspaces/<uuid:workspace_id>/tasks/<uuid:task_id>/approvals/<uuid:approval_id>/request-changes/",
        TaskApprovalRequestChangesApi.as_view(),
        name="task-approval-request-changes",
    ),
    path(
        "workspaces/<uuid:workspace_id>/tasks/<uuid:task_id>/approvals/<uuid:approval_id>/cancel/",
        TaskApprovalCancelApi.as_view(),
        name="task-approval-cancel",
    ),

    # Approval workflows

    path(
        "workspaces/<uuid:workspace_id>/approvals/workflows/",
        ApprovalWorkflowListCreateApi.as_view(),
        name="approval-workflow-list-create",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/workflows/<uuid:workflow_id>/",
        ApprovalWorkflowDetailApi.as_view(),
        name="approval-workflow-detail",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/workflows/<uuid:workflow_id>/set-active/",
        ApprovalWorkflowSetActiveApi.as_view(),
        name="approval-workflow-set-active",
    ),

    # Client reviewer access

    path(
        "workspaces/<uuid:workspace_id>/clients/<uuid:client_id>/approval-access/",
        ClientReviewerAccessListCreateApi.as_view(),
        name="client-reviewer-access-list-create",
    ),
    path(
        "workspaces/<uuid:workspace_id>/clients/<uuid:client_id>/approval-access/<uuid:access_id>/revoke/",
        ClientReviewerAccessRevokeApi.as_view(),
        name="client-reviewer-access-revoke",
    ),
    path(
        "workspaces/<uuid:workspace_id>/clients/<uuid:client_id>/approval-access/<uuid:access_id>/reactivate/",
        ClientReviewerAccessReactivateApi.as_view(),
        name="client-reviewer-access-reactivate",
    ),

    # Approval requests

    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/",
        ApprovalRequestListCreateApi.as_view(),
        name="approval-request-list-create",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/",
        ApprovalRequestDetailApi.as_view(),
        name="approval-request-detail",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/stages/<uuid:stage_id>/decision/",
        ApprovalRequestDecisionApi.as_view(),
        name="approval-request-decision",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/cancel/",
        ApprovalRequestCancelApi.as_view(),
        name="approval-request-cancel",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/resubmit/",
        ApprovalRequestResubmitApi.as_view(),
        name="approval-request-resubmit",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/snapshot/",
        ApprovalRequestSnapshotApi.as_view(),
        name="approval-request-snapshot",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/cancel-blocked/",
        ApprovalBlockedRequestCancelApi.as_view(),
        name="approval-blocked-request-cancel",
    ),

    # Approval history

    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/history/",
        ApprovalRequestHistoryApi.as_view(),
        name="approval-request-history",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/requests/<uuid:request_id>/decisions/",
        ApprovalRequestDecisionListApi.as_view(),
        name="approval-request-decision-list",
    ),

    # Approval queues

    path(
        "workspaces/<uuid:workspace_id>/approvals/queue/personal/",
        ApprovalPersonalQueueApi.as_view(),
        name="approval-personal-queue",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/queue/management/",
        ApprovalManagementQueueApi.as_view(),
        name="approval-management-queue",
    ),
    path(
        "workspaces/<uuid:workspace_id>/approvals/queue/summary/",
        ApprovalQueueSummaryApi.as_view(),
        name="approval-queue-summary",
    ),
]