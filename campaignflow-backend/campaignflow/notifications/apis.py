from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from .permissions import NotificationPermission
from .pagination import NotificationPagination
from .selectors import NotificationSelector as S
from .services import NotificationService, NotificationPreferenceService
from . import serializers as I


class NotificationBaseApi(PrivateApi):
    @staticmethod
    def membership(request, workspace_id):
        return NotificationPermission.membership(workspace_id=workspace_id, user=request.user)

    @staticmethod
    def validate_query(request, serializer_class):
        data = {}
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            data[key] = values[0]
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_input(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    @staticmethod
    def serialize(row):
        return I.NotificationOutputSerializer(instance=row).data


class NotificationListApi(NotificationBaseApi):
    def get(self, request, workspace_id):
        membership = self.membership(request, workspace_id)
        filters = self.validate_query(request, I.InboxQuerySerializer)
        if filters["channel"] == "email":
            queryset = S.visible(membership, inbox=False).filter(email_delivery__isnull=False)
            if filters.get("unread") is not None:
                queryset = queryset.filter(read_at__isnull=filters["unread"])
            if filters.get("category"):
                queryset = queryset.filter(category=filters["category"])
            queryset = queryset.order_by("-created_at", "-id")
        else:
            queryset = S.inbox(membership, unread=filters.get("unread"), category=filters.get("category"))
        paginator = NotificationPagination()
        page = paginator.paginate_queryset(S.with_navigation(queryset), request, view=self)
        return paginator.get_paginated_response(I.NotificationOutputSerializer(instance=page, many=True).data)


class NotificationDetailApi(NotificationBaseApi):
    def get(self, request, workspace_id, notification_id):
        membership = self.membership(request, workspace_id)
        self.validate_query(request, I.EmptySerializer)
        from django.db.models import Q
        queryset = S.visible(membership, inbox=False).filter(pk=notification_id).filter(Q(in_app=True) | Q(email_delivery__isnull=False))
        row = S.with_navigation(queryset).first()
        if row is None:
            raise NotFound("Notification not found.")
        return Response(self.serialize(row))


class NotificationUnreadCountApi(NotificationBaseApi):
    def get(self, request, workspace_id):
        membership = self.membership(request, workspace_id)
        self.validate_query(request, I.EmptySerializer)
        return Response({"unread_count": S.inbox(membership, unread=True).count()})


class NotificationReadApi(NotificationBaseApi):
    def post(self, request, workspace_id, notification_id):
        membership = self.membership(request, workspace_id)
        data = self.validate_input(request, I.ReadInputSerializer)
        row = NotificationService.mark_read(membership=membership, notification_id=notification_id, read=data["read"])
        return Response({"id": row.pk, "is_read": row.read_at is not None, "read_at": row.read_at})


class NotificationReadAllApi(NotificationBaseApi):
    def post(self, request, workspace_id):
        membership = self.membership(request, workspace_id)
        self.validate_input(request, I.EmptySerializer)
        return Response({"updated": NotificationService.mark_all_read(membership=membership)})


class NotificationPreferencesApi(NotificationBaseApi):
    def get(self, request, workspace_id):
        membership = self.membership(request, workspace_id)
        self.validate_query(request, I.EmptySerializer)
        return Response(NotificationPreferenceService.get(membership))

    def patch(self, request, workspace_id):
        membership = self.membership(request, workspace_id)
        data = self.validate_input(request, I.PreferencesInputSerializer)
        return Response(NotificationPreferenceService.update(membership=membership, data=data))
