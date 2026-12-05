from django.contrib import admin

from campaignflow.documents.models import (
    TaskAttachment,
    DocumentTemplate,
    DocumentTemplateVersion,
    Document,
    DocumentTable,
    DocumentTableRow,
    DocumentTablePreference,
    DocumentVersion,
    DocumentVersionSnapshot,
    DocumentVersionSnapshotTable,
    DocumentVersionSnapshotRow,
    DocumentVersionChange,
)


class ReadOnlyDocumentAdmin(admin.ModelAdmin):
    show_full_result_count = False
    list_per_page = 50
    list_max_show_all = 200
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_superuser

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        if not self.has_view_permission(request):
            return queryset.none()

        return queryset


@admin.register(TaskAttachment)
class TaskAttachmentAdmin(ReadOnlyDocumentAdmin):
    list_display = ("id", "task_id", "original_filename", "mime_type", "file_size", "uploaded_by_id", "is_deleted", "created_at")
    list_filter = ("is_deleted", "mime_type")
    search_fields = ("=id", "=task_id", "original_filename", "uploaded_by__email")
    ordering = ("-created_at", "-id")


@admin.register(DocumentTemplate)
class DocumentTemplateAdmin(ReadOnlyDocumentAdmin):
    list_display = ("name", "workspace_id", "code", "category", "latest_version", "is_system", "is_archived", "updated_at")
    list_filter = ("category", "is_system", "is_archived")
    search_fields = ("=id", "=workspace_id", "name", "code")
    ordering = ("name", "id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("draft_structure")


@admin.register(DocumentTemplateVersion)
class DocumentTemplateVersionAdmin(ReadOnlyDocumentAdmin):
    list_display = ("id", "template_id", "version", "name", "category", "published_by_id", "published_at")
    list_filter = ("category",)
    search_fields = ("=id", "=template_id", "name")
    ordering = ("template_id", "-version")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("structure")


@admin.register(Document)
class DocumentAdmin(ReadOnlyDocumentAdmin):
    list_display = ("title", "campaign", "category", "status", "owner", "revision", "latest_version", "is_archived", "created_at")
    list_filter = ("category", "status", "is_archived")
    search_fields = ("=id", "=campaign_id", "title", "campaign__name", "owner__user__email")
    list_select_related = ("campaign", "owner", "owner__user")
    ordering = ("-created_at", "-id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("content", "structure_snapshot", "description")


@admin.register(DocumentTable)
class DocumentTableAdmin(ReadOnlyDocumentAdmin):
    list_display = ("id", "document_id", "section_id", "schema_revision", "updated_at")
    search_fields = ("=id", "=document_id", "=section_id")
    ordering = ("document_id", "section_id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("columns", "settings")


@admin.register(DocumentTableRow)
class DocumentTableRowAdmin(ReadOnlyDocumentAdmin):
    list_display = ("id", "table_id", "position", "revision", "updated_at")
    search_fields = ("=id", "=table_id")
    ordering = ("table_id", "position", "id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("values")


@admin.register(DocumentTablePreference)
class DocumentTablePreferenceAdmin(ReadOnlyDocumentAdmin):
    list_display = ("id", "table_id", "user_id", "page_size", "updated_at")
    search_fields = ("=id", "=table_id", "=user_id")
    ordering = ("table_id", "user_id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("visible_columns", "column_order", "column_widths", "sorting", "filters")


class ReadOnlyDocumentHistoryAdmin(ReadOnlyDocumentAdmin):
    show_facets = admin.ShowFacets.NEVER
    sortable_by = ()
    list_max_show_all = 0

    deferred_fields = ()

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.defer(*self.deferred_fields) if self.deferred_fields else queryset


@admin.register(DocumentVersion)
class DocumentVersionAdmin(ReadOnlyDocumentHistoryAdmin):
    list_display = ("id", "document_id", "version_number", "document_revision", "storage_type", "operation_type", "change_count", "schema_version", "created_by_id", "restored_from_id", "created_at")
    list_filter = ("storage_type", "operation_type", "schema_version")
    search_fields = ("=id", "=document_id", "=created_by_id", "=restored_from_id")
    ordering = ("-created_at", "-id")
    deferred_fields = ("summary", "description")


@admin.register(DocumentVersionSnapshot)
class DocumentVersionSnapshotAdmin(ReadOnlyDocumentHistoryAdmin):
    list_display = ("id", "version_id", "table_count", "row_count", "payload_size", "created_at")
    search_fields = ("=id", "=version_id", "=version__document_id")
    ordering = ("-created_at", "-id")
    deferred_fields = ("metadata", "structure", "content")


@admin.register(DocumentVersionSnapshotTable)
class DocumentVersionSnapshotTableAdmin(ReadOnlyDocumentHistoryAdmin):
    list_display = ("id", "snapshot_id", "table_id", "section_id", "schema_revision", "row_count", "original_created_at", "original_updated_at")
    search_fields = ("=id", "=snapshot_id", "=table_id", "=section_id")
    ordering = ("snapshot_id", "section_id", "table_id")
    deferred_fields = ("columns", "settings")


@admin.register(DocumentVersionSnapshotRow)
class DocumentVersionSnapshotRowAdmin(ReadOnlyDocumentHistoryAdmin):
    list_display = ("id", "snapshot_table_id", "row_id", "position", "revision", "original_created_at", "original_updated_at")
    search_fields = ("=id", "=snapshot_table_id", "=row_id")
    ordering = ("snapshot_table_id", "position", "row_id")
    deferred_fields = ("values",)


@admin.register(DocumentVersionChange)
class DocumentVersionChangeAdmin(ReadOnlyDocumentHistoryAdmin):
    list_display = ("id", "version_id", "sequence", "entity_type", "operation_type", "entity_id", "section_id", "table_id", "row_id", "column_id", "field_name", "previous_exists", "new_exists")
    list_filter = ("entity_type", "operation_type")
    search_fields = ("=id", "=version_id", "=entity_id", "=table_id", "=row_id", "=section_id", "=column_id")
    ordering = ("version_id", "sequence")
    deferred_fields = ("path", "previous_value", "new_value")