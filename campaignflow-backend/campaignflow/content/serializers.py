from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from campaignflow.content.calendar import CalendarCalculator
from campaignflow.content.constants import (
    MAX_BULK_RESCHEDULE_ITEMS, POSTING_PLAN_ORDERING_CHOICES,
    POSTING_PLAN_COLUMN_IDS, MAX_POSTING_PLAN_BULK_ITEMS,
    MAX_CALENDAR_FILTER_ITEMS, POSTING_PLAN_MAX_PAGE_SIZE,
    MAX_CALENDAR_RANGE_DAYS, CONTENT_STATUS_TRANSITIONS,
    MEMBER_CONTENT_TRANSITIONS, PUBLICATION_DATE_REQUIRED_STATUSES,
    CONTENT_MAX_PAGE_SIZE, MAX_CONTENT_TITLE_LENGTH, MAX_CONTENT_TOPIC_LENGTH,
    MAX_CONTENT_DESCRIPTION_LENGTH, MAX_CONTENT_COPY_LENGTH, MAX_CONTENT_CREATIVE_INSTRUCTIONS_LENGTH,
    MAX_CONTENT_INTERNAL_NOTES_LENGTH, MAX_CONTENT_CTA_LENGTH, MAX_CONTENT_URL_LENGTH,
    MAX_CONTENT_HASHTAGS, MAX_CONTENT_HASHTAG_LENGTH, MAX_CONTENT_STATUS_COMMENT_LENGTH,
    POSTING_PLAN_MIN_COLUMN_WIDTH, POSTING_PLAN_MAX_COLUMN_WIDTH, POSTING_PLAN_DEFAULT_ORDERING,
)
from campaignflow.content.enums import (
    ContentStatus, CalendarConflictType, PostingPlanGrouping,
    CalendarView, PostingPlanView,
)
from campaignflow.content.models import (
    ContentItem, ContentPlatform, ContentFormat, ContentStatusHistory,
)
from campaignflow.content.permissions import ContentPermission
from campaignflow.content.posting_plan import PostingPlanGroupingCalculator
from campaignflow.content.selectors import ContentSelector


