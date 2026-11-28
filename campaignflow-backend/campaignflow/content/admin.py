from django.contrib import admin

from campaignflow.content.models import (
    ContentItem, ContentPlatform, ContentFormat,
    ContentStatusHistory, PostingPlanPreference,
)


class ReadOnlyContentAdmin(admin.ModelAdmin):
    actions = None
    list_per_page = 50
    list_max_show_all = 200
    show_full_result_count = False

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


@admin.register(ContentPlatform)
class ContentPlatformAdmin(ReadOnlyContentAdmin):
    list_display = (
        "name", "code", "workspace",
        "is_default", "created_at",
    )

    list_filter = ("is_default",)

    search_fields = (
        "name", "code", "workspace__name",
    )

    list_select_related = ("workspace",)

    ordering = ("name", "id")


@admin.register(ContentFormat)
class ContentFormatAdmin(ReadOnlyContentAdmin):
    list_display = (
        "name", "code", "workspace",
        "is_default", "created_at",
    )

    list_filter = ("is_default",)

    search_fields = (
        "name", "code", "workspace__name",
    )

    list_select_related = ("workspace",)

    ordering = ("name", "id")


@admin.register(ContentItem)
class ContentItemAdmin(ReadOnlyContentAdmin):
    list_display = (
        "title", "campaign", "platform", "content_format",
        "status", "assignee", "publication_at", "is_archived",
    )

    list_filter = (
        "status", "is_archived",
        "publication_at", "created_at",
    )

    search_fields = (
        "title", "topic",
        "campaign__name",
        "campaign__workspace__name",
        "assignee__user__email",
    )

    list_select_related = (
        "campaign", "campaign__workspace",
        "platform", "content_format",
        "assignee", "assignee__user",
        "related_task", "created_by", "updated_by",
    )

    ordering = ("-created_at", "id")


@admin.register(ContentStatusHistory)
class ContentStatusHistoryAdmin(ReadOnlyContentAdmin):
    list_display = (
        "content_item", "previous_status",
        "new_status", "changed_by", "created_at",
    )

    list_filter = (
        "previous_status", "new_status", "created_at",
    )

    search_fields = (
        "content_item__title",
        "content_item__campaign__name",
        "content_item__campaign__workspace__name",
        "changed_by__email",
    )

    list_select_related = (
        "content_item", "changed_by",
    )

    ordering = ("-created_at", "id")


@admin.register(PostingPlanPreference)
class PostingPlanPreferenceAdmin(ReadOnlyContentAdmin):
    list_display = (
        "id", "workspace", "user",
        "default_ordering", "default_grouping", "updated_at",
    )

    list_filter = (
        "default_grouping", "created_at", "updated_at",
    )

    search_fields = (
        "workspace__name",
        "user__email",
    )

    list_select_related = ("workspace", "user")

    ordering = ("-updated_at", "id")