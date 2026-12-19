from django.contrib import admin
from campaignflow.optimizer.models import OptimizationRun

@admin.register(OptimizationRun)
class OptimizationRunAdmin(admin.ModelAdmin):
    list_display = (
        "id", "campaign", "risk", "feasible",
        "created_at", "applied_at",
    )

    list_filter = (
        "risk", "feasible",
    )

    list_select_related = ("campaign",)

    readonly_fields = tuple(field.name for field in OptimizationRun._meta.fields)

    ordering = ("-created_at", "-id")

    sortable_by = ("created_at",)

    list_per_page = 50
    list_max_show_all = 0

    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER

    actions = None

    deferred_list_fields = ("input_json", "output_json",)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        resolver_match = request.resolver_match

        changelist_name = (
            f"{self.opts.app_label}_{self.opts.model_name}_changelist"
        )

        if resolver_match and resolver_match.url_name == changelist_name:
            queryset = queryset.defer(*self.deferred_list_fields)

        return queryset

    @staticmethod
    def is_authorized(request):
        user = request.user

        return (
            user.is_authenticated
            and user.is_active
            and user.is_superuser
        )

    def has_module_permission(self, request):
        return self.is_authorized(request)

    def has_view_permission(self, request, obj=None):
        return self.is_authorized(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
