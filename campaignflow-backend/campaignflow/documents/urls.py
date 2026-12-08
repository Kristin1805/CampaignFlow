from django.urls import path

from campaignflow.documents.apis import (
    TaskAttachmentListCreateApi,
    TaskAttachmentDetailApi,
    TaskAttachmentDownloadApi,
    DocumentTemplateListApi,
    DocumentTemplateCategoriesApi,
    DocumentTemplatePlaceholdersApi,
    DocumentTemplateSchemaApi,
    DocumentTemplateDraftApi,
    DocumentTemplateDetailsApi,
    DocumentTemplatePublishApi,
    DocumentTemplateVersionListApi,
    DocumentTemplateVersionRestoreApi,
    DocumentTemplateVersionDetailsApi,
    DocumentTemplateDuplicateApi,
    DocumentTemplateRestoreApi,
    DocumentTemplateArchiveApi,
    DocumentListApi,
    DocumentDetailsApi,
    DocumentGenerateApi,
    DocumentGenerationPreviewApi,
    DocumentBlankApi,
    DocumentDuplicateApi,
    DocumentStatusApi,
    DocumentArchiveApi,
    DocumentRestoreApi,
    DocumentSectionCreateApi,
    DocumentSectionReorderApi,
    DocumentEditorConfigApi,
    DocumentContentApi,
    DocumentValidationApi,
    DocumentSectionDefinitionApi,
    DocumentSectionDetailsApi,
    DocumentAutosaveApi,
    DocumentTableListApi,
    DocumentTableDetailsApi,
    DocumentTableColumnsApi,
    DocumentTableRowsApi,
    DocumentTableRowDetailsApi,
    DocumentTableRowDuplicateApi,
    DocumentTableRowsReorderApi,
    DocumentTableBulkUpdateApi,
    DocumentTableBulkDeleteApi,
    DocumentTableAggregationsApi,
    DocumentTablePasteApi,
    DocumentTablePreferencesApi,
    DocumentVersionListApi,
    DocumentVersionDetailsApi,
    DocumentVersionContentApi,
    DocumentVersionChangesApi,
    DocumentVersionCompareApi,
    DocumentVersionCheckpointApi,
    DocumentVersionRestorePreviewApi,
    DocumentVersionRestoreApi,
)


WORKSPACE_PREFIX = "workspaces/<uuid:workspace_id>/"

ATTACHMENT_PREFIX = WORKSPACE_PREFIX + "tasks/<uuid:task_id>/attachments/"
ATTACHMENT_DETAIL_PREFIX = ATTACHMENT_PREFIX + "<uuid:attachment_id>/"

PREFIX = WORKSPACE_PREFIX + "document-templates/"
TEMPLATE_DETAIL_PREFIX = PREFIX + "<uuid:template_id>/"
TEMPLATE_VERSION_PREFIX = TEMPLATE_DETAIL_PREFIX + "versions/<uuid:version_id>/"

DOCUMENT_PREFIX = WORKSPACE_PREFIX + "documents/"
DOCUMENT_DETAIL_PREFIX = DOCUMENT_PREFIX + "<uuid:document_id>/"

SECTION_PREFIX = DOCUMENT_DETAIL_PREFIX + "sections/"
SECTION_DETAIL_PREFIX = SECTION_PREFIX + "<slug:section_id>/"

TABLE_PREFIX = DOCUMENT_DETAIL_PREFIX + "tables/"
TABLE_DETAIL_PREFIX = TABLE_PREFIX + "<uuid:table_id>/"

ROW_PREFIX = TABLE_DETAIL_PREFIX + "rows/"
ROW_DETAIL_PREFIX = ROW_PREFIX + "<uuid:row_id>/"

DOCUMENT_VERSION_PREFIX = DOCUMENT_DETAIL_PREFIX + "versions/"
DOCUMENT_VERSION_DETAIL_PREFIX = DOCUMENT_VERSION_PREFIX + "<uuid:version_id>/"


