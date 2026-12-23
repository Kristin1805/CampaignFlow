from django.urls import path

from .apis import ExportListCreateApi, ExportColumnsApi, ExportDetailApi, ExportCancelApi, ExportDownloadApi

PREFIX = "workspaces/<uuid:workspace_id>/exports/"
DETAIL = PREFIX + "<uuid:job_id>/"

urlpatterns = [
    path(PREFIX, ExportListCreateApi.as_view(), name="export-list-create"),
    path(PREFIX + "columns/", ExportColumnsApi.as_view(), name="export-columns"),
    path(DETAIL, ExportDetailApi.as_view(), name="export-detail"),
    path(DETAIL + "cancel/", ExportCancelApi.as_view(), name="export-cancel"),
    path(DETAIL + "download/", ExportDownloadApi.as_view(), name="export-download"),
]
