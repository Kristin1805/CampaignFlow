# Proposed routes: retain your existing URL patterns if they differ.
from django.urls import path
from campaignflow.optimizer.apis import (OptimizationPreviewApi, OptimizationApplyApi, OptimizationHistoryApi, OptimizationDetailsApi, CampaignScheduleApi, CampaignCriticalPathApi, CampaignRiskAnalysisApi)

urlpatterns = [
    path('campaigns/<uuid:campaign_id>/optimization/preview/', OptimizationPreviewApi.as_view(), name='optimization-preview'),
    path('optimization/<uuid:run_id>/apply/', OptimizationApplyApi.as_view(), name='optimization-apply'),
    path('campaigns/<uuid:campaign_id>/optimization/history/', OptimizationHistoryApi.as_view(), name='optimization-history'),
    path('optimization/<uuid:run_id>/', OptimizationDetailsApi.as_view(), name='optimization-details'),
    path('campaigns/<uuid:campaign_id>/schedule/', CampaignScheduleApi.as_view(), name='campaign-schedule'),
    path('campaigns/<uuid:campaign_id>/critical-path/', CampaignCriticalPathApi.as_view(), name='campaign-critical-path'),
    path('campaigns/<uuid:campaign_id>/risk/', CampaignRiskAnalysisApi.as_view(), name='campaign-risk-analysis'),
]
