from django.db import transaction
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi

from .enums import ExportStatus
from .pagination import ExportPagination
from .permissions import ExportPermission
from .providers.registry import ExportProviderRegistry
from .selectors import ExportSelector
from .serializers import ExportCreateSerializer, ExportListQuerySerializer, ExportColumnQuerySerializer, ExportJobOutputSerializer, ExportJobDetailSerializer
from .services import ExportService


class ExportBaseApi(PrivateApi):
    parser_classes = [JSONParser]

    @staticmethod
    def membership(request, workspace_id):
        return ExportPermission.management(workspace_id=workspace_id, user=request.user)

    @staticmethod
    def validate_query(request, serializer_class):
        duplicates = {key: "Multiple values are not allowed." for key, values in request.query_params.lists() if len(values) != 1}
        if duplicates:
            raise ValidationError(duplicates)
        serializer = serializer_class(data=request.query_params.dict())
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class ExportListCreateApi(ExportBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        self.membership(request, workspace_id)
        filters = dict(self.validate_query(request, ExportListQuerySerializer))
        filters.pop("page", None)
        filters.pop("page_size", None)
        jobs = ExportSelector.jobs(workspace_id, request.user).filter(**filters).defer("scope_manifest", "config", "request_digest", "storage_key")
        paginator = ExportPagination()
        page = paginator.paginate_queryset(jobs, request, view=self)
        return paginator.get_paginated_response(ExportJobOutputSerializer(page, many=True).data)

    def post(self, request, workspace_id, *args, **kwargs):
        self.membership(request, workspace_id)
        serializer = ExportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = ExportService.create(workspace_id=workspace_id, user=request.user, data=serializer.validated_data)
        response_status = status.HTTP_202_ACCEPTED if job.status in (ExportStatus.PENDING, ExportStatus.PROCESSING) else status.HTTP_200_OK
        return Response(ExportJobDetailSerializer(job).data, status=response_status)


class ExportColumnsApi(ExportBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.membership(request, workspace_id)
        spec = dict(self.validate_query(request, ExportColumnQuerySerializer))
        campaign_id, client_id = spec.pop("campaign_id", None), spec.pop("client_id", None)
        ExportSelector.validate_scope(membership.workspace, campaign_id=campaign_id, client_id=client_id)
        provider = ExportProviderRegistry.get(workspace=membership.workspace, membership=membership, spec=spec, campaign_id=campaign_id, client_id=client_id)
        return Response({"export_type": spec["export_type"], "columns": [{"key": column.key, "label": column.label, "default": column.default} for column in provider.available_columns()]})


class ExportDetailApi(ExportBaseApi):
    def get(self, request, workspace_id, job_id, *args, **kwargs):
        self.membership(request, workspace_id)
        job = ExportSelector.job(workspace_id, request.user, job_id)
        return Response(ExportJobDetailSerializer(job).data)


class ExportCancelApi(ExportBaseApi):
    def post(self, request, workspace_id, job_id, *args, **kwargs):
        if request.data != {}:
            raise ValidationError("Cancellation expects an empty object.")
        job = ExportService.cancel(workspace_id=workspace_id, user=request.user, job_id=job_id)
        return Response(ExportJobOutputSerializer(job).data)


class ExportDownloadApi(ExportBaseApi):
    def get(self, request, workspace_id, job_id, *args, **kwargs):
        return ExportService.download(workspace_id=workspace_id, user=request.user, job_id=job_id)
