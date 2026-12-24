from django.urls import path

from .apis import AuditEventListApi, AuditEventDetailApi, AuditSummaryApi, AuditMetadataApi, AuditExportApi


PREFIX="workspaces/<uuid:workspace_id>/audit/"
urlpatterns=[
    path(PREFIX+"events/",AuditEventListApi.as_view(),name="audit-event-list"),
    path(PREFIX+"events/<uuid:event_id>/",AuditEventDetailApi.as_view(),name="audit-event-detail"),
    path(PREFIX+"summary/",AuditSummaryApi.as_view(),name="audit-summary"),
    path(PREFIX+"metadata/",AuditMetadataApi.as_view(),name="audit-metadata"),
    path(PREFIX+"export/",AuditExportApi.as_view(),name="audit-export"),
]
