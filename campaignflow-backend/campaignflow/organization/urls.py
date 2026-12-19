from django.urls import path

from .apis import (
    WorkspaceDetailApi, WorkspaceListCreateApi,
    WorkspaceInvitationListCreateApi, WorkspaceInvitationAcceptApi, WorkspaceInvitationRevokeApi,
    WorkspaceMemberListApi, WorkspaceMemberDetailApi,
    SkillListApi, WorkspaceMemberSkillListCreateApi, WorkspaceMemberSkillDeleteApi,
    WorkspaceMemberAvailabilityApi, WorkspaceMemberTimeOffListCreateApi, WorkspaceMemberTimeOffDeleteApi,
    WorkspaceTeamCapacityApi, WorkspaceMemberCapacityApi,
    WorkspaceTeamWorkloadApi, WorkspaceMemberWorkloadApi,
    WorkspaceWorkloadApi, IndividualWorkloadApi,
)


WORKSPACE_PREFIX = "workspaces/<uuid:workspace_id>/"
MEMBER_PREFIX = f"{WORKSPACE_PREFIX}members/<uuid:member_id>/"
INVITATION_PREFIX = f"{WORKSPACE_PREFIX}invitations/"


urlpatterns = [
    # Workspaces
    path("workspaces/", WorkspaceListCreateApi.as_view(), name="workspace-list-create"),
    path(WORKSPACE_PREFIX, WorkspaceDetailApi.as_view(), name="workspace-detail"),

    # Invitations
    path(INVITATION_PREFIX, WorkspaceInvitationListCreateApi.as_view(), name="workspace-invitation-list-create"),
    path("workspace-invitations/<str:token>/accept/", WorkspaceInvitationAcceptApi.as_view(), name="workspace-invitation-accept"),
    path(f"{INVITATION_PREFIX}<uuid:invitation_id>/", WorkspaceInvitationRevokeApi.as_view(), name="workspace-invitation-revoke"),

    # Members
    path(f"{WORKSPACE_PREFIX}members/", WorkspaceMemberListApi.as_view(), name="workspace-member-list"),
    path(MEMBER_PREFIX, WorkspaceMemberDetailApi.as_view(), name="workspace-member-detail"),

    # Skills
    path("skills/", SkillListApi.as_view(), name="skill-list"),
    path(f"{MEMBER_PREFIX}skills/", WorkspaceMemberSkillListCreateApi.as_view(), name="workspace-member-skill-list-create"),
    path(f"{MEMBER_PREFIX}skills/<uuid:skill_id>/", WorkspaceMemberSkillDeleteApi.as_view(), name="workspace-member-skill-delete"),

    # Availability
    path(f"{MEMBER_PREFIX}availability/", WorkspaceMemberAvailabilityApi.as_view(), name="workspace-member-availability"),

    # Time off
    path(f"{MEMBER_PREFIX}time-off/", WorkspaceMemberTimeOffListCreateApi.as_view(), name="workspace-member-time-off-list-create"),
    path(f"{MEMBER_PREFIX}time-off/<uuid:time_off_id>/", WorkspaceMemberTimeOffDeleteApi.as_view(), name="workspace-member-time-off-delete"),

    # Capacity
    path(f"{WORKSPACE_PREFIX}capacity/", WorkspaceTeamCapacityApi.as_view(), name="workspace-team-capacity"),
    path(f"{MEMBER_PREFIX}capacity/", WorkspaceMemberCapacityApi.as_view(), name="workspace-member-capacity"),

    # Basic workload
    path(f"{WORKSPACE_PREFIX}workload/", WorkspaceTeamWorkloadApi.as_view(), name="workspace-team-workload"),
    path(f"{MEMBER_PREFIX}workload/", WorkspaceMemberWorkloadApi.as_view(), name="workspace-member-workload"),

    # Detailed workload
    path(f"{WORKSPACE_PREFIX}workload/details/", WorkspaceWorkloadApi.as_view(), name="workspace-workload"),
    path(f"{MEMBER_PREFIX}workload/details/", IndividualWorkloadApi.as_view(), name="individual-workload"),
]