from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.core.apis import PrivateApi
from campaignflow.tasks.pagination import TaskCommentPagination, TaskActivityPagination, TaskPagination
from campaignflow.tasks.permissions import TaskBasePermission, TaskDependencyPermission, TaskStatusPermission, TaskCommentPermission
from campaignflow.tasks.selectors import TaskSelector, TaskDependencySelector, TaskStatusSelector, TaskCommentSelector, TaskActivitySelector
from campaignflow.tasks.services import TaskService, TaskDependencyService, TaskStatusService, TaskCommentService
from campaignflow.tasks.serializers import TaskOutputSerializer, TaskCreateInputSerializer, TaskUpdateInputSerializer, TaskListQuerySerializer, TaskDependencyOutputSerializer, TaskDependencyCreateInputSerializer, TaskStatusInputSerializer, TaskStatusHistoryOutputSerializer, TaskCommentInputSerializer, TaskCommentOutputSerializer, TaskActivityOutputSerializer, TaskActivityQuerySerializer


class TaskApiPermission(TaskBasePermission):
    @classmethod
    def require_management(cls, membership):
        if not cls.can_manage(membership=membership):
            raise PermissionDenied("You cannot manage workspace tasks.")


class TaskBaseApi(PrivateApi):
    @staticmethod
    def validate_input(request, serializer_class, partial=False):
        serializer = serializer_class(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_query(request, serializer_class):
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
        serializer = serializer_class(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


    def paginate_queryset(self, request, queryset, serializer_class, pagination_class):
        paginator = pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(serializer_class(page, many=True).data)


class CampaignTasksApi(TaskBaseApi):
    def get(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = TaskApiPermission.get_membership(workspace_id=workspace_id, user=request.user)

        campaign = CampaignSelector.get_by_id(workspace=membership.workspace, campaign_id=campaign_id)
        if campaign is None:
            raise NotFound("Campaign not found.")

        filters = self.validate_query(request, TaskListQuerySerializer)

        tasks = TaskSelector.get_campaign_tasks(workspace=membership.workspace, campaign_id=campaign_id)
        if "skill" in filters:
            tasks = tasks.filter(required_skill__code=filters["skill"])
        tasks = tasks.select_related(None).select_related("required_skill")
        if "page" in filters or "page_size" in filters:
            return self.paginate_queryset(request, tasks, TaskOutputSerializer, TaskPagination)
        return Response(TaskOutputSerializer(tasks, many=True).data)

    def post(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = TaskApiPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskApiPermission.require_management(membership)

        campaign = CampaignSelector.get_by_id(workspace=membership.workspace, campaign_id=campaign_id)
        if campaign is None:
            raise NotFound("Campaign not found.")

        data = self.validate_input(request, TaskCreateInputSerializer)

        task = TaskService.create_task(
            workspace=membership.workspace, campaign=campaign,
            data=data, actor=request.user,
        )

        return Response(TaskOutputSerializer(task).data, status=status.HTTP_201_CREATED)


class TaskDetailApi(TaskBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskApiPermission.get_membership(workspace_id=workspace_id, user=request.user)
        task = TaskSelector.get_by_id(workspace=membership.workspace, task_id=task_id)

        if task is None:
            raise NotFound("Task not found.")

        return Response(TaskOutputSerializer(task).data)

    def patch(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskApiPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskApiPermission.require_management(membership)

        data = self.validate_input(request, TaskUpdateInputSerializer)

        task = TaskService.update_task(
            workspace=membership.workspace, task_id=task_id,
            data=data, actor=request.user,
        )

        return Response(TaskOutputSerializer(task).data)

    def delete(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskApiPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskApiPermission.require_management(membership)

        TaskService.delete_task(workspace=membership.workspace, task_id=task_id, actor=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskDependencyListCreateApi(TaskBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskDependencyPermission.get_membership(workspace_id=workspace_id, user=request.user)
        task = TaskDependencySelector.get_task(workspace=membership.workspace, task_id=task_id)
        if task is None:
            raise NotFound("Task not found.")

        dependencies = TaskDependencySelector.get_dependencies(workspace=membership.workspace, task_id=task_id)
        dependents = TaskDependencySelector.get_dependents(workspace=membership.workspace, task_id=task_id)

        return Response({
            "task_id": str(task.id),
            "dependencies": TaskDependencyOutputSerializer(dependencies, many=True).data,
            "dependents": TaskDependencyOutputSerializer(dependents, many=True).data,
        })

    def post(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskDependencyPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskDependencyPermission.require_management(membership=membership)

        data = self.validate_input(request, TaskDependencyCreateInputSerializer)

        dependency = TaskDependencyService.create_dependency(
            workspace=membership.workspace, task_id=task_id,
            actor=request.user, **data,
        )
        return Response(TaskDependencyOutputSerializer(dependency).data, status=status.HTTP_201_CREATED)


class TaskDependencyDeleteApi(TaskBaseApi):
    def delete(self, request, workspace_id, task_id, dependency_id, *args, **kwargs):
        membership = TaskDependencyPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskDependencyPermission.require_management(membership=membership)

        TaskDependencyService.delete_dependency(
            workspace=membership.workspace, task_id=task_id,
            dependency_id=dependency_id, actor=request.user,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskStatusUpdateApi(TaskBaseApi):
    def patch(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskStatusPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskStatusPermission.require_status_update(membership=membership)

        data = self.validate_input(request, TaskStatusInputSerializer)

        task = TaskStatusService.change_status(workspace=membership.workspace, task_id=task_id, new_status=data["status"], changed_by=request.user,)

        return Response({
            "id": str(task.id),
            "status": task.status,
            "updated_at": task.updated_at,
        }, status=status.HTTP_200_OK)


class TaskStatusHistoryApi(TaskBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskStatusPermission.get_membership(workspace_id=workspace_id, user=request.user)
        task = TaskStatusSelector.get_task(workspace=membership.workspace, task_id=task_id)
        if task is None:
            raise NotFound("Task not found.")

        history = TaskStatusSelector.get_status_history(workspace=membership.workspace, task_id=task_id)
        return Response({
            "task_id": str(task.id),
            "history": TaskStatusHistoryOutputSerializer(history, many=True).data,
        }, status=status.HTTP_200_OK)


class TaskCommentListCreateApi(TaskBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskCommentPermission.get_membership(workspace_id=workspace_id, user=request.user)
        task = TaskCommentSelector.get_task(
            workspace=membership.workspace, task_id=task_id, include_archived=True
        )
        if task is None:
            raise NotFound("Task not found.")

        comments = TaskCommentSelector.get_comments(workspace=membership.workspace, task_id=task_id)
        return self.paginate_queryset(request, comments, TaskCommentOutputSerializer, TaskCommentPagination)

    def post(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskCommentPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskCommentPermission.require_comment_access(membership=membership)

        data = self.validate_input(request, TaskCommentInputSerializer)

        comment = TaskCommentService.create_comment(
            workspace=membership.workspace, task_id=task_id,
            author=request.user, content=data["content"],
        )
        return Response(TaskCommentOutputSerializer(comment).data, status=status.HTTP_201_CREATED)


class TaskCommentDetailApi(TaskBaseApi):
    def patch(self, request, workspace_id, task_id, comment_id, *args, **kwargs):
        membership = TaskCommentPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskCommentPermission.require_comment_access(membership=membership)

        data = self.validate_input(request, TaskCommentInputSerializer)

        comment = TaskCommentService.update_comment(
            workspace=membership.workspace, task_id=task_id, comment_id=comment_id,
            user=request.user, membership=membership, content=data["content"],
        )
        return Response(TaskCommentOutputSerializer(comment).data)

    def delete(self, request, workspace_id, task_id, comment_id, *args, **kwargs):
        membership = TaskCommentPermission.get_membership(workspace_id=workspace_id, user=request.user)
        TaskCommentPermission.require_comment_access(membership=membership)

        TaskCommentService.delete_comment(
            workspace=membership.workspace, task_id=task_id,
            comment_id=comment_id, user=request.user, membership=membership,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskActivityListApi(TaskBaseApi):
    def get(self, request, workspace_id, task_id, *args, **kwargs):
        membership = TaskCommentPermission.get_membership(workspace_id=workspace_id, user=request.user)
        task = TaskCommentSelector.get_task(
            workspace=membership.workspace, task_id=task_id, include_archived=True
        )
        if task is None:
            raise NotFound("Task not found.")

        activities = TaskActivitySelector.get_activities(workspace=membership.workspace, task_id=task_id)
        filters = self.validate_query(request, TaskActivityQuerySerializer)
        for key, lookup in (("action", "action"), ("actor_id", "actor_id"), ("created_from", "created_at__gte"), ("created_to", "created_at__lte")):
            if key in filters:
                activities = activities.filter(**{lookup: filters[key]})
        return self.paginate_queryset(request, activities, TaskActivityOutputSerializer, TaskActivityPagination)