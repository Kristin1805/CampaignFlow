from rest_framework.pagination import PageNumberPagination

from .constants import COMMENT_MAX_PAGE_SIZE, COMMENT_REPLY_PAGE_SIZE, COMMENT_THREAD_PAGE_SIZE


class CommentBasePagination(PageNumberPagination):
    page_size = COMMENT_THREAD_PAGE_SIZE
    page_query_param = "page"
    page_size_query_param = "page_size"
    max_page_size = COMMENT_MAX_PAGE_SIZE


class CommentThreadPagination(CommentBasePagination):
    pass


class CommentReplyPagination(CommentBasePagination):
    page_size = COMMENT_REPLY_PAGE_SIZE