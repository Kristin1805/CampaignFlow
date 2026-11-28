from django.contrib import admin

from campaignflow.organization.models import (
    Workspace, WorkspaceMember, Skill, WorkspaceMemberSkill, WorkspaceInvitation,
    WorkspaceMemberAvailability, WorkspaceMemberTimeOff,
)


class ReadOnlyOrganizationAdmin(admin.ModelAdmin):
    show_full_result_count = False

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Workspace)
class WorkspaceAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "name", "timezone", "created_at")
    search_fields = ("name",)


@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_id", "user_id", "role", "created_at")
    list_filter = ("role",)
    search_fields = ("user__email", "workspace__name")


@admin.register(Skill)
class SkillAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")


@admin.register(WorkspaceMemberSkill)
class WorkspaceMemberSkillAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "skill_id", "created_at")


@admin.register(WorkspaceInvitation)
class WorkspaceInvitationAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_id", "email", "role", "status", "expires_at")
    list_filter = ("status", "role")
    search_fields = ("email",)
    exclude = ("token_hash",)


@admin.register(WorkspaceMemberAvailability)
class WorkspaceMemberAvailabilityAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "working_hours_per_day", "updated_at")


@admin.register(WorkspaceMemberTimeOff)
class WorkspaceMemberTimeOffAdmin(ReadOnlyOrganizationAdmin):
    list_display = ("id", "workspace_member_id", "start_date", "end_date")