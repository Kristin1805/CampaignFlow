from django.contrib import admin

from campaignflow.approvals.models import TaskApproval


class ReadOnlyApprovalAdmin(admin.ModelAdmin):
    list_per_page = 50
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    actions = None
    deferred_fields = ()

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
        queryset = super().get_queryset(request)
        resolver_match = request.resolver_match
        changelist_name = f"{self.opts.app_label}_{self.opts.model_name}_changelist"

        if self.deferred_fields and resolver_match and resolver_match.url_name == changelist_name:
            queryset = queryset.defer(*self.deferred_fields)

        return queryset


@admin.register(TaskApproval)
class TaskApprovalAdmin(ReadOnlyApprovalAdmin):
    list_display = ("id", "task_id", "requested_by_id", "reviewer_id", "status", "decided_by_id", "created_at", "decided_at", "cancelled_at")
    list_filter = ("status",)
    search_fields = ("=id", "=task__id", "=reviewer__id", "=requested_by__id", "=decided_by__id")
    ordering = ("-created_at", "-id")
    sortable_by = ()
    list_select_related = False
    deferred_fields = ("submission_message", "decision_comment")