class StrictSerializer(serializers.Serializer):

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")

        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({
                field: "Unknown field." for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)


class CalendarAwareDateTimeField(serializers.DateTimeField):

    def to_internal_value(self, value):
        if isinstance(value, str):
            try:
                parsed = parse_datetime(value)
            except (ValueError, TypeError, OverflowError):
                parsed = None

            if parsed is None or timezone.is_naive(parsed):
                raise serializers.ValidationError(
                    "Provide an ISO 8601 datetime with a timezone offset."
                )

        elif isinstance(value, datetime):
            if timezone.is_naive(value):
                raise serializers.ValidationError(
                    "Timezone information is required."
                )

        return super().to_internal_value(value)


class CalendarListField(serializers.ListField):

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", MAX_CALENDAR_FILTER_ITEMS)
        kwargs.setdefault("allow_empty", False)
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        if isinstance(data, str):
            data = [value.strip() for value in data.split(",")]

        elif isinstance(data, (list, tuple)):
            data = [
                part.strip() if isinstance(part, str) else part
                for value in data
                for part in (
                    value.split(",") if isinstance(value, str) else [value]
                )
            ]

        values = super().to_internal_value(data)

        return list(dict.fromkeys(values))


class CalendarUUIDListField(CalendarListField):
    child = serializers.UUIDField()


class CalendarStatusListField(CalendarListField):
    child = serializers.ChoiceField(choices=ContentStatus.choices)


def validate_date_range(*, date_from, date_to, max_days=None):
    if date_from is not None and date_to is not None:
        if date_from > date_to:
            raise serializers.ValidationError({
                "date_to": "End date must not precede start date.",
            })

        total_days = (date_to - date_from).days + 1

        if max_days is not None and total_days > max_days:
            raise serializers.ValidationError({
                "date_range": f"Date range cannot exceed {max_days} days.",
            })

    if date_to == date.max:
        raise serializers.ValidationError({
            "date_to": "End date is outside the supported range.",
        })


class ContentPlatformOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = ContentPlatform
        fields = (
            "id", "code", "name", "is_default",
            "created_at", "updated_at",
        )
        read_only_fields = fields


class ContentFormatOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = ContentFormat
        fields = (
            "id", "code", "name", "is_default",
            "created_at", "updated_at",
        )
        read_only_fields = fields


class ContentDefinitionInputSerializer(StrictSerializer):
    code = serializers.SlugField(max_length=100)
    name = serializers.CharField(max_length=150)

    def validate_code(self, value):
        return value.strip().lower()

    def validate_name(self, value):
        return value.strip()


class ContentUserSerializer(serializers.Serializer):
    id = serializers.ReadOnlyField()
    email = serializers.EmailField(read_only=True)


class ContentAssigneeSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    user = ContentUserSerializer(read_only=True)
    role = serializers.CharField(read_only=True)


class ContentInputSerializer(StrictSerializer):
    title = serializers.CharField(max_length=MAX_CONTENT_TITLE_LENGTH)
    topic = serializers.CharField(
        max_length=MAX_CONTENT_TOPIC_LENGTH, required=False, allow_blank=True,
    )
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_DESCRIPTION_LENGTH,
    )
    copy = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_COPY_LENGTH,
    )
    creative_instructions = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_CREATIVE_INSTRUCTIONS_LENGTH,
    )
    cta = serializers.CharField(
        max_length=MAX_CONTENT_CTA_LENGTH, required=False, allow_blank=True,
    )
    destination_url = serializers.URLField(
        max_length=MAX_CONTENT_URL_LENGTH, required=False, allow_blank=True,
    )
    utm_url = serializers.URLField(
        max_length=MAX_CONTENT_URL_LENGTH, required=False, allow_blank=True,
    )
    hashtags = serializers.ListField(
        child=serializers.CharField(max_length=MAX_CONTENT_HASHTAG_LENGTH),
        required=False, max_length=MAX_CONTENT_HASHTAGS,
    )
    internal_notes = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_INTERNAL_NOTES_LENGTH,
    )
    publication_at = CalendarAwareDateTimeField(
        required=False, allow_null=True,
    )
    platform_id = serializers.UUIDField()
    content_format_id = serializers.UUIDField()
    assignee_id = serializers.UUIDField(required=False, allow_null=True)
    related_task_id = serializers.UUIDField(required=False, allow_null=True)

    def validate_hashtags(self, value):
        hashtags = []

        for tag in value:
            tag = tag.strip().lstrip("#").strip()

            if (
                not tag
                or len(tag) >= MAX_CONTENT_HASHTAG_LENGTH
                or "#" in tag
                or any(character.isspace() for character in tag)
            ):
                raise serializers.ValidationError("Invalid hashtag.")

            hashtags.append(f"#{tag}")

        return list(dict.fromkeys(hashtags))


class ContentCreateSerializer(ContentInputSerializer):
    status = serializers.ChoiceField(
        choices=[ContentStatus.IDEA, ContentStatus.DRAFT],
        required=False, default=ContentStatus.DRAFT,
    )


class ContentUpdateSerializer(ContentInputSerializer):

    def get_fields(self):
        fields = super().get_fields()

        for field in fields.values():
            field.required = False

        return fields


class ContentStatusInputSerializer(StrictSerializer):
    status = serializers.ChoiceField(choices=ContentStatus.choices)
    comment = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_STATUS_COMMENT_LENGTH,
    )


class ContentDuplicateInputSerializer(StrictSerializer):
    title = serializers.CharField(max_length=MAX_CONTENT_TITLE_LENGTH, required=False)


class ContentListFilterSerializer(StrictSerializer):
    campaign_id = serializers.UUIDField(required=False)
    platform_id = serializers.UUIDField(required=False)
    content_format_id = serializers.UUIDField(required=False)
    assignee_id = serializers.UUIDField(required=False)
    created_by = serializers.CharField(required=False, max_length=100)

    status = serializers.ChoiceField(choices=ContentStatus.choices, required=False,)

    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    is_archived = serializers.BooleanField(required=False, default=False)
    search = serializers.CharField(required=False, max_length=255)
    ordering = serializers.ChoiceField(
        choices=sorted(ContentSelector.ORDERING_FIELDS), required=False,
    )

    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(
        required=False, min_value=1, max_value=CONTENT_MAX_PAGE_SIZE,
    )

    def validate(self, attrs):
        validate_date_range(
            date_from=attrs.get("date_from"),
            date_to=attrs.get("date_to"),
        )

        return attrs

    def validate_created_by(self, value):
        try:
            return get_user_model()._meta.pk.to_python(value)
        except (DjangoValidationError, ValueError, TypeError) as exc:
            raise serializers.ValidationError(
                "Invalid user identifier."
            ) from exc


