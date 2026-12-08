from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi

from .pagination import ClientPagination
from .permissions import ClientPermission
from .selectors import ClientSelector
from .services import ClientService
from .serializers import ClientCreateInputSerializer, ClientUpdateInputSerializer, ClientListFilterSerializer, ClientOutputSerializer


class ClientBaseApi(PrivateApi):
    pagination_class = ClientPagination
    output_serializer_class = ClientOutputSerializer

    @staticmethod
    def get_membership(*, workspace_id, user):
        return ClientPermission.get_membership(workspace_id=workspace_id, user=user)

    @staticmethod
    def get_client(*, workspace, client_id, include_archived=False):
        client = ClientSelector.get_by_id(workspace=workspace, client_id=client_id, include_archived=include_archived)

        if client is None:
            raise NotFound("Client not found.")

        return client

    @staticmethod
    def validate_input(*, serializer_class, data):
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @classmethod
    def validate_query(cls, *, request, serializer_class):
        duplicates = {key: "Multiple values are not allowed." for key in request.query_params if len(request.query_params.getlist(key)) > 1}

        if duplicates:
            raise ValidationError(duplicates)

        return cls.validate_input(serializer_class=serializer_class, data=request.query_params.dict())

    def serialize(self, instance, *, many=False):
        return self.output_serializer_class(instance=instance, many=many).data

    def paginate_queryset(self, *, request, queryset):
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(self.serialize(page, many=True))


class ClientListCreateApi(ClientBaseApi):
    def get(self, request, workspace_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        filters = self.validate_query(request=request, serializer_class=ClientListFilterSerializer)

        queryset = ClientSelector.get_clients(
            workspace=membership.workspace,
            search=filters.get("search"),
            include_archived=filters.get("include_archived", False),
        )

        return self.paginate_queryset(request=request, queryset=queryset)

    def post(self, request, workspace_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        ClientPermission.require_management(membership=membership)

        data = self.validate_input(serializer_class=ClientCreateInputSerializer, data=request.data)
        client = ClientService.create(workspace=membership.workspace, user=request.user, data=data)

        return Response(self.serialize(client), status=status.HTTP_201_CREATED)


class ClientDetailApi(ClientBaseApi):
    def get(self, request, workspace_id, client_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        client = self.get_client(workspace=membership.workspace, client_id=client_id, include_archived=True)

        return Response(self.serialize(client))

    def patch(self, request, workspace_id, client_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        ClientPermission.require_management(membership=membership)

        data = self.validate_input(serializer_class=ClientUpdateInputSerializer, data=request.data)
        client = ClientService.update(workspace=membership.workspace, user=request.user, client_id=client_id, data=data)

        return Response(self.serialize(client))

    def delete(self, request, workspace_id, client_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        ClientPermission.require_management(membership=membership)

        ClientService.set_archived(workspace=membership.workspace, user=request.user, client_id=client_id, archived=True)

        return Response(status=status.HTTP_204_NO_CONTENT)


class ClientRestoreApi(ClientBaseApi):
    def post(self, request, workspace_id, client_id):
        membership = self.get_membership(workspace_id=workspace_id, user=request.user)
        ClientPermission.require_management(membership=membership)

        client = ClientService.set_archived(workspace=membership.workspace, user=request.user, client_id=client_id, archived=False)

        return Response(self.serialize(client))