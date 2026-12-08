from collections.abc import Mapping

from rest_framework import serializers

from campaignflow.approvals.models import ApprovalStatus


APPROVAL_MESSAGE_MAX_LENGTH = 5000
APPROVAL_MAX_PAGE_SIZE = 100


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise serializers.ValidationError("Expected an object.")

        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({
                field: "Unknown field." for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)


class TaskApprovalCreateInputSerializer(StrictSerializer):
    reviewer_id = serializers.UUIDField()
    submission_message = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_MESSAGE_MAX_LENGTH, default="")


class TaskApprovalApproveInputSerializer(StrictSerializer):
    decision_comment = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_MESSAGE_MAX_LENGTH, default="")


class TaskApprovalRequestChangesInputSerializer(StrictSerializer):
    decision_comment = serializers.CharField(allow_blank=False, max_length=APPROVAL_MESSAGE_MAX_LENGTH, trim_whitespace=True)


class TaskApprovalCancelInputSerializer(StrictSerializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_MESSAGE_MAX_LENGTH, default="")


class TaskApprovalPaginationQuerySerializer(StrictSerializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=APPROVAL_MAX_PAGE_SIZE)


class TaskApprovalListQuerySerializer(TaskApprovalPaginationQuerySerializer):
    status = serializers.ChoiceField(choices=ApprovalStatus.choices, required=False)
    reviewer_id = serializers.UUIDField(required=False)


class TaskApprovalPendingQuerySerializer(TaskApprovalPaginationQuerySerializer):
    all_reviews = serializers.BooleanField(required=False, default=False)
    campaign_id = serializers.UUIDField(required=False)
    reviewer_id = serializers.UUIDField(required=False)


class TaskApprovalOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    task_id = serializers.UUIDField()
    requested_by_id = serializers.ReadOnlyField()
    reviewer_id = serializers.UUIDField()
    status = serializers.CharField()
    submission_message = serializers.CharField()
    decision_comment = serializers.CharField()
    decided_by_id = serializers.ReadOnlyField()
    created_at = serializers.DateTimeField()
    decided_at = serializers.DateTimeField(allow_null=True)
    cancelled_at = serializers.DateTimeField(allow_null=True)