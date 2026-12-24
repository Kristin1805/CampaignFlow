from django.contrib import admin
from .models import ReportTemplate, ReportSchedule, ReportRun, ReportAttempt


class ReadOnlyReportAdmin(admin.ModelAdmin):
    actions = None
    list_per_page = 50
    show_full_result_count = False

    def has_module_permission(self, request):
        return request.user.is_active and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ReportTemplate)
class TemplateAdmin(ReadOnlyReportAdmin):
    list_display = ("id", "workspace_id", "name", "report_type", "audience", "revision", "is_active")
    list_filter = ("report_type", "audience", "is_active")
    search_fields = ("=id", "name", "=workspace__id")


@admin.register(ReportSchedule)
class ScheduleAdmin(ReadOnlyReportAdmin):
    list_display = ("id", "template_id", "name", "frequency", "is_active", "next_run_at", "last_run_at")
    list_filter = ("frequency", "is_active")


@admin.register(ReportRun)
class RunAdmin(ReadOnlyReportAdmin):
    list_display = ("id", "workspace_id", "report_type", "status", "format", "progress", "attempts", "created_at")
    list_filter = ("status", "format", "audience")
    search_fields = ("=id", "=workspace__id", "name")

    def get_queryset(self, request):
        result = super().get_queryset(request)
        return result.defer("config") if request.resolver_match and request.resolver_match.url_name == "reports_reportrun_changelist" else result


@admin.register(ReportAttempt)
class AttemptAdmin(ReadOnlyReportAdmin):
    list_display = ("run_id", "number", "status", "started_at", "finished_at", "error_code")
    list_filter = ("status",)
