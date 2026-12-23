from collections.abc import Mapping
from datetime import date

from rest_framework import serializers as s

from campaignflow.campaigns.models import Campaign
from campaignflow.tasks.enums import TaskStatus, TaskPriority
from campaignflow.content.enums import ContentStatus
from campaignflow.documents.enums import DocumentStatus
from campaignflow.approvals.enums import ApprovalTargetType, ApprovalStageType
from campaignflow.analytics.serializers import PerformanceSummarySerializer
from .constants import MAX_REPORT_DAYS, MAX_WORKLOAD_DAYS, DEFAULT_UPCOMING_DAYS, MAX_UPCOMING_DAYS, MAX_PAGE_SIZE
from .enums import DashboardGrouping, TaskBucket, ContentBucket


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class ScopeSerializer(StrictSerializer):
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)


class DateScopeSerializer(ScopeSerializer):
    date_from = s.DateField(required=False)
    date_to = s.DateField(required=False)
    grouping = s.ChoiceField(choices=DashboardGrouping.choices, default=DashboardGrouping.DAY)

    def validate(self, attrs):
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if (start is None) != (end is None):
            raise s.ValidationError("Provide both date_from and date_to or omit both.")
        if start is not None and (start < date(1900, 1, 1) or end > date(9998, 12, 31) or end < start or (end - start).days + 1 > MAX_REPORT_DAYS):
            raise s.ValidationError({"date_to": f"Select a valid date range of up to {MAX_REPORT_DAYS} days."})
        return attrs


class OverviewQuerySerializer(DateScopeSerializer):
    upcoming_days = s.IntegerField(min_value=1, max_value=MAX_UPCOMING_DAYS, default=DEFAULT_UPCOMING_DAYS)


class PageScopeSerializer(ScopeSerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)


class CampaignListQuerySerializer(PageScopeSerializer):
    status = s.ChoiceField(choices=Campaign.Status.choices, required=False)
    search = s.CharField(max_length=255, required=False, allow_blank=True)


class TaskSummaryQuerySerializer(OverviewQuerySerializer):
    member_id = s.UUIDField(required=False)
    status = s.ChoiceField(choices=TaskStatus.choices, required=False)
    priority = s.ChoiceField(choices=TaskPriority.choices, required=False)


class TaskListQuerySerializer(TaskSummaryQuerySerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)
    bucket = s.ChoiceField(choices=TaskBucket.choices, default=TaskBucket.ALL)
    date_basis = s.ChoiceField(choices=("due_at", "planned_start", "created_at"), required=False)


class ContentSummaryQuerySerializer(OverviewQuerySerializer):
    member_id = s.UUIDField(required=False)
    status = s.ChoiceField(choices=ContentStatus.choices, required=False)
    platform_id = s.UUIDField(required=False)
    format_id = s.UUIDField(required=False)


class ContentListQuerySerializer(ContentSummaryQuerySerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)
    bucket = s.ChoiceField(choices=ContentBucket.choices, default=ContentBucket.ALL)
    date_basis = s.ChoiceField(choices=("publication_at", "published_at", "created_at"), required=False)


class DocumentSummaryQuerySerializer(DateScopeSerializer):
    member_id = s.UUIDField(required=False)
    status = s.ChoiceField(choices=DocumentStatus.choices, required=False)


class DocumentListQuerySerializer(DocumentSummaryQuerySerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)
    recent_only = s.BooleanField(default=False)


class QueueQuerySerializer(PageScopeSerializer):
    member_id = s.UUIDField(required=False)
    target_type = s.ChoiceField(choices=ApprovalTargetType.choices, required=False)
    stage_type = s.ChoiceField(choices=ApprovalStageType.choices, required=False)


class TaskQueueQuerySerializer(PageScopeSerializer):
    member_id = s.UUIDField(required=False)


class WorkloadQuerySerializer(DateScopeSerializer):
    member_id = s.UUIDField(required=False)
    skill = s.SlugField(required=False, max_length=100)
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if start and (end - start).days + 1 > MAX_WORKLOAD_DAYS:
            raise s.ValidationError({"date_to": f"Workload range cannot exceed {MAX_WORKLOAD_DAYS} days."})
        return attrs


class ActivityQuerySerializer(DateScopeSerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)


class PerformanceQuerySerializer(PerformanceSummarySerializer):
    # The analytics serializer already validates grain/dimension combinations.
    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs.get("date_from") and (attrs["date_from"] < date(1900, 1, 1) or attrs["date_to"] > date(9998, 12, 31)):
            raise s.ValidationError("Unsupported date range.")
        if "page" in attrs or "page_size" in attrs:
            raise s.ValidationError("Performance summaries are not paginated.")
        return attrs


class WorkloadSummaryQuerySerializer(WorkloadQuerySerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        if "page" in attrs or "page_size" in attrs:
            raise s.ValidationError("Workload summary is not paginated.")
        return attrs
