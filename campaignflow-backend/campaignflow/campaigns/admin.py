from django.contrib import admin

from campaignflow.campaigns.models import Campaign


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace_id", "client_id", "status", "revision", "is_archived", "created_at")
    search_fields = ("name", "=id", "=workspace__id")
    list_filter = ("status", "is_archived")
    ordering = ("-created_at", "id")
    sortable_by = ("created_at", "name")

    list_per_page = 50
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    actions = None

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        resolver_match = request.resolver_match

        if resolver_match and resolver_match.url_name == "campaigns_campaign_changelist":
            queryset = queryset.defer("description", "goal")

        return queryset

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