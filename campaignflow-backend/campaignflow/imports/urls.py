from django.urls import path
from . import apis

PREFIX = "workspaces/<uuid:workspace_id>/imports/"
DETAIL = PREFIX + "<uuid:job_id>/"

urlpatterns = [
    path(PREFIX, apis.ImportListCreateApi.as_view(), name="import-list-create"),
    path(DETAIL, apis.ImportDetailApi.as_view(), name="import-detail"),
    path(DETAIL + "inspect/", apis.ImportInspectApi.as_view(), name="import-inspect"),
    path(DETAIL + "validate/", apis.ImportValidateApi.as_view(), name="import-validate"),
    path(DETAIL + "rows/", apis.ImportRowsApi.as_view(), name="import-rows"),
    path(DETAIL + "execute/", apis.ImportExecuteApi.as_view(), name="import-execute"),
    path(DETAIL + "cancel/", apis.ImportCancelApi.as_view(), name="import-cancel"),
    path(DETAIL + "errors.csv", apis.ImportErrorReportApi.as_view(), name="import-errors"),
]
