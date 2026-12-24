from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q, F, Count, Exists, OuterRef, Subquery
from django.db.models.functions import Substr
from django.utils import timezone

from campaignflow.campaigns.models import Campaign
from campaignflow.content.calendar import CalendarPeriod
from campaignflow.content.constants import (
    CALENDAR_TERMINAL_STATUSES, POSTING_PLAN_ORDERING_FIELDS,
    POSTING_PLAN_SEARCH_FIELDS, POSTING_PLAN_DEFAULT_ORDERING,
)
from campaignflow.content.enums import ContentStatus, PostingPlanView
from campaignflow.content.models import (
    ContentItem, ContentPlatform, ContentFormat,
    ContentStatusHistory, PostingPlanPreference,
)
from campaignflow.core.performance.batches import batches
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.models import Task


class ContentSelector:
    ORDERING_FIELDS = {
        "publication_at", "-publication_at",
        "created_at", "-created_at",
        "updated_at", "-updated_at",
        "title", "-title",
        "status", "-status",
    }

    @staticmethod
    def get_campaign(*, workspace, campaign_id):
        return Campaign.objects.filter(
            id=campaign_id, workspace=workspace, is_archived=False,
        ).filter(
            Q(client__isnull=True) | Q(client__workspace=workspace, client__is_archived=False),
        ).select_related("workspace", "client").first()

    @staticmethod
    def get_scoped_queryset(*, workspace):
        return ContentItem.objects.filter(
            campaign__workspace=workspace, campaign__is_archived=False,
            platform__workspace=workspace, content_format__workspace=workspace,
        ).filter(
            Q(campaign__client__isnull=True)
            | Q(campaign__client__workspace=workspace, campaign__client__is_archived=False),
        )

    @classmethod
    def get_base_queryset(cls, *, workspace):
        return cls.get_scoped_queryset(workspace=workspace).select_related(
            "campaign", "campaign__workspace", "campaign__client", "platform", "content_format",
            "assignee", "assignee__user", "created_by", "updated_by",
        )

    @staticmethod
    def get_campaigns_by_ids(*, workspace, campaign_ids):
        result = {}
        queryset = Campaign.objects.filter(workspace=workspace, is_archived=False).select_related("workspace")

        for batch in batches(campaign_ids):
            result.update(queryset.in_bulk(batch))

        return result

    @staticmethod
    def get_assignable_members_by_ids(*, workspace, member_ids):
        result = {}
        queryset = WorkspaceMember.objects.filter(workspace=workspace, user__is_active=True,
                                                  role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER,
                                                            WorkspaceMember.Role.MEMBER)).select_related("user")

        for batch in batches(member_ids):
            result.update(queryset.in_bulk(batch))

        return result

    @staticmethod
    def get_related_tasks_by_ids(*, workspace, task_ids):
        result = {}
        queryset = Task.objects.filter(campaign__workspace=workspace, campaign__is_archived=False)

        for batch in batches(task_ids):
            result.update(queryset.in_bulk(batch))

        return result

    @classmethod
    def get_reference_content_items(cls, *, workspace, content_ids, fields=None):
        queryset = cls.get_scoped_queryset(workspace=workspace).filter(
            id__in=content_ids,
            is_archived=False,
        ).order_by("id")
        return queryset.only("id", *fields) if fields is not None else queryset

    @classmethod
    def get_by_id(cls, *, workspace, content_id, include_archived=False):
        queryset = cls.get_base_queryset(workspace=workspace).filter(id=content_id)

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        return cls.with_approval_summary(workspace=workspace, queryset=queryset).first()

    @staticmethod
    def apply_search(*, queryset, search):
        if not search:
            return queryset

        condition = Q()
        for field in POSTING_PLAN_SEARCH_FIELDS:
            condition |= Q(**{f"{field}__icontains": search})
        return queryset.filter(condition)

    @classmethod
    def get_content(cls, *, workspace, filters=None):
        filters = filters or {}

        queryset = cls.get_base_queryset(workspace=workspace).filter(
            is_archived=filters.get("is_archived", False),
        )

        filter_fields = {
            "campaign_id": "campaign_id",
            "platform_id": "platform_id",
            "content_format_id": "content_format_id",
            "assignee_id": "assignee_id",
            "status": "status",
            "created_by": "created_by_id",
        }

        for key, field in filter_fields.items():
            if filters.get(key) is not None:
                queryset = queryset.filter(**{field: filters[key]})

        queryset = cls.apply_search(queryset=queryset, search=filters.get("search"))
        queryset = cls.with_approval_summary(workspace=workspace, queryset=queryset)
        tz = ZoneInfo(workspace.timezone)

        if filters.get("date_from"):
            date_from = datetime.combine(filters["date_from"], time.min, tzinfo=tz)
            queryset = queryset.filter(publication_at__gte=date_from)

        if filters.get("date_to"):
            if filters["date_to"] == date.max:
                queryset = queryset.filter(publication_at__isnull=False)
            else:
                date_to = datetime.combine(
                    filters["date_to"] + timedelta(days=1), time.min, tzinfo=tz,
                )
                queryset = queryset.filter(publication_at__lt=date_to)

        ordering = filters.get("ordering", "-created_at")

        if ordering not in cls.ORDERING_FIELDS:
            ordering = "-created_at"

        if ordering == "publication_at":
            return queryset.order_by(F("publication_at").asc(nulls_last=True), "id")

        if ordering == "-publication_at":
            return queryset.order_by(F("publication_at").desc(nulls_last=True), "id")

        return queryset.order_by(ordering, "-id" if ordering.startswith("-") else "id")

    @staticmethod
    def get_status_history(*, content_item):
        return ContentStatusHistory.objects.filter(
            content_item=content_item,
        ).select_related("changed_by").order_by("-created_at", "-id")

    @staticmethod
    def get_assignable_member(*, workspace, member_id):
        return WorkspaceMember.objects.filter(
            id=member_id, workspace=workspace, user__is_active=True,
        ).filter(role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER)).select_related("user").first()

    @staticmethod
    def get_related_task(*, campaign, task_id):
        return Task.objects.filter(id=task_id, campaign=campaign).first()

    @classmethod
    def get_locked_content(cls, *, workspace, content_id, include_archived=False):
        queryset = cls.get_base_queryset(workspace=workspace).select_for_update(
            of=("self",),
        ).filter(id=content_id)

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        return queryset.first()


    @classmethod
    def get_approval_queryset(cls, *, workspace, include_archived=False):
        if not include_archived:
            return cls.get_base_queryset(workspace=workspace).filter(is_archived=False)
        return ContentItem.objects.filter(
            campaign__workspace=workspace, platform__workspace=workspace,
            content_format__workspace=workspace,
        ).filter(
            Q(campaign__client__isnull=True) | Q(campaign__client__workspace=workspace),
        ).select_related("campaign", "campaign__client", "platform", "content_format")

    @classmethod
    def get_for_approval(cls, *, workspace, content_id, include_archived=False):
        return cls.get_approval_queryset(
            workspace=workspace, include_archived=include_archived,
        ).filter(id=content_id).first()

    @classmethod
    def get_for_approval_update(cls, *, workspace, content_id, include_archived=False):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval target locking requires an active transaction.")
        return cls.get_approval_queryset(
            workspace=workspace, include_archived=include_archived,
        ).select_for_update(of=("self",)).filter(id=content_id).first()

    @staticmethod
    def get_active_approval(*, workspace, content_id, for_update=False):
        from campaignflow.approvals.enums import ApprovalTargetType
        from campaignflow.approvals.selectors import ApprovalRequestSelector

        return ApprovalRequestSelector.get_active_for_target(workspace_id=workspace.id, target_type=ApprovalTargetType.CONTENT, target_id=content_id, for_update=for_update)

    @staticmethod
    def get_latest_approval(*, workspace, content_id):
        from campaignflow.approvals.enums import ApprovalTargetType
        from campaignflow.approvals.selectors import ApprovalRequestSelector

        return ApprovalRequestSelector.get_latest_for_target(workspace_id=workspace.id, target_type=ApprovalTargetType.CONTENT, target_id=content_id)

    @staticmethod
    def get_latest_approved_request(*, workspace, content_id):
        from campaignflow.approvals.enums import ApprovalTargetType
        from campaignflow.approvals.selectors import ApprovalRequestSelector

        return ApprovalRequestSelector.get_latest_approved_for_target(workspace_id=workspace.id, target_type=ApprovalTargetType.CONTENT, target_id=content_id)

    @staticmethod
    def with_approval_summary(*, workspace, queryset):
        from campaignflow.approvals.enums import ApprovalTargetType, ApprovalRequestStatus
        from campaignflow.approvals.selectors import ApprovalRequestSelector

        requests = ApprovalRequestSelector.get_scoped_queryset(workspace_id=workspace.id, include_archived=True).filter(
            target_type=ApprovalTargetType.CONTENT, content_item_id=OuterRef("pk"),
        ).order_by("-created_at", "-id")
        active = requests.filter(status__in=(ApprovalRequestStatus.PENDING, ApprovalRequestStatus.IN_PROGRESS))
        return queryset.filter(campaign__workspace=workspace).annotate(
            has_active_approval=Exists(active),
            latest_approval_id=Subquery(requests.values("id")[:1]),
            latest_approval_status=Subquery(requests.values("status")[:1]),
            latest_approval_revision=Subquery(requests.values("content_revision")[:1]),
        )


