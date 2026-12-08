from rest_framework.pagination import PageNumberPagination

from campaignflow.tasks.constants import TASK_PAGE_SIZE, TASK_MAX_PAGE_SIZE


class TaskBasePagination(PageNumberPagination):
    page_size = TASK_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = TASK_MAX_PAGE_SIZE


class TaskPagination(TaskBasePagination):
    pass


class TaskDependencyPagination(TaskBasePagination):
    pass


class TaskStatusHistoryPagination(TaskBasePagination):
    pass


class TaskCommentPagination(TaskBasePagination):
    pass


class TaskActivityPagination(TaskBasePagination):
    pass