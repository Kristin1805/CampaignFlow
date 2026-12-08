from django.contrib import admin

from .constants import CLIENT_ADMIN_PAGE_SIZE, CLIENT_DEFAULT_ORDERING
from .models import Client


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "workspace_id", "is_archived", "created_at", "updated_at")
    search_fields = ("=id", "=workspace_id", "name")
    list_filter = ("is_archived",)
    ordering = CLIENT_DEFAULT_ORDERING

    list_per_page = CLIENT_ADMIN_PAGE_SIZE
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    actions = None
    sortable_by = ()
    list_select_related = False

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        if request.resolver_match and request.resolver_match.url_name == "clients_client_changelist":
            return queryset.defer("description")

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