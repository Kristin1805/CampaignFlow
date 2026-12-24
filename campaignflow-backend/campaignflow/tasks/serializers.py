from rest_framework import serializers

from campaignflow.tasks.enums import TaskPriority, TaskStatus
from campaignflow.tasks.models import TaskActivityType


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict):
            unknown = set(data) - set(self.fields)
            if unknown:
                raise serializers.ValidationError({field: "Unknown field." for field in sorted(unknown)})
        return super().to_internal_value(data)


class TaskOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    campaign_id = serializers.UUIDField()
    assignee_id = serializers.UUIDField(allow_null=True)
    required_skill_id = serializers.UUIDField(allow_null=True)
    required_skill_code = serializers.CharField(source="required_skill.code", read_only=True, allow_null=True)
    title = serializers.CharField()
    description = serializers.CharField()
    status = serializers.CharField()
    priority = serializers.CharField()
    estimated_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    actual_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    planned_start = serializers.DateTimeField(allow_null=True)
    planned_end = serializers.DateTimeField(allow_null=True)
    latest_start_at = serializers.DateTimeField(allow_null=True)
    is_critical = serializers.BooleanField()
    slack_hours = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    due_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class TaskInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    assignee_id = serializers.UUIDField(required=False, allow_null=True)
    required_skill_id = serializers.UUIDField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=TaskPriority.choices, required=False)
    estimated_hours = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, required=False)
    actual_hours = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, required=False)
    due_at = serializers.DateTimeField(required=False, allow_null=True)

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")

        unknown = set(data) - set(self.fields)
        if unknown:
            raise serializers.ValidationError({
                field: "This field cannot be updated here." for field in sorted(unknown)
            })
        return super().to_internal_value(data)


class TaskListQuerySerializer(StrictSerializer):
    from campaignflow.tasks.constants import TASK_MAX_PAGE_SIZE
    page = serializers.IntegerField(min_value=1, required=False)
    page_size = serializers.IntegerField(min_value=1, max_value=TASK_MAX_PAGE_SIZE, required=False)
    skill = serializers.CharField(required=False, allow_blank=False, max_length=100)


class TaskDependencyOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    task_id = serializers.UUIDField()
    depends_on_task_id = serializers.UUIDField()
    lag_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    created_at = serializers.DateTimeField()


class TaskStatusHistoryOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    task_id = serializers.UUIDField()
    previous_status = serializers.CharField()
    new_status = serializers.CharField()
    changed_by_id = serializers.UUIDField()
    created_at = serializers.DateTimeField()


class TaskCommentOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    task_id = serializers.UUIDField()
    author_id = serializers.UUIDField()
    content = serializers.CharField()
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class TaskActivityOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    task_id = serializers.UUIDField()
    actor_id = serializers.UUIDField()
    action = serializers.CharField()
    metadata = serializers.JSONField()
    created_at = serializers.DateTimeField()


class TaskCreateInputSerializer(TaskInputSerializer):
    title = serializers.CharField(max_length=255)


class TaskUpdateInputSerializer(TaskInputSerializer):
    pass


class TaskDependencyCreateInputSerializer(StrictSerializer):
    depends_on_task_id = serializers.UUIDField()
    lag_hours = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=0, default=0)


class TaskStatusInputSerializer(StrictSerializer):
    status = serializers.ChoiceField(choices=TaskStatus.choices)


class TaskCommentInputSerializer(StrictSerializer):
    content = serializers.CharField(max_length=5000, allow_blank=False, trim_whitespace=True)


class TaskActivityQuerySerializer(StrictSerializer):
    action = serializers.ChoiceField(choices=TaskActivityType.choices, required=False)
    actor_id = serializers.UUIDField(required=False)
    created_from = serializers.DateTimeField(required=False)
    created_to = serializers.DateTimeField(required=False)
    page = serializers.IntegerField(min_value=1, required=False)
    page_size = serializers.IntegerField(min_value=1, max_value=100, required=False)

    def validate(self, attrs):
        if attrs.get("created_from") and attrs.get("created_to") and attrs["created_from"] > attrs["created_to"]:
            raise serializers.ValidationError({"created_to": "End datetime must be on or after start datetime."})
        return attrs