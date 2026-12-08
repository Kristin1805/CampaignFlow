from datetime import datetime
from decimal import Decimal

from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_naive
from rest_framework import serializers as s
from campaignflow.optimizer.models import OptimizationRun, Risk
from campaignflow.optimizer.constants import MAX_APPLY_EDITS, HISTORY_MAX_PAGE_SIZE
from campaignflow.tasks.enums import TaskStatus
from campaignflow.optimizer.services import OptimizationHistoryService, CampaignScheduleService


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict) and (unknown := set(data) - set(self.fields)):
            raise s.ValidationError({key: 'Unknown field.' for key in sorted(unknown)})
        return super().to_internal_value(data)


class AwareDateTimeField(s.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else value
            if not isinstance(parsed, datetime) or is_naive(parsed):
                raise ValueError
        except (ValueError, TypeError, AttributeError, OverflowError):
            raise s.ValidationError('Expected a timezone-aware ISO 8601 datetime.')
        return super().to_internal_value(parsed)


class OptimizationTaskEditSerializer(StrictSerializer):
    task_id = s.UUIDField()
    assignee_id = s.UUIDField(required=False, allow_null=True)
    planned_start = AwareDateTimeField(required=False, allow_null=True)
    planned_end = AwareDateTimeField(required=False, allow_null=True)
    latest_start_at = AwareDateTimeField(required=False, allow_null=True)
    due_at = AwareDateTimeField(required=False, allow_null=True)
    must_finish_by = AwareDateTimeField(required=False, allow_null=True)
    is_critical = s.BooleanField(required=False)
    slack_hours = s.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), required=False, allow_null=True)
    def validate(self, attrs):
        if 'due_at' in attrs and 'must_finish_by' in attrs:
            raise s.ValidationError({'due_at': 'Provide either due_at or must_finish_by, not both.'})
        if attrs.get('planned_start') is not None and attrs.get('planned_end') is not None and attrs['planned_start'] > attrs['planned_end']:
            raise s.ValidationError({'planned_end': 'Planned end must be on or after planned start.'})
        return attrs


class OptimizationApplyInputSerializer(StrictSerializer):
    edits = OptimizationTaskEditSerializer(many=True, required=False, max_length=MAX_APPLY_EDITS)
    def validate_edits(self, edits):
        if len({edit['task_id'] for edit in edits}) != len(edits):
            raise s.ValidationError('Duplicate task ID.')
        return edits


class OptimizationAppliedMixin:
    def get_applied(self, obj):
        return obj.applied_at is not None



class OptimizationApplyOutputSerializer(OptimizationAppliedMixin, s.ModelSerializer):
    run_id = s.UUIDField(source='id', read_only=True)
    campaign_id = s.UUIDField(read_only=True)
    applied = s.SerializerMethodField()
    current_campaign_revision = s.IntegerField(source='campaign.revision', read_only=True)
    class Meta:
        model = OptimizationRun
        fields = ('run_id','campaign_id','feasible','campaign_revision','current_campaign_revision','applied','applied_at')
        read_only_fields = fields


class OptimizationPreviewOutputSerializer(s.Serializer):
    run_id = s.UUIDField()
    campaign_id = s.UUIDField()
    campaign_revision = s.IntegerField()
    feasible = s.BooleanField()
    makespan_hours = s.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    risk = s.ChoiceField(choices=Risk.choices)
    duration_ms = s.IntegerField(allow_null=True)
    engine_version = s.CharField()
    output = s.JSONField()
    diff = s.ListField(child=s.DictField())

class OptimizationHistoryFilterSerializer(StrictSerializer):
    risk = s.ChoiceField(choices=Risk.choices, required=False)
    feasible = s.BooleanField(required=False)
    applied = s.BooleanField(required=False)
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=HISTORY_MAX_PAGE_SIZE, required=False)

