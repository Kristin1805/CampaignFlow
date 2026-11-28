from decimal import Decimal

from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from campaignflow.organization.enums import WorkloadStatus
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.permissions import WorkspacePermission, WorkspaceAvailabilityPermission
from campaignflow.organization.selectors import WorkspaceSelector, WorkspaceInvitationSelector, WorkspaceMemberSelector, \
    SkillSelector, WorkspaceMemberAvailabilitySelector, WorkspaceMemberTimeOffSelector, WorkspaceCapacitySelector
from campaignflow.organization.services import WorkspaceService, WorkspaceInvitationService, WorkspaceMemberService, \
    WorkspaceMemberSkillService, WorkspaceMemberAvailabilityService, WorkspaceMemberTimeOffService, \
    WorkspaceCapacityService, WorkspaceWorkloadService
from campaignflow.organization.validators import validate_timezone, validate_working_days
from campaignflow.tasks.selectors import TaskWorkloadSelector


class WorkspaceOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    timezone = serializers.CharField()
    working_days = serializers.ListField(child=serializers.IntegerField(),)
    working_hours_per_day = serializers.IntegerField()
    role = serializers.CharField()


class WorkspaceListCreateApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        name = serializers.CharField(max_length=150, allow_blank=False,)
        timezone = serializers.CharField(max_length=64, required=False, default="Europe/Sofia", validators=[validate_timezone],)
        working_days = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6,), required=False, validators=[validate_working_days],)
        working_hours_per_day = serializers.IntegerField(min_value=1, max_value=24, required=False, default=8,)

    OutputSerializer = WorkspaceOutputSerializer

    def get(self, request, *args, **kwargs):
        memberships = WorkspaceSelector.get_user_workspaces(user=request.user,)

        results = [
            WorkspaceSelector.serialize_workspace(workspace=membership.workspace, role=membership.role,).serialize()
            for membership in memberships
        ]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK,)

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        workspace = WorkspaceService.create(user=request.user, **serializer.validated_data,)

        result = WorkspaceSelector.serialize_workspace(workspace=workspace, role=WorkspaceMember.Role.ADMIN,)

        return Response(self.OutputSerializer(result.serialize()).data, status=status.HTTP_201_CREATED,)


class WorkspaceDetailApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        name = serializers.CharField(max_length=150, allow_blank=False, required=False,)
        timezone = serializers.CharField(max_length=64, required=False, validators=[validate_timezone],)
        working_days = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6,), required=False, validators=[validate_working_days],)
        working_hours_per_day = serializers.IntegerField(min_value=1, max_value=24, required=False,)

    OutputSerializer = WorkspaceOutputSerializer

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user,)

        if membership is None:
            raise NotFound("Workspace not found.")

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


class WorkspaceInvitationListCreateApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        email = serializers.EmailField(max_length=254)
        role = serializers.ChoiceField(choices=WorkspaceMember.Role.choices, default=WorkspaceMember.Role.MEMBER)

    class OutputSerializer(serializers.Serializer):
        id = serializers.UUIDField()
        workspace_id = serializers.UUIDField()
        email = serializers.EmailField()
        role = serializers.CharField()
        status = serializers.CharField()
        expires_at = serializers.DateTimeField()
        created_at = serializers.DateTimeField()

    @staticmethod
    def get_workspace(*, workspace_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        if membership.role != WorkspaceMember.Role.ADMIN:
            raise PermissionDenied("Only workspace admins can manage invitations.")

        return membership.workspace

    def get(self, request, workspace_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)
        invitations = WorkspaceInvitationSelector.get_workspace_invitations(workspace=workspace)

        results = [
            WorkspaceInvitationSelector.serialize_invitation(invitation=invitation).serialize()
            for invitation in invitations
        ]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, workspace_id, *args, **kwargs):
        workspace = self.get_workspace(workspace_id=workspace_id, user=request.user)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = WorkspaceInvitationService(workspace=workspace, acting_user=request.user)
        invitation, token = service.create_invitation(**serializer.validated_data)

        result = WorkspaceInvitationSelector.serialize_invitation(invitation=invitation)

        return Response(self.OutputSerializer(result.serialize()).data, status=status.HTTP_201_CREATED)