class ContentPlatformSelector:

    @staticmethod
    def get_by_ids(*, workspace, platform_ids):
        return ContentPlatform.objects.filter(workspace=workspace, id__in=platform_ids).in_bulk()

    @staticmethod
    def get_platforms(*, workspace):
        return ContentPlatform.objects.filter(workspace=workspace).order_by("name", "id")

    @staticmethod
    def get_by_id(*, workspace, platform_id):
        return ContentPlatform.objects.filter(id=platform_id, workspace=workspace).first()


class ContentFormatSelector:

    @staticmethod
    def get_by_ids(*, workspace, format_ids):
        return ContentFormat.objects.filter(workspace=workspace, id__in=format_ids).in_bulk()

    @staticmethod
    def get_formats(*, workspace):
        return ContentFormat.objects.filter(workspace=workspace).order_by("name", "id")

    @staticmethod
    def get_by_id(*, workspace, format_id):
        return ContentFormat.objects.filter(id=format_id, workspace=workspace).first()

class ContentCalendarSelector:
    FILTER_FIELDS = {
        "campaign_ids": "campaign_id__in",
        "platform_ids": "platform_id__in",
        "format_ids": "content_format_id__in",
        "assignee_ids": "assignee_id__in",
        "statuses": "status__in",
    }

    @classmethod
    def get_filtered_queryset(cls, *, workspace, filters=None):
        filters = filters or {}

        queryset = ContentSelector.get_base_queryset(workspace=workspace).filter(is_archived=False,)

        for key, field in cls.FILTER_FIELDS.items():
            values = filters.get(key)

            if values:
                queryset = queryset.filter(**{field: values})

        queryset = ContentSelector.apply_search(queryset=queryset, search=filters.get("search"),)

        if filters.get("unassigned_only"):
            queryset = queryset.filter(assignee_id__isnull=True)

        return queryset

    @classmethod
    def get_calendar_events(cls, *, workspace, period, filters=None, lightweight=False):
        queryset = cls.get_filtered_queryset(workspace=workspace, filters=filters).filter(
            publication_at__gte=period["start_at"],
            publication_at__lt=period["end_at"],
        ).defer(
            "description", "creative_instructions", "internal_notes",
            "destination_url", "utm_url", "hashtags", "cta",
        ).order_by("publication_at", "id")

        if lightweight:
            queryset = queryset.select_related(None).select_related(
                "campaign", "campaign__workspace", "platform", "content_format", "assignee", "assignee__user",
            ).annotate(calendar_copy_preview=Substr("copy", 1, 200)).defer("copy")

        return queryset

    @classmethod
    def get_unscheduled_content(cls, *, workspace, filters=None):
        return cls.get_filtered_queryset(workspace=workspace, filters=filters).filter(
            publication_at__isnull=True,
        ).exclude(status__in=CALENDAR_TERMINAL_STATUSES).order_by("-created_at", "-id")

    @classmethod
    def get_unscheduled_count(cls, *, workspace, filters=None):
        return cls.get_unscheduled_content(workspace=workspace, filters=filters).count()

    @classmethod
    def get_conflict_candidates(cls, *, workspace, period):
        return ContentItem.objects.filter(
            campaign__workspace=workspace,
            campaign__is_archived=False,
            is_archived=False,
            publication_at__gte=period["start_at"],
            publication_at__lt=period["end_at"],
        ).exclude(
            status__in=CALENDAR_TERMINAL_STATUSES,
        ).select_related("campaign").only(
            "id", "campaign_id", "platform_id", "assignee_id",
            "publication_at", "status",
            "campaign__id", "campaign__starts_on", "campaign__ends_on",
        ).order_by("publication_at", "id")

    @staticmethod
    def get_locked_content_items(*, workspace, content_ids):
        return list(
            ContentSelector.get_base_queryset(workspace=workspace)
            .select_for_update(of=("self",))
            .filter(id__in=content_ids, is_archived=False)
            .order_by("id")
        )

