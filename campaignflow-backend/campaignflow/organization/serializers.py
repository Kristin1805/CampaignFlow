from collections.abc import Mapping

from rest_framework import serializers

from campaignflow.organization.enums import WorkloadStatus
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.validators import validate_timezone, validate_working_days


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown = set(data) - set(self.fields)
            if unknown:
                raise serializers.ValidationError({str(field): "Unknown field." for field in sorted(unknown, key=str)})
            if hasattr(data, "getlist"):
                duplicates = [field for field in data if len(data.getlist(field)) > 1]
                if duplicates:
                    raise serializers.ValidationError({field: "Duplicate parameter." for field in duplicates})
        return super().to_internal_value(data)


class StrictIntegerField(serializers.IntegerField):
    def to_internal_value(self, data):
        if type(data) is not int:
            self.fail("invalid")
        return super().to_internal_value(data)


class WorkspaceOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    timezone = serializers.CharField()
    working_days = serializers.ListField(child=serializers.IntegerField(),)
    working_hours_per_day = serializers.IntegerField()
    role = serializers.CharField()


class WorkspaceListCreateInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=150, allow_blank=False,)
    timezone = serializers.CharField(max_length=64, required=False, default="Europe/Sofia", validators=[validate_timezone],)
    working_days = serializers.ListField(child=StrictIntegerField(min_value=0, max_value=6,), required=False, validators=[validate_working_days],)
    working_hours_per_day = StrictIntegerField(min_value=1, max_value=24, required=False, default=8,)


class WorkspaceDetailInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=150, allow_blank=False, required=False,)
    timezone = serializers.CharField(max_length=64, required=False, validators=[validate_timezone],)
    working_days = serializers.ListField(child=StrictIntegerField(min_value=0, max_value=6,), required=False, validators=[validate_working_days],)
    working_hours_per_day = StrictIntegerField(min_value=1, max_value=24, required=False,)


class WorkspaceInvitationListCreateInputSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=WorkspaceMember.Role.choices, default=WorkspaceMember.Role.MEMBER)


class WorkspaceInvitationListCreateOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_id = serializers.UUIDField()
    email = serializers.EmailField()
    role = serializers.CharField()
    status = serializers.CharField()
    expires_at = serializers.DateTimeField()
    created_at = serializers.DateTimeField()


class WorkspaceInvitationAcceptOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    role = serializers.CharField()


class WorkspaceMemberOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_id = serializers.UUIDField()
    user_id = serializers.UUIDField()
    role = serializers.CharField()
    created_at = serializers.DateTimeField()


class WorkspaceMemberDetailInputSerializer(StrictSerializer):
    role = serializers.ChoiceField(choices=WorkspaceMember.Role.choices, required=True)


class SkillListOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()


class WorkspaceMemberSkillListCreateInputSerializer(StrictSerializer):
    skill_id = serializers.UUIDField(required=True)


class WorkspaceMemberSkillListCreateOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_member_id = serializers.UUIDField()
    skill_id = serializers.UUIDField()
    skill_code = serializers.CharField()
    skill_name = serializers.CharField()
    created_at = serializers.DateTimeField()


class WorkspaceMemberAvailabilityInputSerializer(StrictSerializer):
    working_days = serializers.ListField(child=StrictIntegerField(min_value=0, max_value=6), required=False, allow_null=True)
    working_hours_per_day = StrictIntegerField(min_value=1, max_value=24, required=False, allow_null=True)

    def validate_working_days(self, value):
        if value is not None:
            validate_working_days(value)
        return value


class WorkspaceMemberAvailabilityOutputSerializer(serializers.Serializer):
    workspace_member_id = serializers.UUIDField()
    working_days = serializers.ListField(child=serializers.IntegerField())
    working_hours_per_day = serializers.IntegerField()
    custom_working_days = serializers.ListField(child=serializers.IntegerField(), allow_null=True)
    custom_working_hours_per_day = serializers.IntegerField(allow_null=True)


class WorkspaceMemberTimeOffListCreateInputSerializer(StrictSerializer):
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["start_date"] > attrs["end_date"]:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})
        return attrs


class WorkspaceMemberTimeOffListCreateOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_member_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField(allow_blank=True)
    created_at = serializers.DateTimeField()


class WorkspaceCapacityQuerySerializer(StrictSerializer):
    start_date = serializers.DateField(required=True)
    end_date = serializers.DateField(required=True)

    def validate(self, attrs):
        start_date = attrs["start_date"]
        end_date = attrs["end_date"]

        if start_date > end_date:
            raise serializers.ValidationError({"end_date": "End date must be on or after start date."})

        if (end_date - start_date).days + 1 > 90:
            raise serializers.ValidationError({"end_date": "Date range cannot exceed 90 calendar days."})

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


class WorkspaceTeamCapacityOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    total_members = serializers.IntegerField()
    total_working_days = serializers.IntegerField()
    total_unavailable_days = serializers.IntegerField()
    total_available_hours = serializers.IntegerField()
    members = WorkspaceMemberCapacityOutputSerializer(many=True)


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


class WorkspaceTeamWorkloadOutputSerializer(serializers.Serializer):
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


class WorkspaceWorkloadFilterSerializer(StrictSerializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    member_id = serializers.UUIDField(required=False)
    campaign_id = serializers.UUIDField(required=False)
    skill = serializers.CharField(required=False, max_length=100)
    status = serializers.ChoiceField(choices=WorkloadStatus.choices, required=False)

    def validate(self, attrs):
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")

        if start_date is not None and end_date is not None and start_date > end_date:
            raise serializers.ValidationError({
                "end_date": "End date must not precede start date.",
            })

        if start_date is not None and end_date is not None and (end_date - start_date).days + 1 > 90:
            raise serializers.ValidationError({"end_date": "Date range cannot exceed 90 calendar days."})
        return attrs


class IndividualWorkloadFilterSerializer(StrictSerializer):
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)
    campaign_id = serializers.UUIDField(required=False)

    def validate(self, attrs):
        start_date, end_date = attrs.get("start_date"), attrs.get("end_date")
        if start_date is not None and end_date is not None and start_date > end_date:
            raise serializers.ValidationError({"end_date": "End date must not precede start date."})
        if start_date is not None and end_date is not None and (end_date - start_date).days + 1 > 90:
            raise serializers.ValidationError({"end_date": "Date range cannot exceed 90 calendar days."})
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