class WorkspaceInvitationAcceptApi(PrivateApi):
    class OutputSerializer(serializers.Serializer):
        id = serializers.UUIDField()
        workspace_id = serializers.UUIDField()
        user_id = serializers.UUIDField()
        role = serializers.CharField()

    def post(self, request, token, *args, **kwargs):
        member = WorkspaceInvitationService.accept_invitation(token=token, user=request.user)

        return Response(self.OutputSerializer({
            "id": member.id,
            "workspace_id": member.workspace_id,
            "user_id": member.user_id,
            "role": member.role,
        }).data, status=status.HTTP_200_OK)


class WorkspaceInvitationRevokeApi(PrivateApi):
    def delete(self, request, workspace_id, invitation_id, *args, **kwargs):
        workspace = WorkspaceInvitationListCreateApi.get_workspace(workspace_id=workspace_id, user=request.user)
        service = WorkspaceInvitationService(workspace=workspace, acting_user=request.user)
        service.revoke_invitation(invitation_id=invitation_id)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMemberOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    role = serializers.CharField()
    created_at = serializers.DateTimeField()


class WorkspaceMemberListApi(PrivateApi):
    OutputSerializer = WorkspaceMemberOutputSerializer

    def get(self, request, workspace_id, *args, **kwargs):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)

        if membership is None:
            raise NotFound("Workspace not found.")

        members = WorkspaceMemberSelector.get_workspace_members(workspace=membership.workspace)

        results = [WorkspaceMemberSelector.get_member_data(member) for member in members]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK)


class WorkspaceMemberDetailApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        role = serializers.ChoiceField(choices=WorkspaceMember.Role.choices, required=True)

    OutputSerializer = WorkspaceMemberOutputSerializer

    @staticmethod
    def get_workspace(*, workspace_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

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


class SkillListApi(PrivateApi):
    class OutputSerializer(serializers.Serializer):
        id = serializers.UUIDField()
        code = serializers.CharField()
        name = serializers.CharField()

    def get(self, request, *args, **kwargs):
        skills = SkillSelector.get_all_skills()
        results = [SkillSelector.get_skill_data(skill) for skill in skills]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK)


class WorkspaceMemberSkillListCreateApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        skill_id = serializers.UUIDField(required=True)

    class OutputSerializer(serializers.Serializer):
        id = serializers.UUIDField()
        workspace_member_id = serializers.UUIDField()
        skill_id = serializers.UUIDField()
        skill_code = serializers.CharField()
        skill_name = serializers.CharField()
        created_at = serializers.DateTimeField()

    @staticmethod
    def get_workspace_member(*, workspace_id, member_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

        member = WorkspaceMemberSelector.get_by_id(workspace=membership.workspace, member_id=member_id)

        if member is None:
            raise NotFound("Workspace member not found.")

        return membership.workspace, member

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = self.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)

        member_skills = SkillSelector.get_member_skills(workspace_member=member)
        results = [SkillSelector.get_member_skill_data(member_skill) for member_skill in member_skills]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK)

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


