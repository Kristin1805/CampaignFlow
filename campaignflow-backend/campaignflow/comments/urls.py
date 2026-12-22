from django.urls import path

from .apis import (
    CommentDetailApi, CommentReplyListCreateApi, CommentThreadDetailApi,
    CommentThreadListCreateApi, CommentThreadReopenApi, CommentThreadResolveApi,
    CommentThreadSummaryApi,
)

THREAD_PREFIX = "workspaces/<uuid:workspace_id>/comments/threads/"
THREAD_DETAIL_PREFIX = THREAD_PREFIX + "<uuid:thread_id>/"
MESSAGE_PREFIX = THREAD_DETAIL_PREFIX + "comments/"

urlpatterns = [
    path(THREAD_PREFIX, CommentThreadListCreateApi.as_view(), name="comment-thread-list-create"),
    path(THREAD_PREFIX + "summary/", CommentThreadSummaryApi.as_view(), name="comment-thread-summary"),
    path(THREAD_DETAIL_PREFIX, CommentThreadDetailApi.as_view(), name="comment-thread-detail"),
    path(THREAD_DETAIL_PREFIX + "resolve/", CommentThreadResolveApi.as_view(), name="comment-thread-resolve"),
    path(THREAD_DETAIL_PREFIX + "reopen/", CommentThreadReopenApi.as_view(), name="comment-thread-reopen"),
    path(MESSAGE_PREFIX, CommentReplyListCreateApi.as_view(), name="comment-list-create"),
    path(MESSAGE_PREFIX + "<uuid:comment_id>/", CommentDetailApi.as_view(), name="comment-detail"),
]