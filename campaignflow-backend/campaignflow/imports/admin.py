from django.contrib import admin
from .models import ImportJob, ImportRow


class ImportReadOnlyAdmin(admin.ModelAdmin):
    list_per_page = 50
    show_full_result_count = False
    actions = None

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


@admin.register(ImportJob)
class ImportJobAdmin(ImportReadOnlyAdmin):
    list_display = ("id", "workspace_id", "campaign_id", "target", "status", "preview_revision", "created_at")
    list_filter = ("target", "status")
    search_fields = ("=id", "source_filename")
    ordering = ("-created_at", "-id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("config", "summary", "error")


@admin.register(ImportRow)
class ImportRowAdmin(ImportReadOnlyAdmin):
    list_display = ("id", "job_id", "preview_revision", "row_number", "action", "target_id", "result_id")
    list_filter = ("action",)
    search_fields = ("=id", "=job__id", "=target_id")
    ordering = ("-created_at", "-id")

    def get_queryset(self, request):
        return super().get_queryset(request).defer("raw_values", "payload", "errors")
