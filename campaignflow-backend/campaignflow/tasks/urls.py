from django.urls import path

from campaignflow.tasks.apis import CampaignTasksApi, TaskDetailApi, TaskDependencyDeleteApi, TaskDependencyListCreateApi, TaskStatusUpdateApi, TaskStatusHistoryApi, TaskCommentListCreateApi, TaskActivityListApi, TaskCommentDetailApi


WORKSPACE_PREFIX = "workspaces/<uuid:workspace_id>/"
CAMPAIGN_TASKS_PREFIX = WORKSPACE_PREFIX + "campaigns/<uuid:campaign_id>/tasks/"
TASK_PREFIX = WORKSPACE_PREFIX + "tasks/<uuid:task_id>/"
TASK_DEPENDENCY_PREFIX = TASK_PREFIX + "dependencies/"
TASK_COMMENT_PREFIX = TASK_PREFIX + "comments/"


urlpatterns = [
    path(CAMPAIGN_TASKS_PREFIX, CampaignTasksApi.as_view(), name="campaign-tasks"),
    path(TASK_PREFIX, TaskDetailApi.as_view(), name="task-detail"),

    path(TASK_DEPENDENCY_PREFIX, TaskDependencyListCreateApi.as_view(), name="task-dependency-list-create"),
    path(TASK_DEPENDENCY_PREFIX + "<uuid:dependency_id>/", TaskDependencyDeleteApi.as_view(), name="task-dependency-delete"),

    path(TASK_PREFIX + "status/", TaskStatusUpdateApi.as_view(), name="task-status-update"),
    path(TASK_PREFIX + "status-history/", TaskStatusHistoryApi.as_view(), name="task-status-history"),

    path(TASK_COMMENT_PREFIX, TaskCommentListCreateApi.as_view(), name="task-comment-list-create"),
    path(TASK_COMMENT_PREFIX + "<uuid:comment_id>/", TaskCommentDetailApi.as_view(), name="task-comment-detail"),

    path(TASK_PREFIX + "activity/", TaskActivityListApi.as_view(), name="task-activity-list"),
]