from decimal import Decimal

from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.permissions import WorkspacePermission, WorkspaceAvailabilityPermission
from campaignflow.organization.selectors import WorkspaceSelector, WorkspaceInvitationSelector, WorkspaceMemberSelector, \
    SkillSelector, WorkspaceMemberAvailabilitySelector, WorkspaceMemberTimeOffSelector, WorkspaceCapacitySelector
from campaignflow.organization.services import WorkspaceService, WorkspaceInvitationService, WorkspaceMemberService, \
    WorkspaceMemberSkillService, WorkspaceMemberAvailabilityService, WorkspaceMemberTimeOffService, \
    WorkspaceCapacityService, WorkspaceWorkloadService
from campaignflow.tasks.selectors import TaskWorkloadSelector
from campaignflow.organization.serializers import (
    WorkspaceOutputSerializer, WorkspaceListCreateInputSerializer, WorkspaceDetailInputSerializer,
    WorkspaceInvitationListCreateInputSerializer, WorkspaceInvitationListCreateOutputSerializer, WorkspaceInvitationAcceptOutputSerializer,
    WorkspaceMemberOutputSerializer, WorkspaceMemberDetailInputSerializer, SkillListOutputSerializer,
    WorkspaceMemberSkillListCreateInputSerializer, WorkspaceMemberSkillListCreateOutputSerializer, WorkspaceMemberAvailabilityInputSerializer,
    WorkspaceMemberAvailabilityOutputSerializer, WorkspaceMemberTimeOffListCreateInputSerializer, WorkspaceMemberTimeOffListCreateOutputSerializer,
    WorkspaceCapacityQuerySerializer, WorkspaceMemberCapacityOutputSerializer, WorkspaceTeamCapacityOutputSerializer,
    WorkspaceMemberWorkloadOutputSerializer, WorkspaceTeamWorkloadOutputSerializer, WorkspaceWorkloadFilterSerializer,
    IndividualWorkloadFilterSerializer, WorkloadMetricsSerializer, WorkloadStatusMetricsSerializer,
    DailyWorkloadSerializer, WeeklyWorkloadSerializer, CampaignWorkloadSerializer,
    WorkloadConflictSerializer, MemberWorkloadSerializer, WorkspaceWorkloadSummarySerializer,
    WorkspaceWorkloadTaskSummarySerializer, WorkspaceWorkloadOutputSerializer, IndividualWorkloadOutputSerializer,
)


from campaignflow.organization.pagination import WorkspacePagination, WorkspaceInvitationPagination, WorkspaceMemberPagination, SkillPagination, WorkspaceMemberSkillPagination, WorkspaceMemberTimeOffPagination


class OrganizationBaseApi(PrivateApi):
    pagination_class = None

    def paginate_results(self, *, request, queryset, transform):
        duplicates = {key: "Multiple values are not allowed." for key in request.query_params if len(request.query_params.getlist(key)) > 1}
        if duplicates:
            raise ValidationError(duplicates)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(self.OutputSerializer(transform(page), many=True).data)

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)
        if membership is None:
            raise NotFound("Workspace not found.")
        return membership


class WorkspaceListCreateApi(OrganizationBaseApi):
    pagination_class = WorkspacePagination
    InputSerializer = WorkspaceListCreateInputSerializer

    OutputSerializer = WorkspaceOutputSerializer

    def get(self, request, *args, **kwargs):
        memberships = WorkspaceSelector.get_user_workspaces(user=request.user,)

        return self.paginate_results(request=request, queryset=memberships, transform=lambda page: [WorkspaceSelector.serialize_workspace(workspace=membership.workspace, role=membership.role).serialize() for membership in page])

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        workspace = WorkspaceService.create(user=request.user, **serializer.validated_data,)

        result = WorkspaceSelector.serialize_workspace(workspace=workspace, role=WorkspaceMember.Role.ADMIN,)

        return Response(self.OutputSerializer(result.serialize()).data, status=status.HTTP_201_CREATED,)


