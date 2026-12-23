from django.urls import path

from .apis import UTMTemplateListCreateApi, UTMTemplateDetailApi, UTMTemplateArchiveApi, UTMTemplateRestoreApi, UTMPreviewApi, UTMLinkListCreateApi, UTMLinkDetailApi, UTMLinkApplyApi, UTMLinkArchiveApi, UTMLinkRestoreApi, UTMLinkHistoryApi, UTMBulkGenerateApi

PREFIX = "workspaces/<uuid:workspace_id>/utm/"
TEMPLATE = PREFIX + "templates/<uuid:template_id>/"
LINK = PREFIX + "links/<uuid:link_id>/"

urlpatterns = [
    path(PREFIX + "templates/", UTMTemplateListCreateApi.as_view(), name="utm-template-list-create"),
    path(TEMPLATE, UTMTemplateDetailApi.as_view(), name="utm-template-detail"),
    path(TEMPLATE + "archive/", UTMTemplateArchiveApi.as_view(), name="utm-template-archive"),
    path(TEMPLATE + "restore/", UTMTemplateRestoreApi.as_view(), name="utm-template-restore"),
    path(PREFIX + "preview/", UTMPreviewApi.as_view(), name="utm-preview"),
    path(PREFIX + "links/", UTMLinkListCreateApi.as_view(), name="utm-link-list-create"),
    path(PREFIX + "links/bulk-generate/", UTMBulkGenerateApi.as_view(), name="utm-bulk-generate"),
    path(LINK, UTMLinkDetailApi.as_view(), name="utm-link-detail"),
    path(LINK + "apply/", UTMLinkApplyApi.as_view(), name="utm-link-apply"),
    path(LINK + "archive/", UTMLinkArchiveApi.as_view(), name="utm-link-archive"),
    path(LINK + "restore/", UTMLinkRestoreApi.as_view(), name="utm-link-restore"),
    path(LINK + "history/", UTMLinkHistoryApi.as_view(), name="utm-link-history"),
]
