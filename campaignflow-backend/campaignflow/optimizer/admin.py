from django.contrib import admin
from campaignflow.optimizer.models import OptimizationRun

@admin.register(OptimizationRun)
class OptimizationRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'campaign', 'risk', 'feasible', 'created_at', 'applied_at')
    list_filter = ('risk', 'feasible')
    list_select_related = ('campaign', 'requested_by')
    readonly_fields = tuple(f.name for f in OptimizationRun._meta.fields)
    def has_view_permission(self, request, obj=None): return request.user.is_superuser
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
