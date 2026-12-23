from django.db import transaction
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.exceptions import ValidationError, NotFound
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from . import serializers as ser
from .enums import ImportStatus
from .pagination import ImportPagination
from .permissions import ImportPermission
from .reports import error_report
from .selectors import ImportSelector as S
from .services import ImportService


class ImportBaseApi(PrivateApi):
    @staticmethod
    def authorize(request, workspace_id):
        return ImportPermission.management(workspace_id=workspace_id, user=request.user)

    def job(self, request, workspace_id, job_id):
        self.authorize(request, workspace_id)
        return S.job(workspace_id, job_id)

    @staticmethod
    def validate(serializer_class, data):
        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return dict(serializer.validated_data)

    def query(self, request, serializer_class):
        data = {}
        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            data[key] = values[0]
        filters = self.validate(serializer_class, data)
        filters.pop("page", None)
        filters.pop("page_size", None)
        return filters

    def paginate(self, request, queryset, serializer):
        paginator = ImportPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(serializer(page, many=True).data)

    @staticmethod
    def job_response(job, response_status=status.HTTP_200_OK):
        return Response(ser.ImportJobOutputSerializer(job).data, status=response_status)

    @staticmethod
    def check_revision(job, revision):
        if revision is not None and not 1 <= revision <= job.preview_revision:
            raise NotFound("Preview revision not found.")


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class ImportListCreateApi(ImportBaseApi):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, workspace_id):
        self.authorize(request, workspace_id)
        data = self.query(request, ser.JobListQuerySerializer)
        return self.paginate(request, S.jobs(workspace_id).filter(**data), ser.ImportJobOutputSerializer)

    def post(self, request, workspace_id):
        self.authorize(request, workspace_id)
        files = request.FILES.getlist("file")
        if len(files) != 1 or len(request.data.getlist("file")) != 1:
            raise ValidationError({"file": "Upload exactly one file."})
        data = {}
        for key, values in request.data.lists():
            if key == "file":
                continue
            if len(values) != 1:
                raise ValidationError({key: "Duplicate field."})
            data[key] = values[0]
        data = self.validate(ser.ImportCreateSerializer, data)
        job = ImportService.upload(workspace_id=workspace_id, user=request.user, file=files[0], **data)
        return self.job_response(job, status.HTTP_201_CREATED)


class ImportDetailApi(ImportBaseApi):
    def get(self, request, workspace_id, job_id):
        return self.job_response(self.job(request, workspace_id, job_id))


class ImportInspectApi(ImportBaseApi):
    def post(self, request, workspace_id, job_id):
        self.authorize(request, workspace_id)
        config = self.validate(ser.SheetInputSerializer, request.data)
        return Response(ImportService.inspect(workspace_id=workspace_id, user=request.user, job_id=job_id, config=config))


class ImportValidateApi(ImportBaseApi):
    def post(self, request, workspace_id, job_id):
        self.authorize(request, workspace_id)
        config = self.validate(ser.ImportValidateSerializer, request.data)
        revision = config.pop("expected_revision")
        job = ImportService.validate(workspace_id=workspace_id, user=request.user, job_id=job_id,
                                     expected_revision=revision, config=config)
        return self.job_response(job)


class ImportRowsApi(ImportBaseApi):
    def get(self, request, workspace_id, job_id):
        job = self.job(request, workspace_id, job_id)
        filters = self.query(request, ser.RowListQuerySerializer)
        revision = filters.pop("revision", None)
        self.check_revision(job, revision)
        return self.paginate(request, S.rows(job, revision=revision).filter(**filters), ser.ImportRowOutputSerializer)


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class ImportExecuteApi(ImportBaseApi):
    def post(self, request, workspace_id, job_id):
        self.authorize(request, workspace_id)
        data = self.validate(ser.ExecuteInputSerializer, request.data)
        job = ImportService.schedule(workspace_id=workspace_id, user=request.user, job_id=job_id, **data)
        response_status = status.HTTP_202_ACCEPTED if job.status == ImportStatus.QUEUED else status.HTTP_200_OK
        return self.job_response(job, response_status)


class ImportCancelApi(ImportBaseApi):
    def post(self, request, workspace_id, job_id):
        self.authorize(request, workspace_id)
        data = self.validate(ser.CancelInputSerializer, request.data)
        return self.job_response(ImportService.cancel(workspace_id=workspace_id, user=request.user, job_id=job_id, **data))


class ImportErrorReportApi(ImportBaseApi):
    def get(self, request, workspace_id, job_id):
        job = self.job(request, workspace_id, job_id)
        revision = self.query(request, ser.ReportQuerySerializer).get("revision")
        self.check_revision(job, revision)
        return error_report(job, revision)
