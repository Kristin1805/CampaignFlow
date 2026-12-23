from django.contrib import admin

from .models import ExportJob


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = ("id", "workspace_id", "requested_by_id", "format", "status", "rows_processed", "file_size", "created_at", "expires_at")
    list_filter = ("format", "status")
    search_fields = ("=id", "=workspace__id", "=requested_by__id")
    ordering = ("-created_at", "-id")
    list_per_page = 50
    show_full_result_count = False
    actions = None
    exclude = ("scope_manifest", "config", "request_digest", "storage_key", "run_token")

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
        return super().get_queryset(request).defer(*self.exclude)