class OptimizationRequestedBySerializer(s.Serializer):
    id = s.ReadOnlyField()
    email = s.EmailField(read_only=True)


class OptimizationHistoryOutputSerializer(OptimizationAppliedMixin, s.ModelSerializer):
    run_id = s.UUIDField(source='id', read_only=True)
    campaign_id = s.UUIDField(read_only=True)
    requested_by = OptimizationRequestedBySerializer(read_only=True)
    applied = s.SerializerMethodField()
    class Meta:
        model = OptimizationRun
        fields = ('run_id','campaign_id','requested_by','feasible','risk','makespan_hours','engine_version','duration_ms','campaign_revision','applied','applied_at','created_at')
        read_only_fields = fields


class OptimizationDetailsOutputSerializer(OptimizationHistoryOutputSerializer):
    current_campaign_revision = s.IntegerField(source='campaign.revision', read_only=True)
    stale = s.SerializerMethodField()
    schedule = s.SerializerMethodField()
    critical_path = s.SerializerMethodField()
    changes = s.SerializerMethodField()
    must_finish_by = s.SerializerMethodField()
    class Meta(OptimizationHistoryOutputSerializer.Meta):
        fields = OptimizationHistoryOutputSerializer.Meta.fields + ('current_campaign_revision','stale','input_json','output_json','schedule','critical_path','changes','must_finish_by')
        read_only_fields = fields
    def get_stale(self, obj):
        return OptimizationHistoryService.is_stale(optimization_run=obj)
    def get_schedule(self, obj):
        return obj.output_json.get('schedule', [])
    def get_critical_path(self, obj):
        return obj.output_json.get('critical_path', [])
    def get_changes(self, obj):
        return obj.output_json.get('changes', [])
    def get_must_finish_by(self, obj):
        return obj.output_json.get('must_finish_by', [])


class CampaignScheduleFilterSerializer(StrictSerializer):
    assignee_id = s.UUIDField(required=False)
    status = s.ChoiceField(choices=TaskStatus.choices, required=False)
    is_critical = s.BooleanField(required=False)

class ScheduleAssigneeSerializer(s.Serializer):
    id = s.UUIDField()
    user_id = s.ReadOnlyField()
    email = s.EmailField(source='user.email', read_only=True)

class CampaignScheduleTaskSerializer(s.Serializer):
    id = s.UUIDField()
    campaign_id = s.UUIDField()
    title = s.CharField()
    status = s.CharField()
    priority = s.CharField()
    assignee_id = s.UUIDField(allow_null=True)
    assignee = ScheduleAssigneeSerializer(allow_null=True, read_only=True)
    required_skill_id = s.UUIDField(allow_null=True)
    required_skill_code = s.CharField(source='required_skill.code', allow_null=True, read_only=True)
    estimated_hours = s.DecimalField(max_digits=10, decimal_places=2)
    actual_hours = s.DecimalField(max_digits=10, decimal_places=2)
    planned_start = s.DateTimeField(allow_null=True)
    planned_end = s.DateTimeField(allow_null=True)
    latest_start_at = s.DateTimeField(allow_null=True)
    due_at = s.DateTimeField(allow_null=True)
    slack_hours = s.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    is_critical = s.BooleanField()
    is_scheduled = s.SerializerMethodField()
    def get_is_scheduled(self, obj):
        return CampaignScheduleService.is_task_scheduled(task=obj)

class CampaignScheduleDependencySerializer(s.Serializer):
    id = s.UUIDField()
    task_id = s.UUIDField()
    depends_on_task_id = s.UUIDField()
    lag_hours = s.DecimalField(max_digits=10, decimal_places=2)

class CampaignScheduleSummarySerializer(s.Serializer):
    total_tasks = s.IntegerField()
    scheduled_tasks = s.IntegerField()
    unscheduled_tasks = s.IntegerField()
    critical_tasks = s.IntegerField()
    total_dependencies = s.IntegerField()