class ContentOutputSerializer(serializers.ModelSerializer):
    approval_revision = serializers.IntegerField(read_only=True)
    has_active_approval = serializers.BooleanField(read_only=True, allow_null=True, default=None)
    latest_approval_id = serializers.UUIDField(read_only=True, allow_null=True, default=None)
    latest_approval_status = serializers.CharField(read_only=True, allow_null=True, default=None)
    latest_approval_revision = serializers.IntegerField(read_only=True, allow_null=True, default=None)

    campaign_id = serializers.UUIDField(read_only=True)
    campaign_name = serializers.CharField(
        source="campaign.name", read_only=True,
    )
    workspace_id = serializers.UUIDField(
        source="campaign.workspace_id", read_only=True,
    )

    platform_id = serializers.UUIDField(read_only=True)
    content_format_id = serializers.UUIDField(read_only=True)
    assignee_id = serializers.UUIDField(read_only=True, allow_null=True)
    related_task_id = serializers.UUIDField(read_only=True, allow_null=True)

    platform = ContentPlatformOutputSerializer(read_only=True)
    content_format = ContentFormatOutputSerializer(read_only=True)
    assignee = ContentAssigneeSerializer(read_only=True, allow_null=True)
    created_by = ContentUserSerializer(read_only=True)
    updated_by = ContentUserSerializer(read_only=True)

    class Meta:
        model = ContentItem
        fields = (
            "id", "workspace_id", "campaign_id", "campaign_name",
            "title", "topic", "description", "copy", "creative_instructions",
            "cta", "destination_url", "utm_url", "hashtags", "internal_notes",
            "platform_id", "platform", "content_format_id", "content_format",
            "assignee_id", "assignee", "related_task_id", "status",
            "publication_at", "published_at", "created_by", "updated_by",
            "is_archived", "archived_at", "created_at", "updated_at",
            "approval_revision", "has_active_approval", "latest_approval_id",
            "latest_approval_status", "latest_approval_revision",
        )
        read_only_fields = fields


class ContentStatusHistoryOutputSerializer(serializers.ModelSerializer):
    content_item_id = serializers.UUIDField(read_only=True)
    changed_by = ContentUserSerializer(read_only=True)

    class Meta:
        model = ContentStatusHistory
        fields = (
            "id", "content_item_id", "previous_status", "new_status",
            "changed_by", "comment", "created_at",
        )
        read_only_fields = fields


class CalendarBaseFilterSerializer(StrictSerializer):
    campaign_ids = CalendarUUIDListField(required=False)
    platform_ids = CalendarUUIDListField(required=False)
    format_ids = CalendarUUIDListField(required=False)
    assignee_ids = CalendarUUIDListField(required=False)
    statuses = CalendarStatusListField(required=False)
    search = serializers.CharField(required=False, max_length=255)
    unassigned_only = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if attrs.get("unassigned_only") and attrs.get("assignee_ids"):
            raise serializers.ValidationError({
                "assignee_ids": "Cannot combine assignee filters with unassigned_only.",
            })

        return attrs


class CalendarFilterSerializer(CalendarBaseFilterSerializer):
    view = serializers.ChoiceField(
        choices=CalendarView.choices,
        required=False, default=CalendarView.MONTH,
    )
    reference_date = serializers.DateField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        view = attrs.get("view", CalendarView.MONTH)
        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")

        if view == CalendarView.CUSTOM:
            if date_from is None or date_to is None:
                raise serializers.ValidationError({
                    "date_range": "Custom view requires date_from and date_to.",
                })

            validate_date_range(
                date_from=date_from, date_to=date_to,
                max_days=MAX_CALENDAR_RANGE_DAYS,
            )

            if attrs.get("reference_date") is not None:
                raise serializers.ValidationError({
                    "reference_date": "Reference date is not used in custom view.",
                })

        elif date_from is not None or date_to is not None:
            raise serializers.ValidationError({
                "date_range": "Explicit date ranges require custom view.",
            })

        if attrs.get("reference_date") == date.max:
            raise serializers.ValidationError({
                "reference_date": "Reference date is outside the supported range.",
            })

        return attrs


