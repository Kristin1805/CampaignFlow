from django.urls import path

from . import apis as A

PREFIX = "workspaces/<uuid:workspace_id>/dashboard/"
PERSONAL = PREFIX + "personal/"

urlpatterns = [
    path(PREFIX, A.DashboardOverviewApi.as_view(), name="dashboard-workspace"),
    path(PREFIX + "campaigns/", A.DashboardCampaignListApi.as_view(), name="dashboard-campaign-list"),
    path(PREFIX + "campaigns/<uuid:campaign_id>/", A.DashboardOverviewApi.as_view(), name="dashboard-campaign"),
    path(PREFIX + "clients/<uuid:client_id>/", A.DashboardOverviewApi.as_view(), name="dashboard-client"),
    path(PREFIX + "tasks/", A.DashboardTaskListApi.as_view(), name="dashboard-task-list"),
    path(PREFIX + "tasks/summary/", A.DashboardTaskSummaryApi.as_view(), name="dashboard-task-summary"),
    path(PREFIX + "content/", A.DashboardContentListApi.as_view(), name="dashboard-content-list"),
    path(PREFIX + "content/summary/", A.DashboardContentSummaryApi.as_view(), name="dashboard-content-summary"),
    path(PREFIX + "documents/", A.DashboardDocumentListApi.as_view(), name="dashboard-document-list"),
    path(PREFIX + "documents/summary/", A.DashboardDocumentSummaryApi.as_view(), name="dashboard-document-summary"),
    path(PREFIX + "approvals/summary/", A.DashboardApprovalSummaryApi.as_view(), name="dashboard-approval-summary"),
    path(PREFIX + "approvals/queue/", A.DashboardApprovalQueueApi.as_view(), name="dashboard-approval-queue"),
    path(PREFIX + "approvals/task-queue/", A.DashboardTaskApprovalQueueApi.as_view(), name="dashboard-task-approval-queue"),
    path(PREFIX + "activity/", A.DashboardActivityApi.as_view(), name="dashboard-activity"),
    path(PREFIX + "finance/", A.DashboardFinanceApi.as_view(), name="dashboard-finance"),
    path(PREFIX + "performance/", A.DashboardPerformanceApi.as_view(), name="dashboard-performance"),
    path(PREFIX + "workload/", A.DashboardWorkloadApi.as_view(), name="dashboard-workload"),
    path(PREFIX + "workload/summary/", A.DashboardWorkloadSummaryApi.as_view(), name="dashboard-workload-summary"),
    path(PERSONAL, A.DashboardPersonalApi.as_view(), name="dashboard-personal"),
    path(PERSONAL + "tasks/", A.DashboardTaskListApi.as_view(personal=True), name="dashboard-personal-tasks"),
    path(PERSONAL + "tasks/summary/", A.DashboardTaskSummaryApi.as_view(personal=True), name="dashboard-personal-task-summary"),
    path(PERSONAL + "content/", A.DashboardContentListApi.as_view(personal=True), name="dashboard-personal-content"),
    path(PERSONAL + "content/summary/", A.DashboardContentSummaryApi.as_view(personal=True), name="dashboard-personal-content-summary"),
    path(PERSONAL + "documents/", A.DashboardDocumentListApi.as_view(personal=True), name="dashboard-personal-documents"),
    path(PERSONAL + "documents/summary/", A.DashboardDocumentSummaryApi.as_view(personal=True), name="dashboard-personal-document-summary"),
    path(PERSONAL + "approvals/summary/", A.DashboardApprovalSummaryApi.as_view(personal=True), name="dashboard-personal-approval-summary"),
    path(PERSONAL + "approvals/queue/", A.DashboardApprovalQueueApi.as_view(personal=True), name="dashboard-personal-approval-queue"),
    path(PERSONAL + "approvals/task-queue/", A.DashboardTaskApprovalQueueApi.as_view(personal=True), name="dashboard-personal-task-approval-queue"),
    path(PERSONAL + "activity/", A.DashboardActivityApi.as_view(personal=True), name="dashboard-personal-activity"),
    path(PERSONAL + "workload/", A.DashboardWorkloadApi.as_view(personal=True), name="dashboard-personal-workload"),
    path(PERSONAL + "workload/summary/", A.DashboardWorkloadSummaryApi.as_view(personal=True), name="dashboard-personal-workload-summary"),
]
