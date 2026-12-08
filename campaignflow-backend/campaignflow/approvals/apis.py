from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.approvals.pagination import TaskApprovalPagination, TaskApprovalPendingPagination
from campaignflow.approvals.permissions import TaskApprovalPermission
from campaignflow.approvals.selectors import TaskApprovalSelector
from campaignflow.approvals.services import TaskApprovalService
from campaignflow.approvals.serializers import TaskApprovalCreateInputSerializer, TaskApprovalApproveInputSerializer, TaskApprovalRequestChangesInputSerializer, TaskApprovalCancelInputSerializer, TaskApprovalListQuerySerializer, TaskApprovalPendingQuerySerializer, TaskApprovalOutputSerializer
from campaignflow.core.apis import PrivateApi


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
            raise ValidationError({
                field: "Multiple values are not allowed." for field in sorted(duplicate_fields)
            })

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