class CalendarUnscheduledFilterSerializer(CalendarBaseFilterSerializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(
        required=False, min_value=1, max_value=CONTENT_MAX_PAGE_SIZE,
    )


class ContentRescheduleInputSerializer(StrictSerializer):
    publication_at = CalendarAwareDateTimeField(allow_null=True)


class BulkRescheduleItemSerializer(ContentRescheduleInputSerializer):
    content_id = serializers.UUIDField()


class BulkRescheduleInputSerializer(StrictSerializer):
    items = BulkRescheduleItemSerializer(
        many=True, allow_empty=False,
        max_length=MAX_BULK_RESCHEDULE_ITEMS,
    )

    def validate_items(self, items):
        content_ids = [item["content_id"] for item in items]

        if len(content_ids) != len(set(content_ids)):
            raise serializers.ValidationError(
                "Duplicate content IDs are not allowed."
            )

        return items

class CalendarPeriodOutputSerializer(serializers.Serializer):
    view = serializers.ChoiceField(choices=CalendarView.choices)
    timezone = serializers.CharField()
    date_from = serializers.DateField()
    date_to = serializers.DateField()
    start_at = serializers.DateTimeField()
    end_at = serializers.DateTimeField()
    total_days = serializers.IntegerField()


class CalendarNavigationSerializer(serializers.Serializer):
    previous_date = serializers.DateField()
    next_date = serializers.DateField()


class CalendarActionsSerializer(serializers.Serializer):
    can_view = serializers.BooleanField()
    can_edit = serializers.BooleanField()
    can_reschedule = serializers.BooleanField()
    can_unschedule = serializers.BooleanField()
    can_archive = serializers.BooleanField()


class CalendarEventSerializer(serializers.ModelSerializer):
    campaign_id = serializers.UUIDField(read_only=True)
    campaign_name = serializers.CharField(
        source="campaign.name", read_only=True,
    )

    platform = ContentPlatformOutputSerializer(read_only=True)
    content_format = ContentFormatOutputSerializer(read_only=True)
    assignee = ContentAssigneeSerializer(read_only=True, allow_null=True)
    related_task_id = serializers.UUIDField(read_only=True, allow_null=True)

    local_date = serializers.SerializerMethodField()
    copy_preview = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()

    class Meta:
        model = ContentItem
        fields = (
            "id", "campaign_id", "campaign_name", "title", "topic",
            "platform", "content_format", "assignee", "related_task_id",
            "status", "publication_at", "published_at", "local_date",
            "copy_preview", "is_overdue", "updated_at", "actions",
        )
        read_only_fields = fields

    def get_local_date(self, obj):
        if obj.publication_at is None:
            return None

        return CalendarCalculator.get_local_date(
            publication_at=obj.publication_at,
            timezone_name=obj.campaign.workspace.timezone,
        ).isoformat()

    def get_copy_preview(self, obj):
        if hasattr(obj, "calendar_copy_preview"):
            return obj.calendar_copy_preview

        return obj.copy[:200]

    def get_is_overdue(self, obj):
        now = self.context.get("now") or timezone.now()

        return CalendarCalculator.is_overdue(
            content_item=obj, now=now,
        )

    def get_actions(self, obj):
        membership = self.context["membership"]

        return ContentPermission.get_calendar_actions(
            membership=membership, content_item=obj,
        )


class CalendarDaySerializer(serializers.Serializer):
    date = serializers.DateField()
    total = serializers.IntegerField()
    events = CalendarEventSerializer(many=True)


class CalendarCountSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    total = serializers.IntegerField()


class CalendarDailyCountSerializer(serializers.Serializer):
    date = serializers.DateField()
    total = serializers.IntegerField()


class CalendarSummarySerializer(serializers.Serializer):
    total_publications = serializers.IntegerField()
    ideas = serializers.IntegerField()
    draft = serializers.IntegerField()
    in_progress = serializers.IntegerField()
    in_review = serializers.IntegerField()
    changes_requested = serializers.IntegerField()
    approved = serializers.IntegerField()
    scheduled = serializers.IntegerField()
    published = serializers.IntegerField()
    cancelled = serializers.IntegerField()
    overdue = serializers.IntegerField()
    unscheduled = serializers.IntegerField()
    unassigned = serializers.IntegerField()

    by_platform = CalendarCountSerializer(many=True)
    by_campaign = CalendarCountSerializer(many=True)
    by_assignee = CalendarCountSerializer(many=True)
    by_date = CalendarDailyCountSerializer(many=True)


class CalendarConflictSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=CalendarConflictType.choices)
    message = serializers.CharField()
    publication_at = serializers.DateTimeField(allow_null=True)
    reference_id = serializers.UUIDField(allow_null=True)
    content_ids = serializers.ListField(child=serializers.UUIDField())
    affected_content_count = serializers.IntegerField()


class ContentCalendarOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    campaign_id = serializers.UUIDField(allow_null=True)
    period = CalendarPeriodOutputSerializer()
    navigation = CalendarNavigationSerializer()
    summary = CalendarSummarySerializer()
    days = CalendarDaySerializer(many=True)
    conflicts = CalendarConflictSerializer(many=True)


class CalendarSummaryOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    period = CalendarPeriodOutputSerializer()
    summary = CalendarSummarySerializer()


class CalendarConflictsOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    period = CalendarPeriodOutputSerializer()
    total_conflicts = serializers.IntegerField()
    conflicts = CalendarConflictSerializer(many=True)


class BulkRescheduleOutputSerializer(serializers.Serializer):
    workspace_id = serializers.UUIDField()
    requested_count = serializers.IntegerField()
    updated_count = serializers.IntegerField()
    items = CalendarEventSerializer(many=True)

class PostingPlanFilterSerializer(CalendarBaseFilterSerializer):
    view = serializers.ChoiceField(
        choices=PostingPlanView.choices,
        required=False, default=PostingPlanView.ALL,
    )
    reference_date = serializers.DateField(required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    scheduled = serializers.BooleanField(required=False)
    published = serializers.BooleanField(required=False)
    overdue_only = serializers.BooleanField(required=False, default=False)
    include_unscheduled = serializers.BooleanField(required=False, default=False)

    ordering = serializers.ChoiceField(
        choices=POSTING_PLAN_ORDERING_CHOICES,
        required=False, default=POSTING_PLAN_DEFAULT_ORDERING,
    )

    grouping = serializers.ChoiceField(
        choices=PostingPlanGrouping.choices,
        required=False, default=PostingPlanGrouping.NONE,
    )

    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(
        required=False, min_value=1,
        max_value=POSTING_PLAN_MAX_PAGE_SIZE,
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        view = attrs.get("view", PostingPlanView.ALL)
        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")
        reference_date = attrs.get("reference_date")

        if view == PostingPlanView.CUSTOM:
            if date_from is None or date_to is None:
                raise serializers.ValidationError({
                    "date_range": "Custom view requires date_from and date_to.",
                })

            validate_date_range(
                date_from=date_from, date_to=date_to,
                max_days=MAX_CALENDAR_RANGE_DAYS,
            )

            if reference_date is not None:
                raise serializers.ValidationError({
                    "reference_date": "Reference date is not used in custom view.",
                })

        elif date_from is not None or date_to is not None:
            raise serializers.ValidationError({
                "date_range": "Explicit date ranges require custom view.",
            })

        if view in {PostingPlanView.ALL, PostingPlanView.UNSCHEDULED}:
            if reference_date is not None:
                raise serializers.ValidationError({
                    "reference_date": "Reference date is not supported for this view.",
                })

        if reference_date == date.max:
            raise serializers.ValidationError({
                "reference_date": "Reference date is outside the supported range.",
            })

        if view == PostingPlanView.UNSCHEDULED:
            if attrs.get("scheduled") is True or attrs.get("overdue_only"):
                raise serializers.ValidationError({
                    "view": "Conflicting unscheduled content filters.",
                })

        if attrs.get("scheduled") is False and attrs.get("overdue_only"):
            raise serializers.ValidationError({
                "overdue_only": "Unscheduled content cannot be overdue.",
            })

        if attrs.get("published") is True and (
            attrs.get("scheduled") is False
            or view == PostingPlanView.UNSCHEDULED
        ):
            raise serializers.ValidationError({
                "published": "Published content must have a publication date.",
            })

        if attrs.get("published") is True and attrs.get("overdue_only"):
            raise serializers.ValidationError({
                "overdue_only": "Published content cannot be overdue.",
            })

        statuses = attrs.get("statuses")

        if statuses:
            if attrs.get("published") is True and ContentStatus.PUBLISHED not in statuses:
                raise serializers.ValidationError({
                    "statuses": "Status filters conflict with the published filter.",
                })

            if (
                attrs.get("published") is False
                and set(statuses) == {ContentStatus.PUBLISHED}
            ):
                raise serializers.ValidationError({
                    "statuses": "Status filters conflict with the published filter.",
                })

        return attrs


class PostingPlanUpdateSerializer(ContentUpdateSerializer):
    expected_updated_at = CalendarAwareDateTimeField()

    status = serializers.ChoiceField(
        choices=ContentStatus.choices, required=False,
    )

    status_comment = serializers.CharField(
        required=False, allow_blank=True, max_length=MAX_CONTENT_STATUS_COMMENT_LENGTH,
    )

    def get_fields(self):
        fields = super().get_fields()

        for field_name, field in fields.items():
            field.required = field_name == "expected_updated_at"

        return fields

    def validate(self, attrs):
        if "expected_updated_at" not in attrs:
            raise serializers.ValidationError({
                "expected_updated_at": "This field is required.",
            })

        changed_fields = set(attrs) - {
            "expected_updated_at", "status_comment",
        }

        if not changed_fields:
            raise serializers.ValidationError(
                "At least one editable field is required."
            )

        if "status_comment" in attrs and "status" not in attrs:
            raise serializers.ValidationError({
                "status_comment": "A status change is required.",
            })

        return attrs


class PostingPlanBulkUpdateItemSerializer(StrictSerializer):
    content_id = serializers.UUIDField()
    changes = PostingPlanUpdateSerializer()


class PostingPlanBulkUpdateSerializer(StrictSerializer):
    items = PostingPlanBulkUpdateItemSerializer(
        many=True, allow_empty=False,
        max_length=MAX_POSTING_PLAN_BULK_ITEMS,
    )

    def validate_items(self, items):
        content_ids = [item["content_id"] for item in items]

        if len(content_ids) != len(set(content_ids)):
            raise serializers.ValidationError(
                "Duplicate content IDs are not allowed."
            )

        return items


class PostingPlanCreateSerializer(ContentCreateSerializer):
    campaign_id = serializers.UUIDField()


class PostingPlanBulkCreateSerializer(StrictSerializer):
    items = PostingPlanCreateSerializer(
        many=True, allow_empty=False,
        max_length=MAX_POSTING_PLAN_BULK_ITEMS,
    )


class PostingPlanDuplicateSerializer(StrictSerializer):
    title = serializers.CharField(max_length=MAX_CONTENT_TITLE_LENGTH, required=False)
    campaign_id = serializers.UUIDField(required=False)
    platform_id = serializers.UUIDField(required=False)
    content_format_id = serializers.UUIDField(required=False)
    publication_at = CalendarAwareDateTimeField(
        required=False, allow_null=True,
    )


class PostingPlanPreferenceSerializer(StrictSerializer):
    visible_columns = serializers.ListField(
        child=serializers.ChoiceField(choices=POSTING_PLAN_COLUMN_IDS),
        required=False, allow_empty=False,
        max_length=len(POSTING_PLAN_COLUMN_IDS),
    )

    column_order = serializers.ListField(
        child=serializers.ChoiceField(choices=POSTING_PLAN_COLUMN_IDS),
        required=False, allow_empty=False,
        max_length=len(POSTING_PLAN_COLUMN_IDS),
    )

    column_widths = serializers.DictField(
        child=serializers.IntegerField(min_value=POSTING_PLAN_MIN_COLUMN_WIDTH, max_value=POSTING_PLAN_MAX_COLUMN_WIDTH),
        required=False,
    )

    default_ordering = serializers.ChoiceField(
        choices=POSTING_PLAN_ORDERING_CHOICES, required=False,
    )

    default_grouping = serializers.ChoiceField(
        choices=PostingPlanGrouping.choices, required=False,
    )

    default_filters = serializers.DictField(required=False)

    def validate_visible_columns(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Duplicate columns are not allowed.")

        return value

    def validate_column_order(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate columns are not allowed."
            )

        if set(value) != set(POSTING_PLAN_COLUMN_IDS):
            raise serializers.ValidationError(
                "Column order must contain every available column."
            )

        return value

    def validate_column_widths(self, value):
        unknown_columns = set(value) - set(POSTING_PLAN_COLUMN_IDS)

        if unknown_columns:
            raise serializers.ValidationError({
                field: "Unknown column." for field in sorted(unknown_columns)
            })

        return value

    def validate_default_filters(self, value):
        forbidden_fields = {"page", "page_size", "ordering", "grouping"}

        if forbidden_fields.intersection(value):
            raise serializers.ValidationError(
                "Pagination, ordering and grouping cannot be stored as filters.",
            )

        if not value:
            return {}

        serializer = PostingPlanFilterSerializer(data=value)
        serializer.is_valid(raise_exception=True)

        normalized_filters = dict(serializer.data)

        return {
            field: normalized_filters[field]
            for field in value
        }

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one preference is required.")

        return attrs


class PostingPlanRowSerializer(ContentOutputSerializer):
    publication_date = serializers.SerializerMethodField()
    publication_time = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    actions = serializers.SerializerMethodField()
    group = serializers.SerializerMethodField()

    class Meta(ContentOutputSerializer.Meta):
        fields = ContentOutputSerializer.Meta.fields + (
            "publication_date", "publication_time",
            "is_overdue", "actions", "group",
        )
        read_only_fields = fields

    def get_local_datetime(self, obj):
        if obj.publication_at is None:
            return None

        cache = getattr(self, "_local_datetime_cache", None)
        if cache is None:
            cache = self._local_datetime_cache = {}

        key = (obj.pk, obj.publication_at, obj.campaign.workspace.timezone)
        if key not in cache:
            cache.clear()
            cache[key] = obj.publication_at.astimezone(ZoneInfo(key[2]))

        return cache[key]

    def get_publication_date(self, obj):
        local_datetime = self.get_local_datetime(obj)

        return local_datetime.date().isoformat() if local_datetime else None

    def get_publication_time(self, obj):
        local_datetime = self.get_local_datetime(obj)

        return local_datetime.strftime("%H:%M:%S") if local_datetime else None

    def get_is_overdue(self, obj):
        return CalendarCalculator.is_overdue(
            content_item=obj,
            now=self.context.get("now") or timezone.now(),
        )

    def get_actions(self, obj):
        from campaignflow.content.services import ContentService

        membership = self.context["membership"]

        actions = ContentPermission.get_calendar_actions(
            membership=membership, content_item=obj,
        )

        is_management = ContentPermission.is_management(
            membership=membership,
        )

        is_active = (
            actions["can_view"]
            and not obj.is_archived
            and not obj.campaign.is_archived
        )

        editable_fields = set()
        allowed_transitions = set()

        if is_active and actions["can_edit"]:
            editable_fields = set(ContentService.EDITABLE_FIELDS)

            if not is_management:
                editable_fields -= ContentService.MEMBER_RESTRICTED_FIELDS

            if not actions["can_reschedule"]:
                editable_fields.discard("publication_at")

        if is_active:
            if is_management:
                allowed_transitions = set(
                    CONTENT_STATUS_TRANSITIONS.get(obj.status, set())
                )

            elif actions["can_edit"]:
                allowed_transitions = (
                    set(CONTENT_STATUS_TRANSITIONS.get(obj.status, set()))
                    & MEMBER_CONTENT_TRANSITIONS
                )

        if obj.publication_at is None:
            allowed_transitions -= PUBLICATION_DATE_REQUIRED_STATUSES

        return {
            **actions,
            "can_duplicate": is_management and is_active,
            "can_change_status": bool(allowed_transitions),
            "editable_fields": sorted(editable_fields),
            "allowed_statuses": sorted(allowed_transitions),
        }

    def get_group(self, obj):
        return PostingPlanGroupingCalculator.get_group(
            content_item=obj,
            grouping=self.context.get("grouping", PostingPlanGrouping.NONE),
            timezone_name=obj.campaign.workspace.timezone,
        )