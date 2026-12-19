from django.contrib import admin

from .constants import ORGANIZATION_ADMIN_PAGE_SIZE
from .models import Workspace, WorkspaceMember, Skill, WorkspaceMemberSkill, WorkspaceInvitation, WorkspaceMemberAvailability, WorkspaceMemberTimeOff


class ReadOnlyOrganizationAdmin(admin.ModelAdmin):
    list_per_page = ORGANIZATION_ADMIN_PAGE_SIZE
    list_max_show_all = 0
    show_full_result_count = False
    show_facets = admin.ShowFacets.NEVER
    actions = None
    sortable_by = ()
    list_select_related = False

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


@admin.register(Workspace)
class WorkspaceAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "name", "timezone", "working_hours_per_day", "created_at")
    search_fields = ("=id", "name")
    ordering = ("name", "id")


@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_id", "user_id", "role", "created_at")
    list_filter = ("role",)
    search_fields = ("=id", "=workspace_id", "=user_id", "user__email", "workspace__name")
    ordering = ("created_at", "id")


@admin.register(Skill)
class SkillAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "code", "name")
    search_fields = ("=id", "=code", "name")
    ordering = ("name", "id")


@admin.register(WorkspaceMemberSkill)
class WorkspaceMemberSkillAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "skill_id", "created_at")
    search_fields = ("=id", "=workspace_member_id", "=skill_id")
    ordering = ("created_at", "id")


@admin.register(WorkspaceInvitation)
class WorkspaceInvitationAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_id", "email", "role", "status", "expires_at", "created_at")
    list_filter = ("status", "role")
    search_fields = ("=id", "=workspace_id", "=email")
    ordering = ("-created_at", "-id")
    exclude = ("token_hash",)

    def get_queryset(self, request):
        return super().get_queryset(request).defer("token_hash")


@admin.register(WorkspaceMemberAvailability)
class WorkspaceMemberAvailabilityAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "working_hours_per_day", "updated_at")
    search_fields = ("=id", "=workspace_member_id")
    ordering = ("-updated_at", "-id")


@admin.register(WorkspaceMemberTimeOff)
class WorkspaceMemberTimeOffAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "start_date", "end_date", "created_at")
    search_fields = ("=id", "=workspace_member_id")
    ordering = ("start_date", "end_date", "id")

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        if request.resolver_match and request.resolver_match.url_name == "organization_workspacemembertimeoff_changelist":
            return queryset.defer("reason")

        return queryset