class WorkspaceDetailApi(OrganizationBaseApi):
    InputSerializer = WorkspaceDetailInputSerializer

    OutputSerializer = WorkspaceOutputSerializer

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=user)

        return membership

    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user,)

        result = WorkspaceSelector.serialize_workspace(workspace=membership.workspace, role=membership.role,)

        return Response(self.OutputSerializer(result.serialize()).data,)

    def patch(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user,)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        workspace = WorkspaceService.update(workspace=membership.workspace, acting_member=membership, data=serializer.validated_data,)

        result = WorkspaceSelector.serialize_workspace(workspace=workspace, role=membership.role,)

        return Response(self.OutputSerializer(result.serialize()).data,)


class WorkspaceInvitationListCreateApi(OrganizationBaseApi):
    pagination_class = WorkspaceInvitationPagination
    InputSerializer = WorkspaceInvitationListCreateInputSerializer

    OutputSerializer = WorkspaceInvitationListCreateOutputSerializer

    @staticmethod
    def get_workspace(*, workspace_id, user):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=user)

        if membership.role != WorkspaceMember.Role.ADMIN:
            raise PermissionDenied("Only workspace admins can manage invitations.")

        return membership.workspace

    def get(self, request, workspace_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)
        invitations = WorkspaceInvitationSelector.get_workspace_invitations(workspace=workspace)

        return self.paginate_results(request=request, queryset=invitations, transform=lambda page: page)

    def post(self, request, workspace_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = WorkspaceInvitationService(workspace=workspace, acting_user=request.user)
        invitation, _ = service.create_invitation(**serializer.validated_data)

        result = WorkspaceInvitationSelector.serialize_invitation(invitation=invitation)

        return Response(self.OutputSerializer(result.serialize()).data, status=status.HTTP_201_CREATED)


class WorkspaceInvitationAcceptApi(OrganizationBaseApi):
    OutputSerializer = WorkspaceInvitationAcceptOutputSerializer

    def post(self, request, token, *args, **kwargs):
        member = WorkspaceInvitationService.accept_invitation(token=token, user=request.user)

        return Response(self.OutputSerializer({
            "id": member.id,
            "workspace_id": member.workspace_id,
            "user_id": member.user_id,
            "role": member.role,
        }).data, status=status.HTTP_200_OK)


class WorkspaceInvitationRevokeApi(OrganizationBaseApi):
    def delete(self, request, workspace_id, invitation_id, *args, **kwargs):
        workspace = WorkspaceInvitationListCreateApi.get_workspace(workspace_id=workspace_id, user=request.user)
        service = WorkspaceInvitationService(workspace=workspace, acting_user=request.user)
        service.revoke_invitation(invitation_id=invitation_id)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMemberListApi(OrganizationBaseApi):
    pagination_class = WorkspaceMemberPagination
    OutputSerializer = WorkspaceMemberOutputSerializer

    def get(self, request, workspace_id, *args, **kwargs):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=request.user)

        members = WorkspaceMemberSelector.get_workspace_members(workspace=membership.workspace)

        return self.paginate_results(request=request, queryset=members, transform=lambda page: page)


class WorkspaceMemberDetailApi(OrganizationBaseApi):
    InputSerializer = WorkspaceMemberDetailInputSerializer

    OutputSerializer = WorkspaceMemberOutputSerializer

    @staticmethod
    def get_workspace(*, workspace_id, user):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=user)

        return membership.workspace

    @staticmethod
    def get_member(*, workspace, member_id):
        member = WorkspaceMemberSelector.get_by_id(workspace=workspace, member_id=member_id)

        if member is None:
            raise NotFound("Workspace member not found.")

        return member

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)
        member = self.get_member(workspace=workspace, member_id=member_id)

        result = WorkspaceMemberSelector.get_member_data(member)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)

    def patch(self, request, workspace_id, member_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)

        WorkspacePermission.require_admin(user=request.user, workspace=workspace)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        member = self.get_member(workspace=workspace, member_id=member_id)
        service = WorkspaceMemberService(workspace=workspace, acting_user=request.user)

        member = service.update_role(member=member, role=serializer.validated_data["role"])
        result = WorkspaceMemberSelector.get_member_data(member)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)

    def delete(self, request, workspace_id, member_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)

        WorkspacePermission.require_admin(user=request.user, workspace=workspace)

        member = self.get_member(workspace=workspace, member_id=member_id)
        service = WorkspaceMemberService(workspace=workspace, acting_user=request.user)

        service.delete_member(member=member)

        return Response(status=status.HTTP_204_NO_CONTENT)


