# Proposed routes: retain your existing URL patterns if they differ.
from django.urls import path

from campaignflow.optimizer.apis import (
    OptimizationPreviewApi, OptimizationApplyApi,
    OptimizationHistoryApi, OptimizationDetailsApi,
    CampaignScheduleApi, CampaignCriticalPathApi,
    CampaignRiskAnalysisApi,
)


CAMPAIGN_PREFIX = "campaigns/<uuid:campaign_id>/"
CAMPAIGN_OPTIMIZATION_PREFIX = f"{CAMPAIGN_PREFIX}optimization/"
OPTIMIZATION_RUN_PREFIX = "optimization/<uuid:run_id>/"


urlpatterns = [
    # Optimization
    path(f"{CAMPAIGN_OPTIMIZATION_PREFIX}preview/", OptimizationPreviewApi.as_view(), name="optimization-preview"),
    path(f"{CAMPAIGN_OPTIMIZATION_PREFIX}history/", OptimizationHistoryApi.as_view(), name="optimization-history"),
    path(f"{OPTIMIZATION_RUN_PREFIX}apply/", OptimizationApplyApi.as_view(), name="optimization-apply"),
    path(OPTIMIZATION_RUN_PREFIX, OptimizationDetailsApi.as_view(), name="optimization-details"),

    # Campaign planning
    path(f"{CAMPAIGN_PREFIX}schedule/", CampaignScheduleApi.as_view(), name="campaign-schedule"),
    path(f"{CAMPAIGN_PREFIX}critical-path/", CampaignCriticalPathApi.as_view(), name="campaign-critical-path"),
    path(f"{CAMPAIGN_PREFIX}risk/", CampaignRiskAnalysisApi.as_view(), name="campaign-risk-analysis"),
]
