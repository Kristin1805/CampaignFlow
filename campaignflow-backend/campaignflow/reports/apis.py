from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from campaignflow.core.apis import PrivateApi
from .constants import PAGE_SIZE, MAX_PAGE_SIZE
from .enums import ReportStatus
from .permissions import ReportPermission as P
from .selectors import ReportSelector as S
from .services import ReportTemplateService, ReportScheduleService, ReportRunService, one
from .serializers import (
    TemplateCreateSerializer, TemplateUpdateSerializer, TemplateOutputSerializer, TemplateQuerySerializer,
    ScheduleCreateSerializer, ScheduleFieldsSerializer, ScheduleOutputSerializer, ScheduleQuerySerializer,
    GenerateInputSerializer, RunOutputSerializer, InternalRunOutputSerializer, RunQuerySerializer,
    RecipientInputSerializer, AttemptOutputSerializer, PaginationQuerySerializer, EmptySerializer,
)
from .models import ReportSnapshot
from .storage import serve
from .utils import fingerprint


class ReportPagination(PageNumberPagination):
    page_size = PAGE_SIZE
    page_size_query_param = "page_size"
    max_page_size = MAX_PAGE_SIZE


class ReportBaseApi(PrivateApi):
    @staticmethod
    def membership(request, workspace_id, management=False):
        return P.membership(workspace_id=workspace_id, user=request.user, management=management)

    @staticmethod
    def query(request, serializer_class):
        values = {}
        for key, items in request.query_params.lists():
            if len(items) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            values[key] = items[0]
        serializer = serializer_class(data=values)
        serializer.is_valid(raise_exception=True)
        return {key: value for key, value in serializer.validated_data.items() if key not in ("page", "page_size")}

    @staticmethod
    def data(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def page(self, request, queryset, serializer_class):
        paginator = ReportPagination()
        result = paginator.paginate_queryset(queryset, request, view=self)
        response = paginator.get_paginated_response(serializer_class(result, many=True).data)
        response["Cache-Control"] = "private, no-store"
        return response

    @staticmethod
    def run_serializer(membership):
        return InternalRunOutputSerializer if membership.role in P.MANAGEMENT else RunOutputSerializer

    @staticmethod
    def run(membership, run_id):
        return one(S.visible_runs(membership).defer("config"), pk=run_id)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response


class ReportTemplateListCreateApi(ReportBaseApi):
    def get(self, request, workspace_id):
        self.membership(request, workspace_id, management=True)
        filters = self.query(request, TemplateQuerySerializer)
        return self.page(request, S.templates(workspace_id).filter(**filters).order_by("name", "pk"), TemplateOutputSerializer)

    def post(self, request, workspace_id):
        self.membership(request, workspace_id, management=True)
        template = ReportTemplateService.create(workspace_id=workspace_id, user=request.user, data=self.data(request, TemplateCreateSerializer))
        return Response(TemplateOutputSerializer(template).data, status=status.HTTP_201_CREATED)


class ReportTemplateDetailApi(ReportBaseApi):
    def get(self, request, workspace_id, template_id):
        self.membership(request, workspace_id, management=True)
        return Response(TemplateOutputSerializer(one(S.templates(workspace_id), pk=template_id)).data)

    def patch(self, request, workspace_id, template_id):
        self.membership(request, workspace_id, management=True)
        template = ReportTemplateService.update(workspace_id=workspace_id, user=request.user, template_id=template_id, data=self.data(request, TemplateUpdateSerializer))
        return Response(TemplateOutputSerializer(template).data)


class ReportScheduleListCreateApi(ReportBaseApi):
    def get(self, request, workspace_id):
        self.membership(request, workspace_id, management=True)
        return self.page(request, S.schedules(workspace_id).filter(**self.query(request, ScheduleQuerySerializer)).order_by("name", "pk"), ScheduleOutputSerializer)

    def post(self, request, workspace_id):
        self.membership(request, workspace_id, management=True)
        schedule = ReportScheduleService.create(workspace_id=workspace_id, user=request.user, data=self.data(request, ScheduleCreateSerializer))
        return Response(ScheduleOutputSerializer(schedule).data, status=status.HTTP_201_CREATED)


class ReportScheduleDetailApi(ReportBaseApi):
    @staticmethod
    def output(schedule):
        return {**ScheduleOutputSerializer(schedule).data, "recipient_ids": list(schedule.recipients.order_by("member_id").values_list("member_id", flat=True))}

    def get(self, request, workspace_id, schedule_id):
        self.membership(request, workspace_id, management=True)
        return Response(self.output(one(S.schedules(workspace_id), pk=schedule_id)))

    def patch(self, request, workspace_id, schedule_id):
        self.membership(request, workspace_id, management=True)
        schedule = ReportScheduleService.update(workspace_id=workspace_id, user=request.user, schedule_id=schedule_id, data=self.data(request, ScheduleFieldsSerializer))
        return Response(self.output(schedule))


class ReportRunListCreateApi(ReportBaseApi):
    def get(self, request, workspace_id):
        member = self.membership(request, workspace_id)
        return self.page(request, S.visible_runs(member).defer("config").filter(**self.query(request, RunQuerySerializer)).order_by("-created_at", "-pk"), self.run_serializer(member))

    def post(self, request, workspace_id):
        self.membership(request, workspace_id, management=True)
        run, created = ReportRunService.enqueue(workspace_id=workspace_id, user=request.user, data=self.data(request, GenerateInputSerializer))
        return Response(InternalRunOutputSerializer(run).data, status=status.HTTP_202_ACCEPTED if created else status.HTTP_200_OK)


class ReportRunDetailApi(ReportBaseApi):
    def get(self, request, workspace_id, run_id):
        member = self.membership(request, workspace_id)
        return Response(self.run_serializer(member)(self.run(member, run_id)).data)


class ReportPreviewApi(ReportBaseApi):
    def get(self, request, workspace_id, run_id):
        member = self.membership(request, workspace_id)
        run = self.run(member, run_id)
        if run.status not in (ReportStatus.READY, ReportStatus.EXPIRED):
            raise NotFound("Report preview is not available.")
        snapshot = one(ReportSnapshot.objects.all(), run_id=run.pk)
        if fingerprint(snapshot.payload) != snapshot.sha256:
            raise NotFound("Report preview is not available.")
        return Response({"sha256": snapshot.sha256, "schema_version": snapshot.schema_version, "snapshot": {k: v for k,v in snapshot.payload.items() if k != "logo_png"}})


class ReportDownloadApi(ReportBaseApi):
    def get(self, request, workspace_id, run_id):
        member = self.membership(request, workspace_id)
        return serve(self.run(member, run_id))


class ReportCancelApi(ReportBaseApi):
    def post(self, request, workspace_id, run_id):
        self.membership(request, workspace_id, management=True)
        self.data(request, EmptySerializer)
        result = ReportRunService.cancel(workspace_id=workspace_id, user=request.user, run_id=run_id)
        return Response(InternalRunOutputSerializer(result).data)


class ReportRetryApi(ReportBaseApi):
    def post(self, request, workspace_id, run_id):
        self.membership(request, workspace_id, management=True)
        self.data(request, EmptySerializer)
        result = ReportRunService.retry(workspace_id=workspace_id, user=request.user, run_id=run_id)
        return Response(InternalRunOutputSerializer(result).data, status=status.HTTP_202_ACCEPTED)


class ReportRecipientsApi(ReportBaseApi):
    @staticmethod
    def output(run):
        return {"recipient_ids": list(run.recipients.order_by("member_id").values_list("member_id", flat=True))}

    def get(self, request, workspace_id, run_id):
        member = self.membership(request, workspace_id, management=True)
        return Response(self.output(self.run(member, run_id)))

    def put(self, request, workspace_id, run_id):
        self.membership(request, workspace_id, management=True)
        result = ReportRunService.replace_recipients(workspace_id=workspace_id, user=request.user, run_id=run_id, **self.data(request, RecipientInputSerializer))
        return Response(self.output(result))


class ReportAttemptsApi(ReportBaseApi):
    def get(self, request, workspace_id, run_id):
        member = self.membership(request, workspace_id, management=True)
        self.query(request, PaginationQuerySerializer)
        run = self.run(member, run_id)
        return self.page(request, run.attempt_history.order_by("-number"), AttemptOutputSerializer)