class WorkspaceMemberSkillDeleteApi(PrivateApi):
    def delete(self, request, workspace_id, member_id, skill_id, *args, **kwargs):
        workspace, member = WorkspaceMemberSkillListCreateApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user,)

        WorkspacePermission.require_admin(user=request.user, workspace=workspace)

        skill = SkillSelector.get_by_id(skill_id=skill_id)

        if skill is None:
            raise NotFound("Skill not found.")

        service = WorkspaceMemberSkillService(workspace=workspace, acting_user=request.user)
        service.remove_skill(workspace_member=member, skill=skill)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceMemberAvailabilityApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        working_days = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=6), required=False, allow_null=True)
        working_hours_per_day = serializers.IntegerField(min_value=1, max_value=24, required=False, allow_null=True)

        def validate_working_days(self, value):
            if value is not None:
                validate_working_days(value)
            return value

    class OutputSerializer(serializers.Serializer):
        workspace_member_id = serializers.UUIDField()
        working_days = serializers.ListField(child=serializers.IntegerField())
        working_hours_per_day = serializers.IntegerField()
        custom_working_days = serializers.ListField(child=serializers.IntegerField(), allow_null=True)
        custom_working_hours_per_day = serializers.IntegerField(allow_null=True)

    @staticmethod
    def get_workspace_member(*, workspace_id, member_id, user):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)

        if membership is None:
            raise NotFound("Workspace not found.")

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

        result = WorkspaceMemberAvailabilitySelector.get_effective_availability(workspace_member=member)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberTimeOffListCreateApi(PrivateApi):
    class InputSerializer(serializers.Serializer):
        start_date = serializers.DateField()
        end_date = serializers.DateField()
        reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

        def validate(self, attrs):
            if attrs["start_date"] > attrs["end_date"]:
                raise serializers.ValidationError({"end_date": "End date must be on or after start date."})
            return attrs

    class OutputSerializer(serializers.Serializer):
        id = serializers.UUIDField()
        workspace_member_id = serializers.UUIDField()
        start_date = serializers.DateField()
        end_date = serializers.DateField()
        reason = serializers.CharField(allow_blank=True)
        created_at = serializers.DateTimeField()

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_view(user=request.user, workspace=workspace)

        time_off_periods = WorkspaceMemberTimeOffSelector.get_member_time_off(workspace_member=member)
        results = [WorkspaceMemberTimeOffSelector.get_time_off_data(time_off) for time_off in time_off_periods]

        return Response(self.OutputSerializer(results, many=True).data, status=status.HTTP_200_OK)

    def post(self, request, workspace_id, member_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_manage(user=request.user, workspace=workspace, target_member=member)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = WorkspaceMemberTimeOffService(workspace=workspace, acting_user=request.user)
        time_off = service.create(workspace_member=member, **serializer.validated_data)

        result = WorkspaceMemberTimeOffSelector.get_time_off_data(time_off)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_201_CREATED)


class WorkspaceMemberTimeOffDeleteApi(PrivateApi):
    def delete(self, request, workspace_id, member_id, time_off_id, *args, **kwargs):
        workspace, member = WorkspaceMemberAvailabilityApi.get_workspace_member(workspace_id=workspace_id, member_id=member_id, user=request.user)
        WorkspaceAvailabilityPermission.require_manage(user=request.user, workspace=workspace, target_member=member)

        service = WorkspaceMemberTimeOffService(workspace=workspace, acting_user=request.user)
        service.delete(workspace_member=member, time_off_id=time_off_id)

        return Response(status=status.HTTP_204_NO_CONTENT)


class WorkspaceCapacityQuerySerializer(serializers.Serializer):
    start_date = serializers.DateField(required=True)
    end_date = serializers.DateField(required=True)

    def validate(self, attrs):
        start_date = attrs["start_date"]
        end_date = attrs["end_date"]

        if start_date > end_date:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})

        if (end_date - start_date).days > 365:
            raise serializers.ValidationError({"end_date": "Date range cannot exceed 366 calendar days."})

        return attrs


class WorkspaceMemberCapacityOutputSerializer(serializers.Serializer):
    class DailyCapacitySerializer(serializers.Serializer):
        date = serializers.DateField()
        is_working_day = serializers.BooleanField()
        is_time_off = serializers.BooleanField()
        available_hours = serializers.IntegerField()

    workspace_member_id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    working_days = serializers.ListField(child=serializers.IntegerField())
    working_hours_per_day = serializers.IntegerField()
    total_working_days = serializers.IntegerField()
    unavailable_days = serializers.IntegerField()
    total_available_hours = serializers.IntegerField()
    daily_capacity = DailyCapacitySerializer(many=True)


