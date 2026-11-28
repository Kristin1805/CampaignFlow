from copy import deepcopy
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Q
from rest_framework.exceptions import ValidationError

from campaignflow.content.models import ContentItem
from campaignflow.documents.constants import MAX_DOCUMENT_TABLE_ROWS
from campaignflow.documents.placeholders import DocumentPlaceholderRegistry
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.models import Task


class DocumentPlaceholderResolver:

    def __init__(self, *, campaign, period_start=None, period_end=None):
        self.campaign = campaign
        self.workspace = campaign.workspace
        self.timezone = ZoneInfo(self.workspace.timezone)

        self.period_start = period_start
        self.period_end = period_end

        self.start_at = None
        self.end_at = None

        self.cache = {}

        self.validate_period()
        self.prepare_period()

        self.resolvers = {
            "workspace.name": lambda: self.workspace.name,
            "campaign.name": lambda: self.campaign.name,
            "campaign.description": lambda: self.campaign.description,
            "campaign.objectives": lambda: self.campaign.goal,
            "campaign.start_date": self.get_start_date,
            "campaign.launch_date": self.get_launch_date,
            "campaign.team_members": self.get_team_members,
            "campaign.tasks": self.get_tasks,
            "campaign.publications": self.get_publications,
        }

    def validate_period(self):
        if self.period_start is None and self.period_end is None:
            return

        if self.period_start is None or self.period_end is None:
            raise ValidationError({
                "period": "Both period_start and period_end must be provided.",
            })

        if (
            not isinstance(self.period_start, date)
            or isinstance(self.period_start, datetime)
            or not isinstance(self.period_end, date)
            or isinstance(self.period_end, datetime)
        ):
            raise ValidationError({
                "period": "Period boundaries must be valid dates.",
            })

        if self.period_start > self.period_end:
            raise ValidationError({
                "period_end": "Period end cannot be before period start.",
            })

        if self.period_end == date.max:
            raise ValidationError({
                "period_end": "Period end exceeds the supported date range.",
            })

    def prepare_period(self):
        if self.period_start is None:
            return

        self.start_at = datetime.combine(
            self.period_start, time.min, tzinfo=self.timezone,
        )

        self.end_at = datetime.combine(
            self.period_end + timedelta(days=1),
            time.min,
            tzinfo=self.timezone,
        )

    @property
    def has_period(self):
        return self.start_at is not None and self.end_at is not None

    @staticmethod
    def serialize_date(value):
        return value.isoformat() if value is not None else None

    @staticmethod
    def serialize_decimal(value):
        return format(value, "f") if value is not None else None

    def serialize_datetime(self, value):
        if value is None:
            return None

        return value.astimezone(self.timezone).isoformat()

    def serialize_local_date(self, value):
        if value is None:
            return None

        return value.astimezone(self.timezone).date().isoformat()

    @staticmethod
    def get_member_name(member):
        if member is None:
            return None

        return member.user.get_full_name() or member.user.email

    @staticmethod
    def get_limited_items(queryset):
        items = list(queryset[:MAX_DOCUMENT_TABLE_ROWS + 1])

        if len(items) > MAX_DOCUMENT_TABLE_ROWS:
            raise ValidationError({
                "content": (
                    "Collection exceeds the maximum allowed table rows. "
                    "Select a smaller document period."
                ),
            })

        return items

    def get_start_date(self):
        return self.serialize_date(self.campaign.starts_on)

    def get_launch_date(self):
        return self.serialize_local_date(self.campaign.launch_at)

    def get_task_queryset(self):
        queryset = Task.objects.filter(
            campaign_id=self.campaign.id,
            campaign__workspace_id=self.workspace.id,
            campaign__is_archived=False,
        )

        if not self.has_period:
            return queryset

        planned_overlap = Q(
            planned_start__isnull=False,
            planned_end__isnull=False,
            planned_start__lt=self.end_at,
            planned_end__gt=self.start_at,
        )

        planned_start_in_period = Q(
            planned_start__isnull=False,
            planned_end__isnull=True,
            planned_start__gte=self.start_at,
            planned_start__lt=self.end_at,
        )

        planned_end_in_period = Q(
            planned_start__isnull=True,
            planned_end__isnull=False,
            planned_end__gte=self.start_at,
            planned_end__lt=self.end_at,
        )

        deadline_in_period = Q(
            due_at__gte=self.start_at,
            due_at__lt=self.end_at,
        )

        return queryset.filter(
            planned_overlap
            | planned_start_in_period
            | planned_end_in_period
            | deadline_in_period
        )

    def get_publication_queryset(self):
        queryset = ContentItem.objects.filter(
            campaign_id=self.campaign.id,
            campaign__workspace_id=self.workspace.id,
            campaign__is_archived=False,
            is_archived=False,
        )

        if self.has_period:
            queryset = queryset.filter(
                publication_at__gte=self.start_at,
                publication_at__lt=self.end_at,
            )

        return queryset

    def get_team_members(self):
        member_ids = self.get_task_queryset().filter(
            assignee_id__isnull=False,
        ).values_list("assignee_id", flat=True)

        queryset = WorkspaceMember.objects.filter(
            workspace_id=self.workspace.id,
            id__in=member_ids,
            user__is_active=True,
        ).exclude(
            role=WorkspaceMember.Role.GUEST,
        ).select_related("user").order_by("user__email", "id")

        members = []

        for member in self.get_limited_items(queryset):
            member_id = str(member.id)
            member_name = self.get_member_name(member)

            members.append({
                "id": member_id,
                "member_id": member_id,
                "name": member_name,
                "member": member_name,
                "email": member.user.email,
                "role": member.role,
            })

        return members

    def get_tasks(self):
        queryset = self.get_task_queryset().select_related(
            "assignee", "assignee__user", "required_skill",
        ).order_by("created_at", "id")

        tasks = []

        for task in self.get_limited_items(queryset):
            task_id = str(task.id)
            due_date = self.serialize_local_date(task.due_at)

            tasks.append({
                "id": task_id,
                "task_id": task_id,
                "campaign_id": str(task.campaign_id),
                "task": task.title,
                "title": task.title,
                "name": task.title,
                "description": task.description,
                "status": task.status,
                "priority": task.priority,
                "assignee": self.get_member_name(task.assignee),
                "assignee_id": (
                    str(task.assignee_id) if task.assignee_id else None
                ),
                "estimated_hours": self.serialize_decimal(task.estimated_hours),
                "actual_hours": self.serialize_decimal(task.actual_hours),
                "planned_start": self.serialize_datetime(task.planned_start),
                "planned_end": self.serialize_datetime(task.planned_end),
                "due_at": self.serialize_datetime(task.due_at),
                "due_date": due_date,
                "deadline": due_date,
                "is_critical": task.is_critical,
                "required_skill": (
                    task.required_skill.name if task.required_skill else None
                ),
                "required_skill_id": (
                    str(task.required_skill_id)
                    if task.required_skill_id else None
                ),
            })

        return tasks

    def get_publications(self):
        queryset = self.get_publication_queryset().select_related(
            "platform", "content_format",
            "assignee", "assignee__user",
        ).order_by("publication_at", "id")

        publications = []

        for item in self.get_limited_items(queryset):
            content_id = str(item.id)

            publications.append({
                "id": content_id,
                "content_id": content_id,
                "campaign_id": str(item.campaign_id),
                "title": item.title,
                "topic": item.topic,
                "description": item.description,
                "platform": item.platform.name,
                "platform_id": str(item.platform_id),
                "format": item.content_format.name,
                "content_format": item.content_format.name,
                "content_format_id": str(item.content_format_id),
                "status": item.status,
                "copy": item.copy,
                "caption": item.copy,
                "cta": item.cta,
                "destination_url": item.destination_url,
                "utm_url": item.utm_url,
                "hashtags": deepcopy(item.hashtags),
                "creative_instructions": item.creative_instructions,
                "internal_notes": item.internal_notes,
                "publication_at": self.serialize_datetime(item.publication_at),
                "publication_date": self.serialize_local_date(item.publication_at),
                "published_at": self.serialize_datetime(item.published_at),
                "assignee": self.get_member_name(item.assignee),
                "assignee_id": (
                    str(item.assignee_id) if item.assignee_id else None
                ),
                "related_task_id": (
                    str(item.related_task_id) if item.related_task_id else None
                ),
            })

        return publications

    def resolve(self, *, key):
        if not DocumentPlaceholderRegistry.exists(key=key):
            raise ValidationError({
                "placeholder": f"Unsupported placeholder: {key}",
            })

        if key not in self.resolvers:
            raise ValidationError({
                "placeholder": f"Missing resolver for: {key}",
            })

        if key not in self.cache:
            self.cache[key] = self.resolvers[key]()

        return deepcopy(self.cache[key])
