from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from campaignflow.core.apis import PrivateApi
from .permissions import ClientPermission
from .selectors import ClientSelector
from .services import ClientService
from .serializers import ClientInputSerializer, ClientOutputSerializer


class ClientPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class ClientListCreateApi(PrivateApi):
    class QuerySerializer(serializers.Serializer):
        search = serializers.CharField(required=False, max_length=255)
        include_archived = serializers.BooleanField(required=False, default=False)

    def get(self, request, workspace_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        query = self.QuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        queryset = ClientSelector.get_clients(workspace=member.workspace, **query.validated_data)
        paginator = ClientPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(ClientOutputSerializer(page, many=True).data)

    def post(self, request, workspace_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        serializer = ClientInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        client = ClientService.create(workspace=member.workspace, user=request.user, data=serializer.validated_data)
        return Response(ClientOutputSerializer(client).data, status=status.HTTP_201_CREATED)


class ClientDetailApi(PrivateApi):
    def get(self, request, workspace_id, client_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        client = ClientSelector.get_by_id(workspace=member.workspace, client_id=client_id, include_archived=True)
        if client is None:
            raise NotFound("Client not found.")
        return Response(ClientOutputSerializer(client).data)

    def patch(self, request, workspace_id, client_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        serializer = ClientInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        client = ClientService.update(workspace=member.workspace, user=request.user, client_id=client_id, data=serializer.validated_data)
        return Response(ClientOutputSerializer(client).data)

    def delete(self, request, workspace_id, client_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        ClientService.set_archived(workspace=member.workspace, user=request.user, client_id=client_id, archived=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ClientRestoreApi(PrivateApi):
    def post(self, request, workspace_id, client_id):
        member = ClientPermission.get_membership(workspace_id=workspace_id, user=request.user)
        client = ClientService.set_archived(workspace=member.workspace, user=request.user, client_id=client_id, archived=False)
        return Response(ClientOutputSerializer(client).data)