class SkillListApi(OrganizationBaseApi):
    pagination_class = SkillPagination
    OutputSerializer = SkillListOutputSerializer

    def get(self, request, *args, **kwargs):
        skills = SkillSelector.get_all_skills()
        return self.paginate_results(request=request, queryset=skills, transform=lambda page: page)


class WorkspaceMemberSkillListCreateApi(OrganizationBaseApi):
    pagination_class = WorkspaceMemberSkillPagination
    InputSerializer = WorkspaceMemberSkillListCreateInputSerializer

    OutputSerializer = WorkspaceMemberSkillListCreateOutputSerializer

    @staticmethod
    def get_workspace_member(*, workspace_id, member_id, user):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=user)

        member = WorkspaceMemberSelector.get_by_id(workspace=membership.workspace, member_id=member_id)

        if member is None:
            raise NotFound("Workspace member not found.")

        return membership.workspace, member

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = self.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)

        member_skills = SkillSelector.get_member_skills(workspace_member=member)
        return self.paginate_results(request=request, queryset=member_skills, transform=lambda page: [SkillSelector.get_member_skill_data(member_skill) for member_skill in page])

    def post(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = self.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)

        WorkspacePermission.require_admin(user=request.user, workspace=workspace)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        skill = SkillSelector.get_by_id(skill_id=serializer.validated_data["skill_id"])

        if skill is None:
            raise NotFound("Skill not found.")

        service = WorkspaceMemberSkillService(workspace=workspace, acting_user=request.user)
        member_skill = service.assign_skill(workspace_member=member, skill=skill)

        result = SkillSelector.get_member_skill_data(member_skill)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_201_CREATED)


