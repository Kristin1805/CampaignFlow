from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from campaignflow.core.apis import PrivateApi
from campaignflow.security.policies import require_optimizer_workspace
from campaignflow.optimizer.pagination import OptimizationHistoryPagination
from campaignflow.optimizer.selectors import OptimizerSelector
from campaignflow.optimizer.services import (
    OptimizationHistoryService, OptimizerService, apply_optimization_run,
    CampaignScheduleService, CampaignRiskAnalysisService,
)
from campaignflow.optimizer.serializers import (
    OptimizationApplyInputSerializer, OptimizationApplyOutputSerializer,
    OptimizationPreviewOutputSerializer, OptimizationHistoryFilterSerializer,
    OptimizationHistoryOutputSerializer, OptimizationDetailsOutputSerializer,
    CampaignScheduleFilterSerializer, CampaignScheduleOutputSerializer,
    CampaignCriticalPathOutputSerializer, CampaignRiskAnalysisOutputSerializer,
)


def get_workspace(request, workspace_id=None):
    return require_optimizer_workspace(request=request, explicit_workspace_id=workspace_id)


def validate_query(request, serializer_class):
    data = {}
    for key, values in request.query_params.lists():
        if len(values) != 1:
            raise ValidationError({key: "Duplicate query parameter."})

        data[key] = values[0]
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)

    return serializer.validated_data


class OptimizerBaseApi(PrivateApi):

    @staticmethod
    def get_workspace(request, workspace_id=None):
        return get_workspace(request, workspace_id)

    @staticmethod
    def validate_query(request, serializer_class):
        return validate_query(request, serializer_class)

    @staticmethod
    def validate_input(request, serializer_class):
        serializer = serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        return serializer.validated_data

    @staticmethod
    def serialize_response(instance, serializer_class, *, many=False):
        return Response(serializer_class(instance=instance, many=many).data)

    def paginate_response(self, *, request, queryset, pagination_class, serializer_class):
        paginator = pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)

        if page is None:
            return self.serialize_response(queryset, serializer_class, many=True)

        serializer = serializer_class(instance=page, many=True)

        return paginator.get_paginated_response(serializer.data)


class OptimizationPreviewApi(OptimizerBaseApi):

    def post(self, request, campaign_id, workspace_id=None):
        workspace = self.get_workspace(request, workspace_id)

        campaign = OptimizerSelector.get_campaign(
            workspace=workspace, campaign_id=campaign_id,
        )

        if campaign is None:
            raise NotFound("Campaign not found.")

        run, diff = OptimizerService.preview(campaign=campaign, user=request.user)

        data = {
            "run_id": run.id,
            "campaign_id": run.campaign_id,
            "campaign_revision": run.campaign_revision,
            "feasible": run.feasible,
            "makespan_hours": run.makespan_hours,
            "risk": run.risk,
            "duration_ms": run.duration_ms,
            "engine_version": run.engine_version,
            "output": run.output_json,
            "diff": diff,
        }

        return self.serialize_response(data, OptimizationPreviewOutputSerializer)


class OptimizationApplyApi(OptimizerBaseApi):
    DATETIME_FIELDS = frozenset({
        "planned_start", "planned_end", "latest_start_at",
        "due_at", "must_finish_by",
    })

    STRING_FIELDS = frozenset({
        "task_id", "assignee_id", "slack_hours",
    })

    @classmethod
    def serialize_edit_value(cls, *, field, value):
        if value is None:
            return None

        if field in cls.DATETIME_FIELDS:
            return value.isoformat()

        if field in cls.STRING_FIELDS:
            return str(value)

        return value

    @classmethod
    def serialize_edits(cls, edits):
        if edits is None:
            return None

        return [
            {
                field: cls.serialize_edit_value(field=field, value=value)
                for field, value in item.items()
            }
            for item in edits
        ]

    def post(self, request, run_id, workspace_id=None):
        workspace = self.get_workspace(request, workspace_id)
        validated_data = self.validate_input(request, OptimizationApplyInputSerializer)

        run = apply_optimization_run(
            run=run_id, user=request.user,
            edits=self.serialize_edits(validated_data.get("edits")),
            workspace=workspace,
        )

        return self.serialize_response(run, OptimizationApplyOutputSerializer)


class OptimizationHistoryApi(OptimizerBaseApi):

    def get(self, request, campaign_id, workspace_id=None):
        workspace = self.get_workspace(request, workspace_id)
        filters = self.validate_query(request, OptimizationHistoryFilterSerializer)

        queryset = OptimizationHistoryService.get_history(
            workspace=workspace, campaign_id=campaign_id,
            user=request.user, filters=filters,
        )

        return self.paginate_response(
            request=request, queryset=queryset,
            pagination_class=OptimizationHistoryPagination,
            serializer_class=OptimizationHistoryOutputSerializer,
        )


class OptimizationDetailsApi(OptimizerBaseApi):

    def get(self, request, run_id, workspace_id=None):
        run = OptimizationHistoryService.get_details(
            workspace=self.get_workspace(request, workspace_id),
            run_id=run_id, user=request.user,
        )

        return self.serialize_response(run, OptimizationDetailsOutputSerializer)


class CampaignScheduleApi(OptimizerBaseApi):

    def get(self, request, campaign_id, workspace_id=None):
        workspace = self.get_workspace(request, workspace_id)
        filters = self.validate_query(request, CampaignScheduleFilterSerializer)

        result = CampaignScheduleService.get_schedule(
            workspace=workspace, campaign_id=campaign_id,
            user=request.user, filters=filters,
        )

        return self.serialize_response(result, CampaignScheduleOutputSerializer)


class CampaignCriticalPathApi(OptimizerBaseApi):

    def get(self, request, campaign_id, workspace_id=None):
        result = CampaignScheduleService.get_critical_path(
            workspace=self.get_workspace(request, workspace_id),
            campaign_id=campaign_id, user=request.user,
        )

        return self.serialize_response(result, CampaignCriticalPathOutputSerializer)


class CampaignRiskAnalysisApi(OptimizerBaseApi):

    def get(self, request, campaign_id, workspace_id=None):
        result = CampaignRiskAnalysisService.get_risk_analysis(
            workspace=self.get_workspace(request, workspace_id),
            campaign_id=campaign_id, user=request.user,
        )

        return self.serialize_response(result, CampaignRiskAnalysisOutputSerializer)
