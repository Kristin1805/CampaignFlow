from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from campaignflow.optimizer.pagination import OptimizationHistoryPagination
from campaignflow.optimizer.selectors import OptimizerSelector
from campaignflow.optimizer.services import OptimizationHistoryService, OptimizerService, apply_optimization_run, CampaignScheduleService, CampaignRiskAnalysisService
from campaignflow.optimizer.serializers import (
    OptimizationApplyInputSerializer, OptimizationApplyOutputSerializer, OptimizationPreviewOutputSerializer,
    OptimizationHistoryFilterSerializer, OptimizationHistoryOutputSerializer, OptimizationDetailsOutputSerializer,
    CampaignScheduleFilterSerializer, CampaignScheduleOutputSerializer, CampaignCriticalPathOutputSerializer, CampaignRiskAnalysisOutputSerializer,
)

def get_workspace(request):
    workspace = getattr(request, 'workspace', None)
    if workspace is None:
        raise ValidationError({'workspace': 'Workspace context is required.'})
    return workspace

def validate_query(request, serializer_class):
    data = {}
    for key, values in request.query_params.lists():
        if len(values) != 1: raise ValidationError({key: 'Duplicate query parameter.'})
        data[key] = values[0]
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data

class OptimizationPreviewApi(APIView):
    permission_classes = [IsAuthenticated]
    def post(self, request, campaign_id):
        campaign = OptimizerSelector.get_campaign(workspace=get_workspace(request), campaign_id=campaign_id)
        if campaign is None: raise NotFound('Campaign not found.')
        run, diff = OptimizerService.preview(campaign=campaign, user=request.user)
        data = {'run_id': run.id, 'campaign_id': run.campaign_id, 'campaign_revision': run.campaign_revision, 'feasible': run.feasible, 'makespan_hours': run.makespan_hours, 'risk': run.risk, 'duration_ms': run.duration_ms, 'engine_version': run.engine_version, 'output': run.output_json, 'diff': diff}
        return Response(OptimizationPreviewOutputSerializer(instance=data).data)

class OptimizationApplyApi(APIView):
    permission_classes = [IsAuthenticated]
    DATETIME_FIELDS = {'planned_start','planned_end','latest_start_at','due_at','must_finish_by'}
    STRING_FIELDS = {'task_id','assignee_id','slack_hours'}
    @classmethod
    def serialize_edits(cls, edits):
        if edits is None: return None
        return [{k: (None if v is None else v.isoformat() if k in cls.DATETIME_FIELDS else str(v) if k in cls.STRING_FIELDS else v) for k,v in item.items()} for item in edits]
    def post(self, request, run_id):
        workspace = get_workspace(request)
        serializer = OptimizationApplyInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = apply_optimization_run(run=run_id, user=request.user, edits=self.serialize_edits(serializer.validated_data.get('edits')), workspace=workspace)
        return Response(OptimizationApplyOutputSerializer(instance=run).data)

class OptimizationHistoryApi(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, campaign_id):
        workspace = get_workspace(request)
        filters = validate_query(request, OptimizationHistoryFilterSerializer)
        qs = OptimizationHistoryService.get_history(workspace=workspace, campaign_id=campaign_id, user=request.user, filters=filters)
        paginator = OptimizationHistoryPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        return paginator.get_paginated_response(OptimizationHistoryOutputSerializer(instance=page, many=True).data)

class OptimizationDetailsApi(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, run_id):
        run = OptimizationHistoryService.get_details(workspace=get_workspace(request), run_id=run_id, user=request.user)
        return Response(OptimizationDetailsOutputSerializer(instance=run).data)

class CampaignScheduleApi(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, campaign_id):
        workspace = get_workspace(request)
        result = CampaignScheduleService.get_schedule(workspace=workspace, campaign_id=campaign_id, user=request.user, filters=validate_query(request, CampaignScheduleFilterSerializer))
        return Response(CampaignScheduleOutputSerializer(instance=result).data)

class CampaignCriticalPathApi(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, campaign_id):
        result = CampaignScheduleService.get_critical_path(workspace=get_workspace(request), campaign_id=campaign_id, user=request.user)
        return Response(CampaignCriticalPathOutputSerializer(instance=result).data)

class CampaignRiskAnalysisApi(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request, campaign_id):
        result = CampaignRiskAnalysisService.get_risk_analysis(workspace=get_workspace(request), campaign_id=campaign_id, user=request.user)
        return Response(CampaignRiskAnalysisOutputSerializer(instance=result).data)
