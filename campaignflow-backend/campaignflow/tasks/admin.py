from django.contrib import admin

from campaignflow.tasks.models import Task, TaskDependency, TaskStatusHistory, TaskComment, TaskActivity


class ReadOnlyTaskAdmin(admin.ModelAdmin):
    show_full_result_count = False

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Task)
class TaskAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "title", "campaign_id", "status", "priority", "created_at")
    list_filter = ("status", "priority")
    search_fields = ("title",)


admin.site.register((TaskDependency, TaskStatusHistory, TaskComment, TaskActivity), ReadOnlyTaskAdmin)
