from collections.abc import Mapping

from rest_framework import serializers

from campaignflow.approvals.models import (
    ApprovalStatus, ClientReviewerAccess, ApprovalWorkflow,
    ApprovalWorkflowStage, ApprovalWorkflowStageReviewer, ApprovalRequest,
    ApprovalRequestStage, ApprovalRequestReviewer, ApprovalDecision,
)
from campaignflow.approvals.enums import (
    ApprovalTargetType, ApprovalStageType, ApprovalPolicy,
    ApprovalRequestStatus, ApprovalDecisionType,
)

from .constants import (
    APPROVAL_MESSAGE_MAX_LENGTH, APPROVAL_MAX_PAGE_SIZE,
    APPROVAL_COMMENT_MAX_LENGTH, APPROVAL_CANCELLATION_REASON_MAX_LENGTH,
    APPROVAL_WORKFLOW_NAME_MAX_LENGTH, APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH,
    APPROVAL_STAGE_NAME_MAX_LENGTH, APPROVAL_WORKFLOW_MAX_STAGES,
    APPROVAL_STAGE_MAX_REVIEWERS, APPROVAL_SEARCH_MAX_LENGTH,
    APPROVAL_DEFAULT_STAGE_TYPE, APPROVAL_DEFAULT_POLICY,
)
from .validators import ApprovalRequestValidator, ApprovalDecisionValidator, ApprovalWorkflowStageValidator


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


class ApprovalPaginationQuerySerializer(TaskApprovalPaginationQuerySerializer):
    pass


class ApprovalRequestCreateInputSerializer(StrictSerializer):
    workflow_id = serializers.UUIDField()
    target_type = serializers.ChoiceField(choices=ApprovalTargetType.choices)
    content_item_id = serializers.UUIDField(required=False, allow_null=True)
    document_id = serializers.UUIDField(required=False, allow_null=True)
    document_version_id = serializers.UUIDField(required=False, allow_null=True)
    previous_request_id = serializers.UUIDField(required=False, allow_null=True)
    submission_message = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_MESSAGE_MAX_LENGTH, default="")


    def validate(self, attrs):
        return ApprovalRequestValidator.validate_create_data(attrs)


class ApprovalDecisionInputSerializer(StrictSerializer):
    decision = serializers.ChoiceField(choices=ApprovalDecisionType.choices)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_COMMENT_MAX_LENGTH, default="")

    def validate(self, attrs):
        return ApprovalDecisionValidator.validate_data(attrs)


class ApprovalCancelInputSerializer(TaskApprovalCancelInputSerializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_CANCELLATION_REASON_MAX_LENGTH, default="")


class ApprovalRequestListQuerySerializer(ApprovalPaginationQuerySerializer):
    status = serializers.ChoiceField(choices=ApprovalRequestStatus.choices, required=False)
    target_type = serializers.ChoiceField(choices=ApprovalTargetType.choices, required=False)
    campaign_id = serializers.UUIDField(required=False)
    client_id = serializers.UUIDField(required=False)
    content_item_id = serializers.UUIDField(required=False)
    document_id = serializers.UUIDField(required=False)
    workflow_id = serializers.UUIDField(required=False)
    requested_by_id = serializers.UUIDField(required=False)
    active_only = serializers.BooleanField(required=False, default=False)
    include_archived = serializers.BooleanField(required=False, default=False)


# Explicit read-only allowlists. Authorization and queryset optimization
# belong to the calling API and selector, not to these serializers.


