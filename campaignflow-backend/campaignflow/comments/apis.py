from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi

from .pagination import CommentReplyPagination, CommentThreadPagination
from .permissions import CommentPermission
from .selectors import CommentSelector, CommentThreadSelector
from .serializers import (
    CommentEditInputSerializer, CommentOutputSerializer,
    CommentPaginationQuerySerializer, CommentReplyInputSerializer,
    CommentRevisionInputSerializer, CommentSummaryOutputSerializer,
    CommentThreadCreateInputSerializer, CommentThreadFilterSerializer,
    CommentThreadListQuerySerializer, CommentThreadOutputSerializer,
)
from .services import CommentService


class CommentBaseApi(PrivateApi):
    permission_service = CommentPermission

    def get_membership(self, *, request, workspace_id):
        return self.permission_service.get_membership(workspace_id=workspace_id, user=request.user)

    @staticmethod
    def validate_input(*, request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_query(*, request, serializer_class):
        data = {}
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            data[key] = values[0]
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return dict(serializer.validated_data)

    def paginate(self, *, request, queryset, pagination_class, output_serializer):
        paginator = pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(output_serializer(instance=page, many=True).data)

    def get_thread(self, *, membership, thread_id):
        thread = CommentThreadSelector.get_by_id(
            workspace_id=membership.workspace_id, membership=membership, thread_id=thread_id,
        )
        if thread is None:
            raise NotFound("Comment thread not found.")
        self.permission_service.require_view_thread(membership=membership, thread=thread, user=membership.user)
        return thread

    @staticmethod
    def serialize_thread(thread, *, response_status=status.HTTP_200_OK):
        return Response(CommentThreadOutputSerializer(instance=thread).data, status=response_status)

    @staticmethod
    def serialize_mutation(comment, thread_revision, *, response_status=status.HTTP_200_OK):
        return Response({
            "comment": CommentOutputSerializer(instance=comment).data,
            "thread_revision": thread_revision,
        }, status=response_status)


class CommentThreadListCreateApi(CommentBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        filters = self.validate_query(request=request, serializer_class=CommentThreadListQuerySerializer)
        filters.pop("page", None)
        filters.pop("page_size", None)

        queryset = CommentThreadSelector.get_threads(
            workspace_id=workspace_id, membership=membership, filters=filters,
        )
        return self.paginate(
            request=request, queryset=queryset,
            pagination_class=CommentThreadPagination, output_serializer=CommentThreadOutputSerializer,
        )

    def post(self, request, workspace_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CommentThreadCreateInputSerializer)
        thread, initial = CommentService.create_thread(workspace_id=workspace_id, user=request.user, data=data)
        return Response({
            **CommentThreadOutputSerializer(instance=thread).data,
            "initial_comment": CommentOutputSerializer(instance=initial).data,
        }, status=status.HTTP_201_CREATED)


class CommentThreadSummaryApi(CommentBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        filters = self.validate_query(request=request, serializer_class=CommentThreadFilterSerializer)
        summary = CommentThreadSelector.get_summary(
            workspace_id=workspace_id, membership=membership, filters=filters,
        )
        return Response(CommentSummaryOutputSerializer(instance=summary).data)


class CommentThreadDetailApi(CommentBaseApi):
    def get(self, request, workspace_id, thread_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        thread = self.get_thread(membership=membership, thread_id=thread_id)
        return self.serialize_thread(thread)


class CommentReplyListCreateApi(CommentBaseApi):
    def get(self, request, workspace_id, thread_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        self.get_thread(membership=membership, thread_id=thread_id)
        self.validate_query(request=request, serializer_class=CommentPaginationQuerySerializer)
        queryset = CommentSelector.get_comments(
            workspace_id=workspace_id, membership=membership, thread_id=thread_id,
        )
        return self.paginate(
            request=request, queryset=queryset,
            pagination_class=CommentReplyPagination, output_serializer=CommentOutputSerializer,
        )

    def post(self, request, workspace_id, thread_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CommentReplyInputSerializer)
        comment, revision = CommentService.add_reply(
            workspace_id=workspace_id, user=request.user, thread_id=thread_id, **data,
        )
        return self.serialize_mutation(comment, revision, response_status=status.HTTP_201_CREATED)


class CommentDetailApi(CommentBaseApi):
    def get(self, request, workspace_id, thread_id, comment_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        self.get_thread(membership=membership, thread_id=thread_id)
        comment = CommentSelector.get_by_id(
            workspace_id=workspace_id, membership=membership, thread_id=thread_id, comment_id=comment_id,
        )
        if comment is None:
            raise NotFound("Comment not found.")
        return Response(CommentOutputSerializer(instance=comment).data)

    def patch(self, request, workspace_id, thread_id, comment_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CommentEditInputSerializer)
        comment, revision = CommentService.edit_comment(
            workspace_id=workspace_id, user=request.user, thread_id=thread_id, comment_id=comment_id, **data,
        )
        return self.serialize_mutation(comment, revision)

    def delete(self, request, workspace_id, thread_id, comment_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_query(request=request, serializer_class=CommentRevisionInputSerializer)
        comment, revision = CommentService.delete_comment(
            workspace_id=workspace_id, user=request.user, thread_id=thread_id, comment_id=comment_id, **data,
        )
        # Return the tombstone and latest revisions for optimistic concurrency.
        return self.serialize_mutation(comment, revision)


class CommentThreadResolveApi(CommentBaseApi):
    def post(self, request, workspace_id, thread_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CommentRevisionInputSerializer)
        thread = CommentService.set_resolution(
            workspace_id=workspace_id, user=request.user, thread_id=thread_id, resolved=True, **data,
        )
        return self.serialize_thread(thread)


class CommentThreadReopenApi(CommentBaseApi):
    def post(self, request, workspace_id, thread_id, *args, **kwargs):
        self.get_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CommentRevisionInputSerializer)
        thread = CommentService.set_resolution(
            workspace_id=workspace_id, user=request.user, thread_id=thread_id, resolved=False, **data,
        )
        return self.serialize_thread(thread)