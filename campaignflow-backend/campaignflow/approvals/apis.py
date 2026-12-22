from django.db.models import F, Q
from rest_framework import status, serializers
from campaignflow.approvals.enums import ApprovalTargetType
from campaignflow.approvals import pagination as approval_pagination
from campaignflow.approvals.permissions import ClientReviewerAccessPermission, ApprovalHistoryPermission, ApprovalQueuePermission
from campaignflow.approvals.selectors import ClientReviewerAccessSelector, ApprovalWorkflowSelector, ApprovalRequestReviewerSelector, ApprovalDecisionSelector
from campaignflow.approvals.client_access_services import ClientReviewerAccessService
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.approvals.pagination import TaskApprovalPagination, TaskApprovalPendingPagination
from campaignflow.approvals.permissions import TaskApprovalPermission
from campaignflow.approvals.selectors import TaskApprovalSelector
from campaignflow.approvals.services import TaskApprovalService
from campaignflow.approvals.serializers import TaskApprovalCreateInputSerializer, TaskApprovalApproveInputSerializer, TaskApprovalRequestChangesInputSerializer, TaskApprovalCancelInputSerializer, TaskApprovalListQuerySerializer, TaskApprovalPendingQuerySerializer, TaskApprovalOutputSerializer
from campaignflow.core.apis import PrivateApi

from campaignflow.approvals import serializers as approval_serializers
from campaignflow.approvals.permissions import (
    ApprovalBasePermission, ApprovalWorkflowPermission, ApprovalRequestPermission,
    ApprovalDecisionPermission,
)
from campaignflow.approvals.selectors import ApprovalRequestSelector
from campaignflow.approvals.workflow_services import ApprovalWorkflowService
from campaignflow.approvals.request_services import ApprovalRequestService
from campaignflow.approvals.decision_services import ApprovalDecisionService
from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService
from campaignflow.approvals.snapshots import ApprovalSnapshotService


