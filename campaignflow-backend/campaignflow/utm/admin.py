from django.contrib import admin

from .models import UTMTemplate, UTMLink, UTMLinkVersion, UTMBatchReceipt


class ReadOnlyUTMAdmin(admin.ModelAdmin):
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


@admin.register(UTMTemplate)
class UTMTemplateAdmin(ReadOnlyUTMAdmin):
    list_display = ("id", "workspace_id", "name", "naming_convention", "revision", "is_archived", "updated_at")
    search_fields = ("=id", "=workspace__id", "name")
    list_filter = ("is_archived", "naming_convention")


@admin.register(UTMLink)
class UTMLinkAdmin(ReadOnlyUTMAdmin):
    list_display = ("id", "workspace_id", "campaign_id", "content_item_id", "name", "revision", "is_archived", "updated_at")
    search_fields = ("=id", "=campaign__id", "=content_item__id", "name")
    list_filter = ("is_archived", "naming_convention")


@admin.register(UTMLinkVersion)
class UTMLinkVersionAdmin(ReadOnlyUTMAdmin):
    list_display = ("id", "link_id", "revision", "action", "created_by_id", "created_at")
    search_fields = ("=id", "=link__id")
    list_filter = ("action",)


@admin.register(UTMBatchReceipt)
class UTMBatchReceiptAdmin(ReadOnlyUTMAdmin):
    list_display = ("id", "workspace_id", "requested_by_id", "request_key", "created_at")
    search_fields = ("=id", "=request_key", "=workspace__id")
