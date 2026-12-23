from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi

from .pagination import UTMPagination
from .permissions import UTMPermission
from .selectors import UTMSelector
from .serializers import UTMTemplateInputSerializer, UTMTemplateUpdateSerializer, UTMTemplateOutputSerializer, UTMArchiveSerializer, UTMTargetSerializer, UTMLinkCreateSerializer, UTMLinkUpdateSerializer, UTMApplySerializer, UTMBulkSerializer, UTMListQuerySerializer, UTMLinkListQuerySerializer, UTMHistoryQuerySerializer, UTMLinkOutputSerializer, UTMLinkVersionOutputSerializer
from .services import UTMTemplateService, UTMGenerationService, UTMLinkService


class UTMBaseApi(PrivateApi):
    parser_classes = [JSONParser]

    @staticmethod
    def validate_input(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_query(request, serializer_class):
        duplicates = {key: "Multiple values are not allowed." for key, values in request.query_params.lists() if len(values) != 1}
        if duplicates:
            raise ValidationError(duplicates)
        serializer = serializer_class(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        filters = dict(serializer.validated_data)
        filters.pop("page", None)
        filters.pop("page_size", None)
        return filters

    def paginate(self, request, queryset, serializer_class):
        paginator = UTMPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(serializer_class(page, many=True).data)


class UTMTemplateListCreateApi(UTMBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = UTMPermission.view(workspace_id=workspace_id, user=request.user)
        filters = self.validate_query(request, UTMListQuerySerializer)
        return self.paginate(request, UTMSelector.list_templates(membership.workspace, filters), UTMTemplateOutputSerializer)

    def post(self, request, workspace_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMTemplateInputSerializer)
        template = UTMTemplateService.create(workspace_id=workspace_id, user=request.user, data=data)
        return Response(UTMTemplateOutputSerializer(template).data, status=status.HTTP_201_CREATED)


class UTMTemplateDetailApi(UTMBaseApi):
    def get(self, request, workspace_id, template_id, *args, **kwargs):
        membership = UTMPermission.view(workspace_id=workspace_id, user=request.user)
        template = UTMSelector.template(membership.workspace, template_id)
        return Response(UTMTemplateOutputSerializer(template).data)

    def put(self, request, workspace_id, template_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMTemplateUpdateSerializer)
        template = UTMTemplateService.update(workspace_id=workspace_id, user=request.user, template_id=template_id, data=data)
        return Response(UTMTemplateOutputSerializer(template).data)


class UTMTemplateArchiveApi(UTMBaseApi):
    archived = True

    def post(self, request, workspace_id, template_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMArchiveSerializer)
        template = UTMTemplateService.set_archived(workspace_id=workspace_id, user=request.user, template_id=template_id, archived=self.archived, **data)
        return Response(UTMTemplateOutputSerializer(template).data)


class UTMTemplateRestoreApi(UTMTemplateArchiveApi):
    archived = False


class UTMPreviewApi(UTMBaseApi):
    def post(self, request, workspace_id, *args, **kwargs):
        UTMPermission.view(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMTargetSerializer)
        return Response(UTMGenerationService.preview(workspace_id=workspace_id, user=request.user, data=data))


class UTMLinkListCreateApi(UTMBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = UTMPermission.view(workspace_id=workspace_id, user=request.user)
        filters = self.validate_query(request, UTMLinkListQuerySerializer)
        return self.paginate(request, UTMSelector.list_links(membership.workspace, filters), UTMLinkOutputSerializer)

    def post(self, request, workspace_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMLinkCreateSerializer)
        link = UTMLinkService.create(workspace_id=workspace_id, user=request.user, data=data)
        return Response(UTMLinkOutputSerializer(link).data, status=status.HTTP_201_CREATED)


class UTMLinkDetailApi(UTMBaseApi):
    def get(self, request, workspace_id, link_id, *args, **kwargs):
        membership = UTMPermission.view(workspace_id=workspace_id, user=request.user)
        link = UTMSelector.link_for_output(membership.workspace, link_id)
        return Response(UTMLinkOutputSerializer(link).data)

    def patch(self, request, workspace_id, link_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMLinkUpdateSerializer)
        link = UTMLinkService.update(workspace_id=workspace_id, user=request.user, link_id=link_id, data=data)
        return Response(UTMLinkOutputSerializer(link).data)


class UTMLinkApplyApi(UTMBaseApi):
    def post(self, request, workspace_id, link_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMApplySerializer)
        link = UTMLinkService.apply(workspace_id=workspace_id, user=request.user, link_id=link_id, **data)
        return Response(UTMLinkOutputSerializer(link).data)


class UTMLinkArchiveApi(UTMBaseApi):
    archived = True

    def post(self, request, workspace_id, link_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMArchiveSerializer)
        link = UTMLinkService.set_archived(workspace_id=workspace_id, user=request.user, link_id=link_id, archived=self.archived, **data)
        return Response(UTMLinkOutputSerializer(link).data)


class UTMLinkRestoreApi(UTMLinkArchiveApi):
    archived = False


class UTMLinkHistoryApi(UTMBaseApi):
    def get(self, request, workspace_id, link_id, *args, **kwargs):
        membership = UTMPermission.view(workspace_id=workspace_id, user=request.user)
        UTMSelector.link(membership.workspace, link_id)
        self.validate_query(request, UTMHistoryQuerySerializer)
        versions = UTMSelector.versions(membership.workspace, link_id=link_id).select_related("link")
        return self.paginate(request, versions, UTMLinkVersionOutputSerializer)


class UTMBulkGenerateApi(UTMBaseApi):
    def post(self, request, workspace_id, *args, **kwargs):
        UTMPermission.manage(workspace_id=workspace_id, user=request.user)
        data = self.validate_input(request, UTMBulkSerializer)
        receipt, versions, replayed = UTMLinkService.bulk_generate(workspace_id=workspace_id, user=request.user, data=data)
        return Response({"batch_id": str(receipt.pk), "request_key": str(receipt.request_key), "replayed": replayed, "count": len(versions), "versions": UTMLinkVersionOutputSerializer(versions, many=True).data}, status=status.HTTP_200_OK if replayed else status.HTTP_201_CREATED)