class PostingPlanSelector:

    @classmethod
    def get_queryset(cls, *, workspace, filters=None):
        filters = filters or {}
        queryset = ContentCalendarSelector.get_filtered_queryset(
            workspace=workspace, filters=filters,
        )

        view = filters.get("view", PostingPlanView.ALL)

        if view == PostingPlanView.UNSCHEDULED:
            queryset = queryset.filter(publication_at__isnull=True)

        elif view != PostingPlanView.ALL:
            period = CalendarPeriod.resolve(
                workspace=workspace,
                view=view,
                reference_date=filters.get("reference_date"),
                date_from=filters.get("date_from"),
                date_to=filters.get("date_to"),
            )

            date_filter = Q(
                publication_at__gte=period["start_at"],
                publication_at__lt=period["end_at"],
            )

            if filters.get("include_unscheduled"):
                date_filter |= Q(publication_at__isnull=True)

            queryset = queryset.filter(date_filter)

        scheduled = filters.get("scheduled")

        if scheduled is not None:
            queryset = queryset.filter(publication_at__isnull=not scheduled)

        published = filters.get("published")

        if published is True:
            queryset = queryset.filter(status=ContentStatus.PUBLISHED)
        elif published is False:
            queryset = queryset.exclude(status=ContentStatus.PUBLISHED)

        if filters.get("overdue_only"):
            queryset = queryset.filter(
                publication_at__lt=timezone.now(),
            ).exclude(status__in=CALENDAR_TERMINAL_STATUSES)

        ordering = filters.get("ordering", POSTING_PLAN_DEFAULT_ORDERING)
        descending = ordering.startswith("-")
        field = POSTING_PLAN_ORDERING_FIELDS.get(ordering.lstrip("-"), "publication_at")

        expression = F(field).desc(nulls_last=True) if descending else F(field).asc(nulls_last=True)

        queryset = ContentSelector.with_approval_summary(workspace=workspace, queryset=queryset)
        return queryset.order_by(expression, "id")

    @staticmethod
    def get_summary(*, queryset):
        now = timezone.now()
        queryset = queryset.select_related(None).order_by()

        summary = queryset.aggregate(
            total_publications=Count("id"),
            scheduled=Count("id", filter=Q(publication_at__isnull=False)),
            unscheduled=Count("id", filter=Q(publication_at__isnull=True)),
            published=Count("id", filter=Q(status=ContentStatus.PUBLISHED)),
            draft=Count("id", filter=Q(status=ContentStatus.DRAFT)),
            approved=Count("id", filter=Q(status=ContentStatus.APPROVED)),
            in_review=Count("id", filter=Q(status=ContentStatus.IN_REVIEW)),
            unassigned=Count("id", filter=Q(assignee_id__isnull=True)),
            overdue=Count(
                "id",
                filter=Q(publication_at__lt=now)
                & ~Q(status__in=CALENDAR_TERMINAL_STATUSES),
            ),
        )

        summary["by_platform"] = list(
            queryset.values("platform_id", "platform__name")
            .annotate(total=Count("id")).order_by("-total", "platform_id")
        )

        summary["by_campaign"] = list(
            queryset.values("campaign_id", "campaign__name")
            .annotate(total=Count("id")).order_by("-total", "campaign_id")
        )

        summary["by_status"] = list(
            queryset.values("status")
            .annotate(total=Count("id")).order_by("-total", "status")
        )

        summary["by_assignee"] = list(
            queryset.values("assignee_id", "assignee__user__email")
            .annotate(total=Count("id")).order_by("-total", "assignee_id")
        )

        return summary

    @staticmethod
    def get_preference(*, workspace, user):
        return PostingPlanPreference.objects.filter(
            workspace=workspace, user=user,
        ).first()