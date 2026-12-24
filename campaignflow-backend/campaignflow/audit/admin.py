from django.contrib import admin
from .models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """Platform superusers only; workspace admins use the scoped API."""
    list_display=("id","occurred_at","workspace_id","resource_type","resource_id","action","source","actor_id")
    list_filter=("action","source","resource_type")
    search_fields=("=id","=workspace_id","=actor_id","=request_id","=resource_id")
    ordering=("-occurred_at","-id")
    list_per_page=50
    list_max_show_all=0
    show_full_result_count=False
    show_facets=admin.ShowFacets.NEVER
    actions=None
    sortable_by=()

    def has_module_permission(self,request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self,request,obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self,request):
        return False

    def has_change_permission(self,request,obj=None):
        return False

    def has_delete_permission(self,request,obj=None):
        return False

    def get_queryset(self,request):
        queryset=super().get_queryset(request)
        if not self.has_module_permission(request):
            return queryset.none()
        match=request.resolver_match
        if match and match.url_name=="audit_auditevent_changelist":
            return queryset.defer("before","after","changed_fields")
        return queryset