class ClientReviewerAccessOutputSerializer(serializers.ModelSerializer):
    client_id = serializers.ReadOnlyField()
    member_id = serializers.ReadOnlyField()
    granted_by_id = serializers.ReadOnlyField()

    class Meta:
        model = ClientReviewerAccess
        fields = (
            "id",
            "client_id",
            "member_id",
            "granted_by_id",
            "is_active",
            "revoked_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ApprovalWorkflowStageReviewerOutputSerializer(serializers.ModelSerializer):
    stage_id = serializers.ReadOnlyField()
    member_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalWorkflowStageReviewer
        fields = (
            "id",
            "stage_id",
            "member_id",
            "created_at",
        )
        read_only_fields = fields


class ApprovalWorkflowStageOutputSerializer(serializers.ModelSerializer):
    workflow_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalWorkflowStage
        fields = (
            "id",
            "workflow_id",
            "name",
            "position",
            "stage_type",
            "policy",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ApprovalWorkflowOutputSerializer(serializers.ModelSerializer):
    workspace_id = serializers.ReadOnlyField()
    client_id = serializers.ReadOnlyField()
    created_by_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalWorkflow
        fields = (
            "id",
            "workspace_id",
            "client_id",
            "name",
            "description",
            "target_type",
            "revision",
            "is_active",
            "created_by_id",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ApprovalDecisionOutputSerializer(serializers.ModelSerializer):
    reviewer_id = serializers.ReadOnlyField()
    decided_by_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalDecision
        fields = (
            "id",
            "reviewer_id",
            "decided_by_id",
            "decision",
            "comment",
            "created_at",
        )
        read_only_fields = fields


class ApprovalRequestReviewerOutputSerializer(serializers.ModelSerializer):
    stage_id = serializers.ReadOnlyField()
    member_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalRequestReviewer
        fields = (
            "id",
            "stage_id",
            "member_id",
            "status",
            "activated_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ApprovalRequestStageOutputSerializer(serializers.ModelSerializer):
    request_id = serializers.ReadOnlyField()
    source_stage_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalRequestStage
        fields = (
            "id",
            "request_id",
            "source_stage_id",
            "name",
            "position",
            "stage_type",
            "policy",
            "status",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class ApprovalRequestOutputSerializer(serializers.ModelSerializer):
    workspace_id = serializers.ReadOnlyField()
    campaign_id = serializers.ReadOnlyField()
    client_id = serializers.ReadOnlyField()
    workflow_id = serializers.ReadOnlyField()
    content_item_id = serializers.ReadOnlyField()
    document_id = serializers.ReadOnlyField()
    document_version_id = serializers.ReadOnlyField()
    previous_request_id = serializers.ReadOnlyField()
    requested_by_id = serializers.ReadOnlyField()
    cancelled_by_id = serializers.ReadOnlyField()

    class Meta:
        model = ApprovalRequest
        fields = (
            "id",
            "workspace_id",
            "campaign_id",
            "client_id",
            "workflow_id",
            "workflow_name",
            "workflow_revision",
            "target_type",
            "content_item_id",
            "document_id",
            "document_version_id",
            "previous_request_id",
            "status",
            "requested_by_id",
            "submission_message",
            "cancellation_reason",
            "cancelled_by_id",
            "created_at",
            "completed_at",
            "updated_at",
            "is_active",
        )
        read_only_fields = fields


class ClientApprovalRequestOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRequest
        fields = (
            "id",
            "target_type",
            "status",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields


class ClientApprovalRequestStageOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = ApprovalRequestStage
        fields = (
            "id",
            "position",
            "stage_type",
            "status",
            "started_at",
            "completed_at",
        )
        read_only_fields = fields


class ApprovalWorkflowStageDetailOutputSerializer(ApprovalWorkflowStageOutputSerializer):
    reviewers = ApprovalWorkflowStageReviewerOutputSerializer(source="prefetched_reviewers", many=True, read_only=True)

    class Meta(ApprovalWorkflowStageOutputSerializer.Meta):
        fields = ApprovalWorkflowStageOutputSerializer.Meta.fields + ("reviewers",)
        read_only_fields = fields


class ApprovalWorkflowDetailOutputSerializer(ApprovalWorkflowOutputSerializer):
    stages = ApprovalWorkflowStageDetailOutputSerializer(source="prefetched_stages", many=True, read_only=True)

    class Meta(ApprovalWorkflowOutputSerializer.Meta):
        fields = ApprovalWorkflowOutputSerializer.Meta.fields + ("stages",)
        read_only_fields = fields


class ApprovalRequestStageDetailOutputSerializer(ApprovalRequestStageOutputSerializer):
    reviewers = ApprovalRequestReviewerOutputSerializer(many=True, read_only=True)

    class Meta(ApprovalRequestStageOutputSerializer.Meta):
        fields = ApprovalRequestStageOutputSerializer.Meta.fields + ("reviewers",)
        read_only_fields = fields


class ApprovalRequestDetailOutputSerializer(ApprovalRequestOutputSerializer):
    stages = ApprovalRequestStageDetailOutputSerializer(many=True, read_only=True)

    class Meta(ApprovalRequestOutputSerializer.Meta):
        fields = ApprovalRequestOutputSerializer.Meta.fields + ("stages",)
        read_only_fields = fields


class DocumentApprovalSummaryOutputSerializer(serializers.Serializer):
    has_active_approval = serializers.BooleanField(read_only=True)
    latest_approval_id = serializers.UUIDField(read_only=True, allow_null=True)
    latest_approval_status = serializers.CharField(read_only=True, allow_null=True)
    latest_approval_version_id = serializers.UUIDField(read_only=True, allow_null=True)
    is_currently_approved = serializers.BooleanField(read_only=True)


class ApprovalWorkflowStageInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=APPROVAL_STAGE_NAME_MAX_LENGTH)
    position = serializers.IntegerField(min_value=1, max_value=APPROVAL_WORKFLOW_MAX_STAGES)
    stage_type = serializers.ChoiceField(choices=ApprovalStageType.choices, default=APPROVAL_DEFAULT_STAGE_TYPE)
    policy = serializers.ChoiceField(choices=ApprovalPolicy.choices, default=APPROVAL_DEFAULT_POLICY)
    reviewer_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=APPROVAL_STAGE_MAX_REVIEWERS)


class ApprovalWorkflowCreateInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=APPROVAL_WORKFLOW_NAME_MAX_LENGTH)
    description = serializers.CharField(max_length=APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH, required=False, allow_blank=True, default="")
    target_type = serializers.ChoiceField(choices=ApprovalTargetType.choices)
    client_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    stages = ApprovalWorkflowStageInputSerializer(many=True, allow_empty=False, max_length=APPROVAL_WORKFLOW_MAX_STAGES)


class ApprovalWorkflowUpdateInputSerializer(StrictSerializer):
    expected_revision = serializers.IntegerField(min_value=1, max_value=9223372036854775807)
    name = serializers.CharField(max_length=APPROVAL_WORKFLOW_NAME_MAX_LENGTH, required=False)
    description = serializers.CharField(max_length=APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH, required=False, allow_blank=True)
    stages = ApprovalWorkflowStageInputSerializer(many=True, allow_empty=False, max_length=APPROVAL_WORKFLOW_MAX_STAGES, required=False)


class ApprovalWorkflowRevisionInputSerializer(StrictSerializer):
    expected_revision = serializers.IntegerField(min_value=1, max_value=9223372036854775807)


class ApprovalWorkflowSetActiveInputSerializer(ApprovalWorkflowRevisionInputSerializer):
    is_active = serializers.BooleanField()

class ApprovalWorkflowListQuerySerializer(ApprovalPaginationQuerySerializer):
    target_type = serializers.ChoiceField(choices=ApprovalTargetType.choices, required=False)
    client_id = serializers.UUIDField(required=False)
    include_global = serializers.BooleanField(required=False, default=True)
    include_inactive = serializers.BooleanField(required=False, default=False)
    search = serializers.CharField(required=False, max_length=APPROVAL_SEARCH_MAX_LENGTH)


class ClientReviewerAccessListQuerySerializer(ApprovalPaginationQuerySerializer):
    member_id = serializers.UUIDField(required=False)
    is_active = serializers.BooleanField(required=False)


class ClientReviewerAccessGrantInputSerializer(StrictSerializer):
    member_id = serializers.UUIDField()


class ClientReviewerAccessRevokeInputSerializer(StrictSerializer):
    confirm_affected_requests = serializers.BooleanField(required=False, default=False)


class ApprovalRequestResubmitInputSerializer(StrictSerializer):
    workflow_id = serializers.UUIDField(required=False)
    document_version_id = serializers.UUIDField(required=False, allow_null=True)
    submission_message = serializers.CharField(required=False, allow_blank=True, max_length=APPROVAL_MESSAGE_MAX_LENGTH, default="")


class ApprovalHistoryQuerySerializer(ApprovalPaginationQuerySerializer):
    status = serializers.ChoiceField(choices=ApprovalRequestStatus.choices, required=False)


class ApprovalDecisionHistoryQuerySerializer(ApprovalPaginationQuerySerializer):
    decision = serializers.ChoiceField(choices=ApprovalDecisionType.choices, required=False)
    member_id = serializers.UUIDField(required=False)


class ApprovalPersonalQueueQuerySerializer(ApprovalPaginationQuerySerializer):
    campaign_id = serializers.UUIDField(required=False)
    client_id = serializers.UUIDField(required=False)
    target_type = serializers.ChoiceField(choices=ApprovalTargetType.choices, required=False)


class ApprovalManagementQueueQuerySerializer(ApprovalPersonalQueueQuerySerializer):
    member_id = serializers.UUIDField(required=False)
    stage_type = serializers.ChoiceField(choices=ApprovalStageType.choices, required=False)


class ApprovalQueueOutputSerializer(ApprovalRequestReviewerOutputSerializer):
    stage = ApprovalRequestStageOutputSerializer(read_only=True)
    approval_request = ApprovalRequestOutputSerializer(source="stage.request", read_only=True)

    class Meta(ApprovalRequestReviewerOutputSerializer.Meta):
        fields = ApprovalRequestReviewerOutputSerializer.Meta.fields + ("stage", "approval_request")
        read_only_fields = fields


class ClientApprovalQueueOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    status = serializers.CharField(read_only=True)
    activated_at = serializers.DateTimeField(read_only=True)
    stage = ClientApprovalRequestStageOutputSerializer(read_only=True)
    approval_request = ClientApprovalRequestOutputSerializer(source="stage.request", read_only=True)


class ClientApprovalDecisionOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    decision = serializers.CharField(read_only=True)
    comment = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)


class ApprovalQueueSummaryOutputSerializer(serializers.Serializer):
    total = serializers.IntegerField(read_only=True)
    internal = serializers.IntegerField(read_only=True)
    client = serializers.IntegerField(read_only=True)
    content = serializers.IntegerField(read_only=True)
    document = serializers.IntegerField(read_only=True)