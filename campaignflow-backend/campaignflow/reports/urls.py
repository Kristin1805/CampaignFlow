from django.urls import path
from .apis import (
    ReportTemplateListCreateApi, ReportTemplateDetailApi, ReportScheduleListCreateApi, ReportScheduleDetailApi,
    ReportRunListCreateApi, ReportRunDetailApi, ReportPreviewApi, ReportDownloadApi, ReportCancelApi,
    ReportRetryApi, ReportRecipientsApi, ReportAttemptsApi,
)

PREFIX = "workspaces/<uuid:workspace_id>/reports/"
RUN = PREFIX + "runs/<uuid:run_id>/"
urlpatterns = [
    path(PREFIX + "templates/", ReportTemplateListCreateApi.as_view(), name="report-template-list-create"),
    path(PREFIX + "templates/<uuid:template_id>/", ReportTemplateDetailApi.as_view(), name="report-template-detail"),
    path(PREFIX + "schedules/", ReportScheduleListCreateApi.as_view(), name="report-schedule-list-create"),
    path(PREFIX + "schedules/<uuid:schedule_id>/", ReportScheduleDetailApi.as_view(), name="report-schedule-detail"),
    path(PREFIX + "runs/", ReportRunListCreateApi.as_view(), name="report-run-list-create"),
    path(RUN, ReportRunDetailApi.as_view(), name="report-run-detail"),
    path(RUN + "preview/", ReportPreviewApi.as_view(), name="report-preview"),
    path(RUN + "download/", ReportDownloadApi.as_view(), name="report-download"),
    path(RUN + "cancel/", ReportCancelApi.as_view(), name="report-cancel"),
    path(RUN + "retry/", ReportRetryApi.as_view(), name="report-retry"),
    path(RUN + "recipients/", ReportRecipientsApi.as_view(), name="report-recipients"),
    path(RUN + "attempts/", ReportAttemptsApi.as_view(), name="report-attempts"),
]