class TaskApprovalBaseApi(PrivateApi):
    permission_service = TaskApprovalPermission
    pagination_class = TaskApprovalPagination
    output_serializer_class = TaskApprovalOutputSerializer

    def get_membership(self, request, workspace_id):
        return self.permission_service.get_membership(workspace_id=workspace_id, user=request.user)

    def get_task(self, *, workspace, task_id, include_archived=False):
        task = TaskApprovalSelector.get_task(workspace=workspace, task_id=task_id, include_archived=include_archived)
        if task is None:
            raise NotFound("Task not found.")
        return task

    def get_approval(self, *, workspace, task_id, approval_id, include_archived=True):
        approval = TaskApprovalSelector.get_approval(workspace=workspace, task_id=task_id, approval_id=approval_id, include_archived=include_archived)
        if approval is None:
            raise NotFound("Approval not found.")
        return approval

    @staticmethod
    def validate_input(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_query(request, serializer_class):
        duplicate_fields = [field for field, values in request.query_params.lists() if len(values) > 1]
        if duplicate_fields:
            raise ValidationError({field: "Multiple values are not allowed." for field in sorted(duplicate_fields)})
        serializer = serializer_class(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def serialize(self, instance, *, many=False):
        return self.output_serializer_class(instance=instance, many=many).data

    def paginate_queryset(self, request, queryset):
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(self.serialize(page, many=True))


class TaskApprovalListCreateApi(TaskApprovalBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        workspace = membership.workspace
        self.get_task(workspace=workspace, task_id=task_id, include_archived=True)
        filters = self.validate_query(request, TaskApprovalListQuerySerializer)
        approvals = TaskApprovalSelector.get_approvals(workspace=workspace, task_id=task_id, status=filters.get("status"), reviewer_id=filters.get("reviewer_id"), include_archived=True)
        return self.paginate_queryset(request, approvals)

    def post(self, request, workspace_id, task_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, TaskApprovalCreateInputSerializer)
        approval = TaskApprovalService.submit_for_review(workspace=membership.workspace, task_id=task_id, requested_by=request.user, membership=membership, **data)
        return Response(self.serialize(approval), status=status.HTTP_201_CREATED)


class TaskApprovalDetailApi(TaskApprovalBaseApi):
    def get(self, request, workspace_id, task_id, approval_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        approval = self.get_approval(workspace=membership.workspace, task_id=task_id, approval_id=approval_id, include_archived=True)
        return Response(self.serialize(approval))


class TaskApprovalApproveApi(TaskApprovalBaseApi):
    def post(self, request, workspace_id, task_id, approval_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, TaskApprovalApproveInputSerializer)
        approval = TaskApprovalService.approve(workspace=membership.workspace, task_id=task_id, approval_id=approval_id, user=request.user, membership=membership, **data)
        return Response(self.serialize(approval))


class TaskApprovalRequestChangesApi(TaskApprovalBaseApi):
    def post(self, request, workspace_id, task_id, approval_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, TaskApprovalRequestChangesInputSerializer)
        approval = TaskApprovalService.request_changes(workspace=membership.workspace, task_id=task_id, approval_id=approval_id, user=request.user, membership=membership, **data)
        return Response(self.serialize(approval))


class TaskApprovalCancelApi(TaskApprovalBaseApi):
    def post(self, request, workspace_id, task_id, approval_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, TaskApprovalCancelInputSerializer)
        approval = TaskApprovalService.cancel(workspace=membership.workspace, task_id=task_id, approval_id=approval_id, user=request.user, membership=membership, **data)
        return Response(self.serialize(approval))


class TaskApprovalPendingApi(TaskApprovalBaseApi):
    pagination_class = TaskApprovalPendingPagination

    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(request, workspace_id)
        filters = self.validate_query(request, TaskApprovalPendingQuerySerializer)
        all_reviews = filters.get("all_reviews", False)
        if all_reviews:
            self.permission_service.require_all_reviews_access(membership=membership)
        approvals = TaskApprovalSelector.get_pending_for_user(workspace=membership.workspace, user=request.user, all_reviews=all_reviews, campaign_id=filters.get("campaign_id"), reviewer_id=filters.get("reviewer_id"))
        return self.paginate_queryset(request, approvals)


class ApprovalBaseApi(PrivateApi):
    validate_query = staticmethod(TaskApprovalBaseApi.validate_query)

    def list_response(self, request, queryset, serializer_class, pagination_class):
        paginator = pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(serializer_class(page, many=True).data)

    def filters(self, request, serializer_class):
        data = dict(self.validate_query(request, serializer_class))
        data.pop("page", None)
        data.pop("page_size", None)
        return data

    def visible_requests(self, membership, queryset, include_archived=False):
        if ApprovalBasePermission.can_manage(membership):
            return queryset
        client_only = ApprovalBasePermission.is_client_member(membership)
        assigned = ApprovalRequestSelector.get_requests_for_reviewer(
            workspace_id=membership.workspace_id, member_id=membership.id,
            client_only=client_only, include_archived=include_archived and not client_only,
        ).order_by().values("pk")
        if client_only:
            return queryset.filter(pk__in=assigned, target_type=ApprovalTargetType.CONTENT,
                                   client_id=F('campaign__client_id'))
        return queryset.filter(Q(requested_by_id=membership.user_id) | Q(pk__in=assigned))

    @staticmethod
    def get_membership(request, workspace_id):
        return ApprovalBasePermission.get_membership(workspace_id=workspace_id, user=request.user)

    @staticmethod
    def validate_input(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return dict(serializer.validated_data)

    @staticmethod
    def get_request(*, membership, request_id, user, include_snapshot=False):
        approval_request = ApprovalRequestSelector.get_by_id(
            workspace_id=membership.workspace_id, request_id=request_id,
            include_archived=True, include_snapshot=include_snapshot,
        )
        if approval_request is None:
            raise NotFound('Approval request not found.')
        ApprovalRequestPermission.require_view(membership=membership, approval_request=approval_request, user=user)
        return approval_request

    @staticmethod
    def serialize_request(*, membership, approval_request):
        if ApprovalBasePermission.is_client_member(membership):
            serializer = approval_serializers.ClientApprovalRequestOutputSerializer
        else:
            ApprovalRequestPermission.require_view_internal_metadata(membership=membership, approval_request=approval_request)
            serializer = approval_serializers.ApprovalRequestOutputSerializer
        return serializer(approval_request).data


class ApprovalWorkflowListCreateApi(ApprovalBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        ApprovalWorkflowPermission.require_list(membership=membership, workspace_id=workspace_id)
        filters = self.filters(request, approval_serializers.ApprovalWorkflowListQuerySerializer)
        if not ApprovalBasePermission.can_manage(membership):
            filters['include_inactive'] = False
        queryset = ApprovalWorkflowSelector.get_workflows(workspace_id=workspace_id, **filters)
        return self.list_response(request, queryset, approval_serializers.ApprovalWorkflowOutputSerializer, approval_pagination.ApprovalWorkflowPagination)

    class InputSerializer(approval_serializers.ApprovalWorkflowCreateInputSerializer):
        pass

    def post(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        workflow = ApprovalWorkflowService.create(workspace=membership.workspace, membership=membership, user=request.user, data=data)
        return Response(approval_serializers.ApprovalWorkflowDetailOutputSerializer(workflow).data, status=status.HTTP_201_CREATED)


class ApprovalWorkflowDetailApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ApprovalWorkflowUpdateInputSerializer):
        pass

    def get(self, request, workspace_id, workflow_id):
        membership = self.get_membership(request, workspace_id)
        ApprovalWorkflowPermission.require_internal_member(membership=membership, workspace_id=workspace_id, user=request.user)
        workflow = ApprovalWorkflowService.get_workflow_details(workspace=membership.workspace, workflow_id=workflow_id)
        ApprovalWorkflowPermission.require_view(membership=membership, workflow=workflow)
        if ApprovalWorkflowPermission.can_manage(membership):
            ApprovalWorkflowPermission.require_view_configuration(membership=membership, workflow=workflow)
            serializer = approval_serializers.ApprovalWorkflowDetailOutputSerializer
        else:
            serializer = approval_serializers.ApprovalWorkflowOutputSerializer
        return Response(serializer(workflow).data)

    def patch(self, request, workspace_id, workflow_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        revision = data.pop('expected_revision')
        workflow = ApprovalWorkflowService.update(workspace=membership.workspace, workflow_id=workflow_id, membership=membership, user=request.user, data=data, expected_revision=revision)
        return Response(approval_serializers.ApprovalWorkflowDetailOutputSerializer(workflow).data)


class ApprovalWorkflowSetActiveApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ApprovalWorkflowSetActiveInputSerializer):
        pass

    def post(self, request, workspace_id, workflow_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        workflow = ApprovalWorkflowService.set_active(workspace=membership.workspace, workflow_id=workflow_id, membership=membership, user=request.user, **data)
        return Response(approval_serializers.ApprovalWorkflowDetailOutputSerializer(workflow).data)


class ApprovalRequestListCreateApi(ApprovalBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        ApprovalRequestPermission.require_list(membership=membership, workspace_id=workspace_id)
        filters = self.filters(request, approval_serializers.ApprovalRequestListQuerySerializer)
        client_only = ApprovalBasePermission.is_client_member(membership)
        if client_only:
            filters['include_archived'] = False
        queryset = ApprovalRequestSelector.get_requests(workspace_id=workspace_id, **filters)
        queryset = self.visible_requests(membership, queryset, filters['include_archived'])
        output = approval_serializers.ClientApprovalRequestOutputSerializer if client_only else approval_serializers.ApprovalRequestOutputSerializer
        return self.list_response(request, queryset, output, approval_pagination.ApprovalRequestPagination)

    class InputSerializer(approval_serializers.ApprovalRequestCreateInputSerializer):
        pass

    def post(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        approval_request = ApprovalRequestService.submit(workspace=membership.workspace, membership=membership, user=request.user, data=data)
        return Response(self.serialize_request(membership=membership, approval_request=approval_request), status=status.HTTP_201_CREATED)


class ApprovalRequestDetailApi(ApprovalBaseApi):
    def get(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        approval_request = self.get_request(membership=membership, request_id=request_id, user=request.user)
        return Response(self.serialize_request(membership=membership, approval_request=approval_request))


class ApprovalRequestDecisionApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ApprovalDecisionInputSerializer):
        pass

    def post(self, request, workspace_id, request_id, stage_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        result = ApprovalDecisionService.decide(workspace=membership.workspace, membership=membership, user=request.user, request_id=request_id, stage_id=stage_id, data=data)
        approval_request = result['approval_request']
        decision = result['decision']
        ApprovalDecisionPermission.require_view_decision(membership=membership, approval_request=approval_request, decision=decision, user=request.user)
        if ApprovalBasePermission.is_client_member(membership):
            decision_data = {'id': str(decision.id), 'decision': decision.decision, 'comment': decision.comment, 'created_at': decision.created_at}
        else:
            decision_data = approval_serializers.ApprovalDecisionOutputSerializer(decision).data
        return Response({'approval_request': self.serialize_request(membership=membership, approval_request=approval_request), 'decision': decision_data, 'created': result['created']})


class ApprovalRequestCancelApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ApprovalCancelInputSerializer):
        pass

    def post(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        approval_request = ApprovalLifecycleService.cancel(workspace=membership.workspace, membership=membership, user=request.user, request_id=request_id, **data)
        return Response(self.serialize_request(membership=membership, approval_request=approval_request))


class ApprovalRequestResubmitApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.StrictSerializer):
        workflow_id = serializers.UUIDField(required=False)
        document_version_id = serializers.UUIDField(required=False, allow_null=True)
        submission_message = serializers.CharField(required=False, allow_blank=True, max_length=approval_serializers.APPROVAL_MESSAGE_MAX_LENGTH, default='')

    def post(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        approval_request = ApprovalRequestService.resubmit(workspace=membership.workspace, membership=membership, user=request.user, previous_request_id=request_id, **data)
        return Response(self.serialize_request(membership=membership, approval_request=approval_request), status=status.HTTP_201_CREATED)


class ApprovalRequestSnapshotApi(ApprovalBaseApi):
    def get(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        approval_request = self.get_request(membership=membership, request_id=request_id, user=request.user, include_snapshot=True)
        ApprovalRequestPermission.require_view_submitted_material(membership=membership, approval_request=approval_request, user=request.user)
        if ApprovalBasePermission.is_client_member(membership):
            snapshot = ApprovalSnapshotService.get_client_snapshot(workspace=membership.workspace, approval_request=approval_request)
        else:
            ApprovalRequestPermission.require_view_internal_metadata(membership=membership, approval_request=approval_request)
            snapshot = ApprovalSnapshotService.get_internal_snapshot(workspace=membership.workspace, approval_request=approval_request)
        return Response(snapshot)


class ApprovalBlockedRequestCancelApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.StrictSerializer):
        reason = serializers.CharField(required=False, allow_blank=False, max_length=approval_serializers.APPROVAL_MESSAGE_MAX_LENGTH)

    def post(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        approval_request = ApprovalLifecycleService.cancel_blocked_request(workspace=membership.workspace, membership=membership, user=request.user, request_id=request_id, **data)
        return Response(self.serialize_request(membership=membership, approval_request=approval_request))


class ClientReviewerAccessListCreateApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ClientReviewerAccessGrantInputSerializer):
        pass

    def get(self, request, workspace_id, client_id):
        membership = self.get_membership(request, workspace_id)
        ClientReviewerAccessPermission.require_list(membership=membership, workspace_id=workspace_id)
        filters = self.filters(request, approval_serializers.ClientReviewerAccessListQuerySerializer)
        queryset = ClientReviewerAccessSelector.get_access_list(workspace_id=workspace_id, client_id=client_id, **filters)
        return self.list_response(request, queryset, approval_serializers.ClientReviewerAccessOutputSerializer, approval_pagination.ClientReviewerAccessPagination)

    def post(self, request, workspace_id, client_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        access = ClientReviewerAccessService.grant(workspace=membership.workspace, client_id=client_id, membership=membership, user=request.user, **data)
        return Response(approval_serializers.ClientReviewerAccessOutputSerializer(access).data)


class ClientReviewerAccessRevokeApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.ClientReviewerAccessRevokeInputSerializer):
        pass

    def post(self, request, workspace_id, client_id, access_id):
        membership = self.get_membership(request, workspace_id)
        data = self.validate_input(request, self.InputSerializer)
        access = ClientReviewerAccessService.revoke(workspace=membership.workspace, client_id=client_id, access_id=access_id, membership=membership, user=request.user, **data)
        return Response(approval_serializers.ClientReviewerAccessOutputSerializer(access).data)


class ClientReviewerAccessReactivateApi(ApprovalBaseApi):
    class InputSerializer(approval_serializers.StrictSerializer):
        pass

    def post(self, request, workspace_id, client_id, access_id):
        membership = self.get_membership(request, workspace_id)
        self.validate_input(request, self.InputSerializer)
        access = ClientReviewerAccessService.reactivate(workspace=membership.workspace, client_id=client_id, access_id=access_id, membership=membership, user=request.user)
        return Response(approval_serializers.ClientReviewerAccessOutputSerializer(access).data)


class ApprovalRequestHistoryApi(ApprovalBaseApi):
    def get(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        item = self.get_request(membership=membership, request_id=request_id, user=request.user)
        ApprovalHistoryPermission.require_view(membership=membership, approval_request=item, user=request.user)
        filters = self.filters(request, approval_serializers.ApprovalHistoryQuerySerializer)
        target_id = item.content_item_id if item.target_type == ApprovalTargetType.CONTENT else item.document_id
        queryset = ApprovalRequestSelector.get_target_history(workspace_id=workspace_id, target_type=item.target_type, target_id=target_id, **filters)
        queryset = self.visible_requests(membership, queryset, True)
        output = approval_serializers.ClientApprovalRequestOutputSerializer if ApprovalBasePermission.is_client_member(membership) else approval_serializers.ApprovalRequestOutputSerializer
        return self.list_response(request, queryset, output, approval_pagination.ApprovalHistoryPagination)


class ApprovalRequestDecisionListApi(ApprovalBaseApi):
    def get(self, request, workspace_id, request_id):
        membership = self.get_membership(request, workspace_id)
        item = self.get_request(membership=membership, request_id=request_id, user=request.user)
        filters = self.filters(request, approval_serializers.ApprovalDecisionHistoryQuerySerializer)
        queryset = ApprovalDecisionSelector.get_request_decisions(workspace_id=workspace_id, request_id=request_id, **filters)
        queryset = ApprovalHistoryPermission.get_visible_decisions(membership=membership, approval_request=item, queryset=queryset)
        output = approval_serializers.ClientApprovalDecisionOutputSerializer if ApprovalBasePermission.is_client_member(membership) else approval_serializers.ApprovalDecisionOutputSerializer
        return self.list_response(request, queryset, output, approval_pagination.ApprovalDecisionPagination)


class ApprovalPersonalQueueApi(ApprovalBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        stage_type = ApprovalQueuePermission.get_personal_queue_stage_type(membership=membership, workspace_id=workspace_id, user=request.user)
        filters = self.filters(request, approval_serializers.ApprovalPersonalQueueQuerySerializer)
        queryset = ApprovalRequestReviewerSelector.get_pending_queue(workspace_id=workspace_id, member_id=membership.id, stage_type=stage_type, **filters)
        client_only = ApprovalBasePermission.is_client_member(membership)
        if client_only:
            queryset = queryset.filter(stage__request__target_type=ApprovalTargetType.CONTENT, stage__request__client_id=F('stage__request__campaign__client_id'))
        output = approval_serializers.ClientApprovalQueueOutputSerializer if client_only else approval_serializers.ApprovalQueueOutputSerializer
        return self.list_response(request, queryset, output, approval_pagination.ApprovalPersonalQueuePagination)


class ApprovalManagementQueueApi(ApprovalBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        ApprovalQueuePermission.require_management_queue(membership=membership, workspace_id=workspace_id, user=request.user)
        filters = self.filters(request, approval_serializers.ApprovalManagementQueueQuerySerializer)
        queryset = ApprovalRequestReviewerSelector.get_management_pending_queue(workspace_id=workspace_id, **filters)
        return self.list_response(request, queryset, approval_serializers.ApprovalQueueOutputSerializer, approval_pagination.ApprovalManagementQueuePagination)


class ApprovalQueueSummaryApi(ApprovalBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(request, workspace_id)
        ApprovalQueuePermission.require_summary(membership=membership, workspace_id=workspace_id, user=request.user)
        summary = ApprovalRequestReviewerSelector.get_pending_summary(workspace_id=workspace_id, member_id=None)
        return Response(approval_serializers.ApprovalQueueSummaryOutputSerializer(summary).data)