class WorkspaceMemberSkillDeleteApi(OrganizationBaseApi):
    def delete(self, request, workspace_id, member_id, skill_id, *args, **kwargs):
        workspace, member = WorkspaceMemberSkillListCreateApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user,)

        WorkspacePermission.require_admin(user=request.user, workspace=workspace)

        skill = SkillSelector.get_by_id(skill_id=skill_id)

        if skill is None:
            raise NotFound("Skill not found.")

        service = WorkspaceMemberSkillService(workspace=workspace, acting_user=request.user)
        service.remove_skill(workspace_member=member, skill=skill)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMemberAvailabilityApi(OrganizationBaseApi):
    InputSerializer = WorkspaceMemberAvailabilityInputSerializer

    OutputSerializer = WorkspaceMemberAvailabilityOutputSerializer

    @staticmethod
    def get_workspace_member(*, workspace_id, member_id, user):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=user)

        member = WorkspaceMemberSelector.get_by_id(workspace=membership.workspace, member_id=member_id)

        if member is None:
            raise NotFound("Workspace member not found.")

        return membership.workspace, member

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = self.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_view(user=request.user, workspace=workspace)

        result = WorkspaceMemberAvailabilitySelector.get_effective_availability(workspace_member=member)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)

    def patch(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = self.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_manage(user=request.user, workspace=workspace, target_member=member)

        serializer = self.InputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        service = WorkspaceMemberAvailabilityService(workspace=workspace, acting_user=request.user)
        service.update(workspace_member=member, data=serializer.validated_data)
        member.refresh_from_db()

        result = WorkspaceMemberAvailabilitySelector.get_effective_availability(workspace_member=member)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberTimeOffListCreateApi(OrganizationBaseApi):
    pagination_class = WorkspaceMemberTimeOffPagination
    InputSerializer = WorkspaceMemberTimeOffListCreateInputSerializer

    OutputSerializer = WorkspaceMemberTimeOffListCreateOutputSerializer

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_view(user=request.user, workspace=workspace)

        time_off_periods = WorkspaceMemberTimeOffSelector.get_member_time_off(workspace_member=member)
        return self.paginate_results(request=request, queryset=time_off_periods, transform=lambda page: page)

    def post(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_manage(user=request.user, workspace=workspace, target_member=member)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = WorkspaceMemberTimeOffService(workspace=workspace, acting_user=request.user)
        time_off = service.create(workspace_member=member, **serializer.validated_data)

        result = WorkspaceMemberTimeOffSelector.get_time_off_data(time_off)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_201_CREATED)


class WorkspaceMemberTimeOffDeleteApi(OrganizationBaseApi):
    def delete(self, request, workspace_id, member_id, time_off_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_manage(user=request.user, workspace=workspace, target_member=member)

        service = WorkspaceMemberTimeOffService(workspace=workspace, acting_user=request.user)
        service.delete(workspace_member=member, time_off_id=time_off_id)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceTeamCapacityApi(OrganizationBaseApi):
    OutputSerializer = WorkspaceTeamCapacityOutputSerializer

    def get(self, request, workspace_id, *args, **kwargs):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=request.user)

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        result = WorkspaceCapacityService.calculate_team_capacity(workspace=membership.workspace, **serializer.validated_data,)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberCapacityApi(OrganizationBaseApi):
    OutputSerializer = WorkspaceMemberCapacityOutputSerializer

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=request.user)

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        member = WorkspaceCapacitySelector.get_member(workspace=membership.workspace, member_id=member_id, **serializer.validated_data,)

        if member is None:
            raise NotFound("Workspace member not found.")

        result = WorkspaceCapacityService.calculate_member_capacity(member=member, **serializer.validated_data,)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceTeamWorkloadApi(OrganizationBaseApi):
    OutputSerializer = WorkspaceTeamWorkloadOutputSerializer

    def get(self, request, workspace_id, *args, **kwargs):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=request.user)

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        dates = serializer.validated_data

        capacity = WorkspaceCapacityService.calculate_team_capacity(workspace=membership.workspace, **dates)

        task_totals = TaskWorkloadSelector.get_workspace_task_totals(
            workspace=membership.workspace, **dates,
        )

        result = WorkspaceWorkloadService.calculate_team_workload(
            workspace_id=membership.workspace.id,
            member_capacities=capacity["members"],
            task_totals=task_totals,
            **dates,
        )

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberWorkloadApi(OrganizationBaseApi):
    OutputSerializer = WorkspaceMemberWorkloadOutputSerializer

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        membership = OrganizationBaseApi.get_membership(workspace_id=workspace_id, user=request.user)

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        dates = serializer.validated_data

        member = WorkspaceCapacitySelector.get_member(workspace=membership.workspace, member_id=member_id, **dates,)

        if member is None:
            raise NotFound("Workspace member not found.")

        capacity = WorkspaceCapacityService.calculate_member_capacity(member=member, **dates)

        task_totals = TaskWorkloadSelector.get_workspace_task_totals(workspace=membership.workspace, member_ids=[member.id], **dates,)

        totals = task_totals.get(member.id, {"assigned_hours": Decimal("0"), "active_tasks_count": 0})

        result = WorkspaceWorkloadService.calculate_member_workload(capacity=capacity, assigned_hours=totals["assigned_hours"], active_tasks_count=totals["active_tasks_count"],)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceWorkloadApi(OrganizationBaseApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = WorkspaceWorkloadFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)

        result = WorkspaceWorkloadService.get_workload(workspace_id=workspace_id, user=request.user, filters=filters.validated_data,)

        return Response(WorkspaceWorkloadOutputSerializer(instance=result).data, status=status.HTTP_200_OK,)


class IndividualWorkloadApi(OrganizationBaseApi):

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        filters = IndividualWorkloadFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)

        result = WorkspaceWorkloadService.get_individual_workload(
            workspace_id=workspace_id,
            member_id=member_id,
            user=request.user,
            filters=filters.validated_data,
        )

        return Response(IndividualWorkloadOutputSerializer(instance=result).data, status=status.HTTP_200_OK,)