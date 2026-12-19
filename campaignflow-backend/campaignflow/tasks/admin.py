from django.contrib import admin

from campaignflow.tasks.models import Task, TaskDependency, TaskStatusHistory, TaskComment, TaskActivity


class ReadOnlyTaskAdmin(admin.ModelAdmin):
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


@admin.register(Task)
class TaskAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "title", "campaign_id", "assignee_id", "status", "priority", "is_critical", "created_at")
    list_filter = ("status", "priority", "is_critical")
    search_fields = ("title", "=id", "=campaign__id")
    ordering = ("-created_at", "-id")
    sortable_by = ("created_at",)
    deferred_fields = ("description",)


@admin.register(TaskDependency)
class TaskDependencyAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "task_id", "depends_on_task_id", "lag_hours", "created_at")
    search_fields = ("=id", "=task__id", "=depends_on_task__id")
    ordering = ("task_id", "depends_on_task_id")
    sortable_by = ()


@admin.register(TaskStatusHistory)
class TaskStatusHistoryAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "task_id", "previous_status", "new_status", "changed_by_id", "created_at")
    list_filter = ("previous_status", "new_status")
    search_fields = ("=id", "=task__id", "=changed_by__id")
    ordering = ("task_id", "-created_at", "-id")
    sortable_by = ()


@admin.register(TaskComment)
class TaskCommentAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "task_id", "author_id", "is_deleted", "created_at", "updated_at")
    list_filter = ("is_deleted",)
    search_fields = ("=id", "=task__id", "=author__id")
    ordering = ("task_id", "-created_at", "-id")
    sortable_by = ()
    deferred_fields = ("content",)


@admin.register(TaskActivity)
class TaskActivityAdmin(ReadOnlyTaskAdmin):
    list_display = ("id", "task_id", "actor_id", "action", "created_at")
    list_filter = ("action",)
    search_fields = ("=id", "=task__id", "=actor__id")
    ordering = ("task_id", "-created_at", "-id")
    sortable_by = ()
    deferred_fields = ("metadata",)