from django.contrib import admin

from .models import (MediaBlob, MediaAsset, MediaAssetVersion, MediaCollection,
                     MediaCollectionEntry, TaskMediaAttachment, CreativeTaskMapping,
                     MediaPostingPlan, MediaPostingPlanSlot)


class ReadOnlyMediaAdmin(admin.ModelAdmin):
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


@admin.register(MediaAsset)
class AssetAdmin(ReadOnlyMediaAdmin):
    list_display = ("id", "workspace_id", "campaign_id", "name", "latest_revision", "is_archived")
    search_fields = ("=id", "name")
    list_filter = ("is_archived",)


@admin.register(MediaBlob)
class BlobAdmin(ReadOnlyMediaAdmin):
    list_display = ("id", "workspace_id", "kind", "size", "preview_status", "preview_attempts")
    list_filter = ("kind", "preview_status")
    search_fields = ("=id", "=sha256")


for model in (MediaAssetVersion, MediaCollection, MediaCollectionEntry, TaskMediaAttachment,
              CreativeTaskMapping, MediaPostingPlan, MediaPostingPlanSlot):
    admin.site.register(model, ReadOnlyMediaAdmin)