class CampaignScheduleOutputSerializer(s.Serializer):
    campaign_id = s.UUIDField()
    campaign_revision = s.IntegerField()
    launch_at = s.DateTimeField(allow_null=True)
    optimization_run_id = s.UUIDField(allow_null=True)
    optimization_stale = s.BooleanField()
    schedule_start = s.DateTimeField(allow_null=True)
    schedule_end = s.DateTimeField(allow_null=True)
    summary = CampaignScheduleSummarySerializer()
    tasks = CampaignScheduleTaskSerializer(many=True)
    dependencies = CampaignScheduleDependencySerializer(many=True)
    unscheduled_task_ids = s.ListField(child=s.UUIDField())

class CampaignCriticalPathOutputSerializer(s.Serializer):
    campaign_id = s.UUIDField()
    campaign_revision = s.IntegerField()
    optimization_run_id = s.UUIDField(allow_null=True)
    optimization_revision = s.IntegerField(allow_null=True)
    applied_at = s.DateTimeField(allow_null=True)
    available = s.BooleanField()
    stale = s.BooleanField()
    risk = s.ChoiceField(choices=Risk.choices, allow_null=True, allow_blank=True)
    makespan_hours = s.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    critical_path = s.ListField(child=s.UUIDField())
    tasks = CampaignScheduleTaskSerializer(many=True)
    missing_task_ids = s.ListField(child=s.UUIDField())

class CampaignRiskFactorSerializer(s.Serializer):
    code = s.CharField()
    risk = s.ChoiceField(choices=Risk.choices)
    message = s.CharField()
    recommendation = s.CharField()
    task_ids = s.ListField(child=s.UUIDField())
    affected_tasks_count = s.IntegerField()

class CampaignRiskOptimizationSerializer(s.Serializer):
    run_id = s.UUIDField(allow_null=True)
    risk = s.ChoiceField(choices=Risk.choices, allow_null=True, allow_blank=True)
    applied_at = s.DateTimeField(allow_null=True)
    available = s.BooleanField()
    stale = s.BooleanField()

class CampaignRiskSummarySerializer(s.Serializer):
    total_tasks = s.IntegerField()
    active_tasks = s.IntegerField()
    completed_tasks = s.IntegerField()
    cancelled_tasks = s.IntegerField()
    scheduled_tasks = s.IntegerField()
    unscheduled_tasks = s.IntegerField()
    unassigned_tasks = s.IntegerField()
    overdue_tasks = s.IntegerField()
    approaching_deadline_tasks = s.IntegerField()
    blocked_tasks = s.IntegerField()
    critical_tasks = s.IntegerField()
    critical_overdue_tasks = s.IntegerField()
    critical_blocked_tasks = s.IntegerField()
    critical_low_slack_tasks = s.IntegerField()
    affected_tasks = s.IntegerField()
    risk_factors = s.IntegerField()

class CampaignRiskBlockedTaskSerializer(s.Serializer):
    task_id = s.UUIDField()
    blocked_by = s.ListField(child=s.UUIDField())
    is_critical = s.BooleanField()

class CampaignRiskAnalysisOutputSerializer(s.Serializer):
    campaign_id = s.UUIDField()
    campaign_revision = s.IntegerField()
    analyzed_at = s.DateTimeField()
    risk = s.ChoiceField(choices=Risk.choices)
    data_complete = s.BooleanField()
    launch_at = s.DateTimeField(allow_null=True)
    remaining_hours = s.FloatField(allow_null=True)
    planned_completion_at = s.DateTimeField(allow_null=True)
    progress_percentage = s.FloatField(allow_null=True)
    optimization = CampaignRiskOptimizationSerializer()
    summary = CampaignRiskSummarySerializer()
    factors = CampaignRiskFactorSerializer(many=True)
    blocked_tasks = CampaignRiskBlockedTaskSerializer(many=True)
    recommendations = s.ListField(child=s.CharField())
