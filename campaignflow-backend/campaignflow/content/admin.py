from django.contrib import admin

from campaignflow.content.models import (
    ContentItem, ContentPlatform, ContentFormat,
    ContentStatusHistory, PostingPlanPreference,
)


class ReadOnlyContentAdmin(admin.ModelAdmin):
    actions = None
    list_per_page = 50
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER

    deferred_list_fields = ()

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        resolver_match = request.resolver_match

        if (
            self.deferred_list_fields
            and resolver_match is not None
            and resolver_match.url_name
            == f"{self.opts.app_label}_{self.opts.model_name}_changelist"
        ):
            queryset = queryset.defer(*self.deferred_list_fields)

        return queryset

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


class ContentDefinitionAdmin(ReadOnlyContentAdmin):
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


@admin.register(ContentPlatform)
class ContentPlatformAdmin(ContentDefinitionAdmin):
    pass


@admin.register(ContentFormat)
class ContentFormatAdmin(ContentDefinitionAdmin):
    pass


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
    )

    deferred_list_fields = (
        "description", "copy", "creative_instructions",
        "cta", "destination_url", "utm_url",
        "hashtags", "internal_notes",
    )

    ordering = ("-created_at", "-id")

    sortable_by = (
        "title", "status", "publication_at", "is_archived",
    )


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

    deferred_list_fields = (
        "comment",
        "content_item__description",
        "content_item__copy",
        "content_item__creative_instructions",
        "content_item__cta",
        "content_item__destination_url",
        "content_item__utm_url",
        "content_item__hashtags",
        "content_item__internal_notes",
    )

    ordering = ("-created_at", "-id")

    sortable_by = (
        "previous_status", "new_status", "created_at",
    )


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

    deferred_list_fields = (
        "visible_columns", "column_order",
        "column_widths", "default_filters",
    )

    ordering = ("-updated_at", "-id")

    sortable_by = (
        "default_ordering", "default_grouping", "updated_at",
    )
