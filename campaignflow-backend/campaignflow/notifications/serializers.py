from collections.abc import Mapping
from rest_framework import serializers as s

from .constants import MAX_PAGE_SIZE, MAX_REMINDER_HOURS, PREFERENCE_EMAIL_MODES
from .enums import NotificationCategory, EventType, ResourceType as R
from .utils import notification_label


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({field: "Unknown field." for field in sorted(unknown)})
        return super().to_internal_value(data)


class InboxQuerySerializer(StrictSerializer):
    page = s.IntegerField(required=False, min_value=1)
    page_size = s.IntegerField(required=False, min_value=1, max_value=MAX_PAGE_SIZE)
    unread = s.BooleanField(required=False)
    category = s.ChoiceField(choices=NotificationCategory.choices, required=False)
    channel = s.ChoiceField(choices=("in_app", "email"), default="in_app")


class ReadInputSerializer(StrictSerializer):
    read = s.BooleanField(default=True)


class EmptySerializer(StrictSerializer):
    pass


class CategoryPreferenceSerializer(StrictSerializer):
    category = s.ChoiceField(choices=NotificationCategory.choices)
    in_app = s.BooleanField()
    email_mode = s.ChoiceField(choices=PREFERENCE_EMAIL_MODES)


class ReminderSettingsSerializer(StrictSerializer):
    enabled = s.BooleanField()
    first_hours = s.IntegerField(min_value=1, max_value=MAX_REMINDER_HOURS)
    second_hours = s.IntegerField(min_value=1, max_value=MAX_REMINDER_HOURS, allow_null=True)
    overdue = s.BooleanField()

    def validate(self, attrs):
        if attrs["second_hours"] is not None and attrs["second_hours"] >= attrs["first_hours"]:
            raise s.ValidationError({"second_hours": "Second reminder must be closer to the deadline than the first."})
        return attrs


class PreferencesInputSerializer(StrictSerializer):
    categories = CategoryPreferenceSerializer(many=True, required=False, max_length=len(NotificationCategory.values))
    reminders = ReminderSettingsSerializer(required=False)

    def validate(self, attrs):
        categories = [item["category"] for item in attrs.get("categories", [])]
        if len(set(categories)) != len(categories):
            raise s.ValidationError({"categories": "Each category may be configured only once."})
        if not attrs:
            raise s.ValidationError("No preference changes provided.")
        return attrs


class NotificationOutputSerializer(s.Serializer):
    id = s.UUIDField()
    category = s.CharField()
    event_type = s.CharField(source="event.event_type")
    title = s.SerializerMethodField()
    resource = s.SerializerMethodField()
    details = s.SerializerMethodField()
    in_app = s.BooleanField()
    is_read = s.SerializerMethodField()
    read_at = s.DateTimeField(allow_null=True)
    created_at = s.DateTimeField()
    occurred_at = s.DateTimeField(source="event.created_at")

    def get_title(self, obj):
        return notification_label(obj.event.event_type)

    def get_is_read(self, obj):
        return obj.read_at is not None

    def get_resource(self, obj):
        kind = obj.event.resource_type
        result = {"type": kind, "id": str(obj.event.resource_id)}
        # Only the parent IDs for the authorized resource type are returned.
        extras = {
            R.REVIEW: ("approval_request_id", "review_request_id", "stage_id", "review_stage_id"),
            R.COMMENT: ("thread_id", "comment_thread_id"),
            R.TASK_APPROVAL: ("task_id", "task_approval_task_id"),
            R.TASK_COMMENT: ("task_id", "task_comment_task_id"),
            R.MEDIA: ("asset_id", "media_asset_id"),
        }.get(kind, ())
        for index in range(0, len(extras), 2):
            value = getattr(obj, extras[index + 1], None)
            if value is not None:
                result[extras[index]] = str(value)
        # Guest review payloads do not expose live content item internals.
        return result

    def get_details(self, obj):
        # Explicit scalar allowlist, never expose arbitrary outbox JSON.
        allowed = ("status", "decision", "deadline", "milestone", "reminder_slot", "version_id")
        return {key: obj.event.payload[key] for key in allowed if key in obj.event.payload and isinstance(obj.event.payload[key], (str, int))}
