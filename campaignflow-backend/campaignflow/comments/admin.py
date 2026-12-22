from django.contrib import admin

from .models import Comment, CommentThread


class ReadOnlyCommentAdmin(admin.ModelAdmin):
    list_per_page = 50
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    actions = None
    deferred_fields = ()
    sortable_by = ()
    list_select_related = False

    @staticmethod
    def has_access(request):
        return request.user.is_active and request.user.is_superuser

    def has_module_permission(self, request):
        return self.has_access(request)

    def has_view_permission(self, request, obj=None):
        return self.has_access(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        match = request.resolver_match
        changelist = f"{self.opts.app_label}_{self.opts.model_name}_changelist"
        if match and match.url_name == changelist and self.deferred_fields:
            return queryset.defer(*self.deferred_fields)
        return queryset


@admin.register(CommentThread)
class CommentThreadAdmin(ReadOnlyCommentAdmin):
    list_display = (
        "id", "workspace_id", "campaign_id", "target_type",
        "visibility", "anchor_type", "status", "approval_request_id",
        "content_item_id", "content_revision", "document_version_id", "created_at",
    )
    list_filter = ("target_type", "visibility", "anchor_type", "status")
    search_fields = ("=id", "=workspace__id", "=campaign__id", "=approval_request__id", "=content_item__id", "=document__id")
    ordering = ("-created_at", "-id")
    deferred_fields = ("quoted_text",)


@admin.register(Comment)
class CommentAdmin(ReadOnlyCommentAdmin):
    list_display = (
        "id", "thread_id", "author_id", "is_initial",
        "is_deleted", "revision", "created_at", "edited_at", "deleted_at",
    )
    list_filter = ("is_initial", "is_deleted")
    search_fields = ("=id", "=thread__id", "=author__id")
    ordering = ("-created_at", "-id")
    deferred_fields = ("body",)