class WorkspaceTeamCapacityApi(PrivateApi):
    class OutputSerializer(serializers.Serializer):
        workspace_id = serializers.UUIDField()
        start_date = serializers.DateField()
        end_date = serializers.DateField()
        total_members = serializers.IntegerField()
        total_working_days = serializers.IntegerField()
        total_unavailable_days = serializers.IntegerField()
        total_available_hours = serializers.IntegerField()
        members = WorkspaceMemberCapacityOutputSerializer(many=True)

    def get(self, request, workspace_id, *args, **kwargs):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)

        if membership is None:
            raise NotFound("Workspace not found.")

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        result = WorkspaceCapacityService.calculate_team_capacity(workspace=membership.workspace, **serializer.validated_data,)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberCapacityApi(PrivateApi):
    OutputSerializer = WorkspaceMemberCapacityOutputSerializer

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)

        if membership is None:
            raise NotFound("Workspace not found.")

        serializer = WorkspaceCapacityQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        member = WorkspaceCapacitySelector.get_member(workspace=membership.workspace, member_id=member_id, **serializer.validated_data,)

        if member is None:
            raise NotFound("Workspace member not found.")

        result = WorkspaceCapacityService.calculate_member_capacity(member=member, **serializer.validated_data,)

        return Response(self.OutputSerializer(result).data, status=status.HTTP_200_OK)


class WorkspaceMemberWorkloadOutputSerializer(serializers.Serializer):
    workspace_member_id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    available_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
    assigned_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
    remaining_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
    utilization_percentage = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    is_overloaded = serializers.BooleanField()
    active_tasks_count = serializers.IntegerField()


class WorkspaceTeamWorkloadApi(PrivateApi):
    class OutputSerializer(serializers.Serializer):
        workspace_id = serializers.UUIDField()
        start_date = serializers.DateField()
        end_date = serializers.DateField()
        total_members = serializers.IntegerField()
        available_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
        assigned_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
        remaining_hours = serializers.DecimalField(max_digits=12, decimal_places=2)
        utilization_percentage = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
        is_overloaded = serializers.BooleanField()
        overloaded_members_count = serializers.IntegerField()
        active_tasks_count = serializers.IntegerField()
        members = WorkspaceMemberWorkloadOutputSerializer(many=True)

    def get(self, request, workspace_id, *args, **kwargs):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)

        if membership is None:
            raise NotFound("Workspace not found.")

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


class WorkspaceMemberWorkloadApi(PrivateApi):
    OutputSerializer = WorkspaceMemberWorkloadOutputSerializer

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)

        if membership is None:
            raise NotFound("Workspace not found.")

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


class WorkspaceWorkloadFilterSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    member_id = serializers.UUIDField(required=False)
    campaign_id = serializers.UUIDField(required=False)
    skill = serializers.CharField(required=False, max_length=100)
    status = serializers.ChoiceField(choices=WorkloadStatus.choices, required=False)

    def to_internal_value(self, data):
        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({
                field: "Unknown filter." for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)

    def validate(self, attrs):
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")

        if start_date is not None and end_date is not None and start_date > end_date:
            raise serializers.ValidationError({
                "end_date": "End date must not precede start date.",
            })

        return attrs


class IndividualWorkloadFilterSerializer(serializers.Serializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    campaign_id = serializers.UUIDField(required=False)

    def to_internal_value(self, data):
        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({
                field: "Unknown filter." for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)


    def validate(self, attrs):
        start_date, end_date = attrs.get("start_date"), attrs.get("end_date")
        if start_date is not None and end_date is not None and start_date > end_date:
            raise serializers.ValidationError({"end_date": "End date must not precede start date."})
        return attrs


class WorkloadMetricsSerializer(serializers.Serializer):
    capacity_hours = serializers.DecimalField(max_digits=14, decimal_places=2)
    workload_hours = serializers.DecimalField(max_digits=14, decimal_places=2)
    remaining_capacity_hours = serializers.DecimalField(max_digits=14, decimal_places=2)
    overload_hours = serializers.DecimalField(max_digits=14, decimal_places=2)
    utilization_percentage = serializers.DecimalField(
        max_digits=18, decimal_places=2, allow_null=True,
    )


class WorkloadStatusMetricsSerializer(WorkloadMetricsSerializer):
    status = serializers.ChoiceField(choices=WorkloadStatus.choices)


class DailyWorkloadSerializer(WorkloadStatusMetricsSerializer):
    date = serializers.DateField()
    is_working_day = serializers.BooleanField()
    is_absent = serializers.BooleanField()
    task_ids = serializers.ListField(child=serializers.UUIDField())


class WeeklyWorkloadSerializer(WorkloadStatusMetricsSerializer):
    week_start = serializers.DateField()
    week_end = serializers.DateField()


class CampaignWorkloadSerializer(serializers.Serializer):
    campaign_id = serializers.UUIDField()
    workload_hours = serializers.DecimalField(max_digits=14, decimal_places=2)


class WorkloadConflictSerializer(serializers.Serializer):
    task_ids = serializers.ListField(child=serializers.UUIDField())
    campaign_ids = serializers.ListField(child=serializers.UUIDField())
    overlap_start = serializers.DateTimeField()
    overlap_end = serializers.DateTimeField()
    overlap_hours = serializers.DecimalField(max_digits=14, decimal_places=2)


class MemberWorkloadSerializer(WorkloadStatusMetricsSerializer):
    member_id = serializers.UUIDField()
    name = serializers.CharField(allow_blank=True)
    email = serializers.EmailField()
    skills = serializers.ListField(child=serializers.CharField())
    scheduled_tasks_count = serializers.IntegerField()
    unscheduled_tasks_count = serializers.IntegerField()
    unscheduled_task_ids = serializers.ListField(child=serializers.UUIDField())
    overloaded_days_count = serializers.IntegerField()
    conflicts_count = serializers.IntegerField()
    conflicts = WorkloadConflictSerializer(many=True)
    daily_breakdown = DailyWorkloadSerializer(many=True)
    weekly_breakdown = WeeklyWorkloadSerializer(many=True)
    campaign_breakdown = CampaignWorkloadSerializer(many=True)


class WorkspaceWorkloadSummarySerializer(WorkloadMetricsSerializer):
    total_members = serializers.IntegerField()
    available_members = serializers.IntegerField()
    balanced_members = serializers.IntegerField()
    fully_booked_members = serializers.IntegerField()
    overloaded_members = serializers.IntegerField()
    unavailable_members = serializers.IntegerField()
    conflicts_count = serializers.IntegerField()
    overloaded_days_count = serializers.IntegerField()


class WorkspaceWorkloadTaskSummarySerializer(serializers.Serializer):
    unassigned_tasks_count = serializers.IntegerField()
    unscheduled_tasks_count = serializers.IntegerField()
    unassigned_task_ids = serializers.ListField(child=serializers.UUIDField())
    unscheduled_task_ids = serializers.ListField(child=serializers.UUIDField())


class WorkspaceWorkloadOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    timezone = serializers.CharField()
    summary = WorkspaceWorkloadSummarySerializer()
    members = MemberWorkloadSerializer(many=True)
    workspace_task_summary = WorkspaceWorkloadTaskSummarySerializer()


class IndividualWorkloadOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    timezone = serializers.CharField()
    member = MemberWorkloadSerializer()


class WorkspaceWorkloadApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = WorkspaceWorkloadFilterSerializer(data=request.query_params.dict())
        filters.is_valid(raise_exception=True)

        result = WorkspaceWorkloadService.get_workload(
            workspace_id=workspace_id,
            user=request.user,
            filters=filters.validated_data,
        )

        return Response(
            WorkspaceWorkloadOutputSerializer(instance=result).data,
            status=status.HTTP_200_OK,
        )


class IndividualWorkloadApi(PrivateApi):

    def get(self, request, workspace_id, member_id, *args, **kwargs):
        filters = IndividualWorkloadFilterSerializer(data=request.query_params.dict())
        filters.is_valid(raise_exception=True)

        result = WorkspaceWorkloadService.get_individual_workload(
            workspace_id=workspace_id,
            member_id=member_id,
            user=request.user,
            filters=filters.validated_data,
        )

        return Response(
            IndividualWorkloadOutputSerializer(instance=result).data,
            status=status.HTTP_200_OK,
        )