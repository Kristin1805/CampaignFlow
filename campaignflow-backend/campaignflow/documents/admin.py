from django.contrib import admin

from campaignflow.documents.models import (
    TaskAttachment,
    DocumentTemplate,
    DocumentTemplateVersion,
    Document,
    DocumentTable,
    DocumentTableRow,
    DocumentTablePreference,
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
    list_display = (
        "id", "task_id", "original_filename",
        "mime_type", "file_size", "uploaded_by_id",
        "is_deleted", "created_at",
    )

    list_filter = ("is_deleted", "mime_type")

    search_fields = (
        "=id", "=task_id", "original_filename",
        "uploaded_by__email",
    )

    ordering = ("-created_at", "-id")


@admin.register(DocumentTemplate)
class DocumentTemplateAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "name", "workspace_id", "code",
        "category", "latest_version",
        "is_system", "is_archived", "updated_at",
    )

    list_filter = (
        "category", "is_system", "is_archived",
    )

    search_fields = (
        "=id", "=workspace_id", "name", "code",
    )

    ordering = ("name", "id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "draft_structure",
        )


@admin.register(DocumentTemplateVersion)
class DocumentTemplateVersionAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "id", "template_id", "version",
        "name", "category", "published_by_id",
        "published_at",
    )

    list_filter = ("category",)

    search_fields = (
        "=id", "=template_id", "name",
    )

    ordering = ("template_id", "-version")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "structure",
        )


@admin.register(Document)
class DocumentAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "title", "campaign", "category",
        "status", "owner", "revision",
        "is_archived", "created_at",
    )

    list_filter = (
        "category", "status", "is_archived",
    )

    search_fields = (
        "=id", "=campaign_id", "title",
        "campaign__name", "owner__user__email",
    )

    list_select_related = (
        "campaign", "owner", "owner__user",
    )

    ordering = ("-created_at", "-id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "content", "structure_snapshot", "description",
        )


@admin.register(DocumentTable)
class DocumentTableAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "id", "document_id", "section_id",
        "schema_revision", "updated_at",
    )

    search_fields = (
        "=id", "=document_id", "=section_id",
    )

    ordering = ("document_id", "section_id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "columns", "settings",
        )


@admin.register(DocumentTableRow)
class DocumentTableRowAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "id", "table_id", "position",
        "revision", "updated_at",
    )

    search_fields = (
        "=id", "=table_id",
    )

    ordering = ("table_id", "position", "id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "values",
        )


@admin.register(DocumentTablePreference)
class DocumentTablePreferenceAdmin(ReadOnlyDocumentAdmin):
    list_display = (
        "id", "table_id", "user_id",
        "page_size", "updated_at",
    )

    search_fields = (
        "=id", "=table_id", "=user_id",
    )

    ordering = ("table_id", "user_id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer(
            "visible_columns", "column_order",
            "column_widths", "sorting", "filters",
        )