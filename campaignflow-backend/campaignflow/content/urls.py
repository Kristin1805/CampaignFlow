from django.urls import path

from campaignflow.content.apis import (
    ContentListApi, CampaignContentApi, ContentDetailsApi,
    ContentStatusApi, ContentStatusHistoryApi, ContentDuplicateApi,
    ContentPlatformListApi, ContentPlatformDetailsApi,
    ContentFormatListApi, ContentFormatDetailsApi,
    ContentCalendarApi, ContentCalendarSummaryApi,
    ContentCalendarUnscheduledApi, ContentCalendarConflictsApi,
    ContentRescheduleApi, ContentBulkRescheduleApi,
    PostingPlanListApi, PostingPlanSummaryApi, PostingPlanColumnsApi,
    PostingPlanPreferencesApi, PostingPlanBulkCreateApi,
    PostingPlanBulkUpdateApi, PostingPlanDuplicateApi,
    PostingPlanDetailsApi,
)


WORKSPACE_PREFIX = "workspaces/<uuid:workspace_id>/"
CAMPAIGN_PREFIX = WORKSPACE_PREFIX + "campaigns/<uuid:campaign_id>/"

CONTENT_PREFIX = WORKSPACE_PREFIX + "content/"
CONTENT_DETAIL_PREFIX = CONTENT_PREFIX + "<uuid:content_id>/"

CONTENT_PLATFORM_PREFIX = WORKSPACE_PREFIX + "content-platforms/"
CONTENT_FORMAT_PREFIX = WORKSPACE_PREFIX + "content-formats/"

CALENDAR_PREFIX = WORKSPACE_PREFIX + "content-calendar/"

POSTING_PLAN_PREFIX = WORKSPACE_PREFIX + "posting-plan/"
POSTING_PLAN_DETAIL_PREFIX = POSTING_PLAN_PREFIX + "<uuid:content_id>/"


urlpatterns = [
    # Content management
    path(CONTENT_PREFIX, ContentListApi.as_view(), name="content-list"),
    path(CAMPAIGN_PREFIX + "content/", CampaignContentApi.as_view(), name="campaign-content"),
    path(CONTENT_DETAIL_PREFIX, ContentDetailsApi.as_view(), name="content-details"),
    path(CONTENT_DETAIL_PREFIX + "status/", ContentStatusApi.as_view(), name="content-status"),
    path(CONTENT_DETAIL_PREFIX + "status-history/", ContentStatusHistoryApi.as_view(), name="content-status-history"),
    path(CONTENT_DETAIL_PREFIX + "duplicate/", ContentDuplicateApi.as_view(), name="content-duplicate"),

    # Content platforms
    path(CONTENT_PLATFORM_PREFIX, ContentPlatformListApi.as_view(), name="content-platform-list"),
    path(CONTENT_PLATFORM_PREFIX + "<uuid:definition_id>/", ContentPlatformDetailsApi.as_view(), name="content-platform-details"),

    # Content formats
    path(CONTENT_FORMAT_PREFIX, ContentFormatListApi.as_view(), name="content-format-list"),
    path(CONTENT_FORMAT_PREFIX + "<uuid:definition_id>/", ContentFormatDetailsApi.as_view(), name="content-format-details"),

    # Content calendar
    path(CALENDAR_PREFIX, ContentCalendarApi.as_view(), name="content-calendar"),
    path(CAMPAIGN_PREFIX + "content-calendar/", ContentCalendarApi.as_view(), name="campaign-content-calendar"),
    path(CALENDAR_PREFIX + "summary/", ContentCalendarSummaryApi.as_view(), name="content-calendar-summary"),
    path(CALENDAR_PREFIX + "unscheduled/", ContentCalendarUnscheduledApi.as_view(), name="content-calendar-unscheduled"),
    path(CALENDAR_PREFIX + "conflicts/", ContentCalendarConflictsApi.as_view(), name="content-calendar-conflicts"),
    path(CALENDAR_PREFIX + "bulk-reschedule/", ContentBulkRescheduleApi.as_view(), name="content-bulk-reschedule"),
    path(CONTENT_DETAIL_PREFIX + "reschedule/", ContentRescheduleApi.as_view(), name="content-reschedule"),

    # Posting plan
    path(POSTING_PLAN_PREFIX, PostingPlanListApi.as_view(), name="posting-plan"),
    path(CAMPAIGN_PREFIX + "posting-plan/", PostingPlanListApi.as_view(), name="campaign-posting-plan"),
    path(POSTING_PLAN_PREFIX + "summary/", PostingPlanSummaryApi.as_view(), name="posting-plan-summary"),
    path(POSTING_PLAN_PREFIX + "columns/", PostingPlanColumnsApi.as_view(), name="posting-plan-columns"),
    path(POSTING_PLAN_PREFIX + "preferences/", PostingPlanPreferencesApi.as_view(), name="posting-plan-preferences"),
    path(POSTING_PLAN_PREFIX + "bulk-create/", PostingPlanBulkCreateApi.as_view(), name="posting-plan-bulk-create"),
    path(POSTING_PLAN_PREFIX + "bulk-update/", PostingPlanBulkUpdateApi.as_view(), name="posting-plan-bulk-update"),
    path(POSTING_PLAN_DETAIL_PREFIX + "duplicate/", PostingPlanDuplicateApi.as_view(), name="posting-plan-duplicate"),
    path(POSTING_PLAN_DETAIL_PREFIX, PostingPlanDetailsApi.as_view(), name="posting-plan-details"),
]