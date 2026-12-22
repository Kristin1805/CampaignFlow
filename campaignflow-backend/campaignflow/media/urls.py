from django.urls import path

from . import apis

W = "workspaces/<uuid:workspace_id>/"
M = W + "media/"
T = W + "tasks/<uuid:task_id>/media/"
P = M + "posting-plans/"

urlpatterns = [
    path(M + "assets/", apis.AssetListCreateApi.as_view(), name="media-asset-list-create"),
    path(M + "assets/<uuid:asset_id>/", apis.AssetDetailApi.as_view(), name="media-asset-detail"),
    path(M + "assets/<uuid:asset_id>/versions/", apis.AssetVersionListCreateApi.as_view(), name="media-version-list-create"),
    path(M + "versions/<uuid:version_id>/<str:mode>/", apis.MediaVersionDownloadApi.as_view(), name="media-version-file"),
    path(M + "approvals/<uuid:request_id>/", apis.SubmittedMediaListApi.as_view(), name="media-submitted-list"),
    path(M + "approvals/<uuid:request_id>/versions/<uuid:version_id>/<str:mode>/", apis.SubmittedMediaDownloadApi.as_view(), name="media-submitted-file"),
    path(M + "content/", apis.ContentMediaSummariesApi.as_view(), name="media-content-summary"),
    path(W + "content/<uuid:content_id>/media/", apis.ContentMediaApi.as_view(), name="content-media"),
    path(W + "documents/<uuid:document_id>/versions/<uuid:version_id>/media/", apis.DocumentMediaApi.as_view(), name="document-version-media"),
    path(T, apis.TaskMediaListCreateApi.as_view(), name="task-media-list-create"),
    path(T + "upload/", apis.TaskMediaUploadApi.as_view(), name="task-media-upload"),
    path(T + "<uuid:attachment_id>/", apis.TaskMediaDetailApi.as_view(), name="task-media-remove"),
    path(T + "<uuid:attachment_id>/retry-mapping/", apis.TaskMediaRetryApi.as_view(), name="task-media-retry-mapping"),
    path(T + "mapping/", apis.TaskMappingApi.as_view(), name="task-media-mapping"),
    path(P, apis.PlanListCreateApi.as_view(), name="media-plan-list-create"),
    path(P + "<uuid:plan_id>/slots/", apis.PlanSlotsApi.as_view(), name="media-plan-slot-list-create"),
]