urlpatterns = [
    # Task attachments
    path(ATTACHMENT_PREFIX, TaskAttachmentListCreateApi.as_view(), name="task-attachment-list-create"),
    path(ATTACHMENT_DETAIL_PREFIX, TaskAttachmentDetailApi.as_view(), name="task-attachment-detail"),
    path(ATTACHMENT_DETAIL_PREFIX + "download/", TaskAttachmentDownloadApi.as_view(), name="task-attachment-download"),

    # Document templates
    path(PREFIX, DocumentTemplateListApi.as_view(), name="document-template-list"),
    path(PREFIX + "categories/", DocumentTemplateCategoriesApi.as_view(), name="document-template-categories"),
    path(PREFIX + "placeholders/", DocumentTemplatePlaceholdersApi.as_view(), name="document-template-placeholders"),
    path(PREFIX + "schema/", DocumentTemplateSchemaApi.as_view(), name="document-template-schema"),

    # Document template details
    path(TEMPLATE_DETAIL_PREFIX, DocumentTemplateDetailsApi.as_view(), name="document-template-details"),
    path(TEMPLATE_DETAIL_PREFIX + "draft/", DocumentTemplateDraftApi.as_view(), name="document-template-draft"),
    path(TEMPLATE_DETAIL_PREFIX + "publish/", DocumentTemplatePublishApi.as_view(), name="document-template-publish"),
    path(TEMPLATE_DETAIL_PREFIX + "duplicate/", DocumentTemplateDuplicateApi.as_view(), name="document-template-duplicate"),
    path(TEMPLATE_DETAIL_PREFIX + "archive/", DocumentTemplateArchiveApi.as_view(), name="document-template-archive"),
    path(TEMPLATE_DETAIL_PREFIX + "restore/", DocumentTemplateRestoreApi.as_view(), name="document-template-restore"),

    # Document template versions
    path(TEMPLATE_DETAIL_PREFIX + "versions/", DocumentTemplateVersionListApi.as_view(), name="document-template-versions"),
    path(TEMPLATE_VERSION_PREFIX, DocumentTemplateVersionDetailsApi.as_view(), name="document-template-version-details"),
    path(TEMPLATE_VERSION_PREFIX + "restore/", DocumentTemplateVersionRestoreApi.as_view(), name="document-template-version-restore"),

    # Documents
    path(DOCUMENT_PREFIX, DocumentListApi.as_view(), name="document-list"),
    path(DOCUMENT_PREFIX + "generate/", DocumentGenerateApi.as_view(), name="document-generate"),
    path(DOCUMENT_PREFIX + "generate/preview/", DocumentGenerationPreviewApi.as_view(), name="document-generation-preview"),
    path(DOCUMENT_PREFIX + "blank/", DocumentBlankApi.as_view(), name="document-blank"),
    path(DOCUMENT_PREFIX + "editor-config/", DocumentEditorConfigApi.as_view(), name="document-editor-config"),

    # Campaign documents
    path(WORKSPACE_PREFIX + "campaigns/<uuid:campaign_id>/documents/", DocumentListApi.as_view(), name="campaign-document-list"),

    # Document lifecycle
    path(DOCUMENT_DETAIL_PREFIX, DocumentDetailsApi.as_view(), name="document-details"),
    path(DOCUMENT_DETAIL_PREFIX + "duplicate/", DocumentDuplicateApi.as_view(), name="document-duplicate"),
    path(DOCUMENT_DETAIL_PREFIX + "status/", DocumentStatusApi.as_view(), name="document-status"),
    path(DOCUMENT_DETAIL_PREFIX + "archive/", DocumentArchiveApi.as_view(), name="document-archive"),
    path(DOCUMENT_DETAIL_PREFIX + "restore/", DocumentRestoreApi.as_view(), name="document-restore"),

    # Document editor
    path(DOCUMENT_DETAIL_PREFIX + "content/", DocumentContentApi.as_view(), name="document-content"),
    path(DOCUMENT_DETAIL_PREFIX + "autosave/", DocumentAutosaveApi.as_view(), name="document-autosave"),
    path(DOCUMENT_DETAIL_PREFIX + "validation/", DocumentValidationApi.as_view(), name="document-validation"),

    # Document sections
    path(SECTION_PREFIX, DocumentSectionCreateApi.as_view(), name="document-section-create"),
    path(SECTION_PREFIX + "reorder/", DocumentSectionReorderApi.as_view(), name="document-section-reorder"),
    path(SECTION_DETAIL_PREFIX, DocumentSectionDetailsApi.as_view(), name="document-section-details"),
    path(SECTION_DETAIL_PREFIX + "definition/", DocumentSectionDefinitionApi.as_view(), name="document-section-definition"),

    # Dynamic tables
    path(TABLE_PREFIX, DocumentTableListApi.as_view(), name="document-table-list"),
    path(TABLE_DETAIL_PREFIX, DocumentTableDetailsApi.as_view(), name="document-table-details"),
    path(TABLE_DETAIL_PREFIX + "columns/", DocumentTableColumnsApi.as_view(), name="document-table-columns"),
    path(TABLE_DETAIL_PREFIX + "aggregations/", DocumentTableAggregationsApi.as_view(), name="document-table-aggregations"),
    path(TABLE_DETAIL_PREFIX + "preferences/", DocumentTablePreferencesApi.as_view(), name="document-table-preferences"),

    # Dynamic table rows
    path(ROW_PREFIX, DocumentTableRowsApi.as_view(), name="document-table-rows"),
    path(ROW_PREFIX + "bulk-update/", DocumentTableBulkUpdateApi.as_view(), name="document-table-rows-bulk-update"),
    path(ROW_PREFIX + "bulk-delete/", DocumentTableBulkDeleteApi.as_view(), name="document-table-rows-bulk-delete"),
    path(ROW_PREFIX + "paste/", DocumentTablePasteApi.as_view(), name="document-table-rows-paste"),
    path(ROW_PREFIX + "reorder/", DocumentTableRowsReorderApi.as_view(), name="document-table-rows-reorder"),
    path(ROW_DETAIL_PREFIX, DocumentTableRowDetailsApi.as_view(), name="document-table-row-details"),
    path(ROW_DETAIL_PREFIX + "duplicate/", DocumentTableRowDuplicateApi.as_view(), name="document-table-row-duplicate"),

    # Document version history
    path(DOCUMENT_VERSION_PREFIX, DocumentVersionListApi.as_view(), name="document-version-list"),
    path(DOCUMENT_VERSION_PREFIX + "compare/", DocumentVersionCompareApi.as_view(), name="document-version-compare"),
    path(DOCUMENT_VERSION_PREFIX + "checkpoint/", DocumentVersionCheckpointApi.as_view(), name="document-version-checkpoint"),
    path(DOCUMENT_VERSION_DETAIL_PREFIX, DocumentVersionDetailsApi.as_view(), name="document-version-details"),
    path(DOCUMENT_VERSION_DETAIL_PREFIX + "content/", DocumentVersionContentApi.as_view(), name="document-version-content"),
    path(DOCUMENT_VERSION_DETAIL_PREFIX + "changes/", DocumentVersionChangesApi.as_view(), name="document-version-changes"),
    path(DOCUMENT_VERSION_DETAIL_PREFIX + "restore/preview/", DocumentVersionRestorePreviewApi.as_view(), name="document-version-restore-preview"),
    path(DOCUMENT_VERSION_DETAIL_PREFIX + "restore/", DocumentVersionRestoreApi.as_view(), name="document-version-restore"),
]