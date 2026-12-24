from collections.abc import Mapping
from rest_framework import serializers as s
from .constants import AUDIT_MAX_PAGE_SIZE
from .enums import AuditAction, AuditSource


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            raise s.ValidationError("Expected an object.")
        unknown = set(data) - set(self.fields)
        if unknown:
            raise s.ValidationError({key: "Unknown field." for key in sorted(unknown)})
        return super().to_internal_value(data)


class AuditFilterSerializer(StrictSerializer):
    date_from = s.DateField(required=False)
    date_to = s.DateField(required=False)
    resource_type = s.RegexField(r"^[a-z][a-z0-9_]{0,63}$", required=False)
    resource_id = s.RegexField(r"^[a-zA-Z0-9_-]{1,64}$", required=False)
    action = s.ChoiceField(choices=AuditAction.choices, required=False)
    source = s.ChoiceField(choices=AuditSource.choices, required=False)
    actor_id = s.UUIDField(required=False)
    campaign_id = s.UUIDField(required=False)
    client_id = s.UUIDField(required=False)
    request_id = s.UUIDField(required=False)
    changed_field = s.RegexField(r"^[a-z][a-z0-9_]{0,63}$", required=False)

    def validate(self, attrs):
        if ("date_from" in attrs) != ("date_to" in attrs):
            raise s.ValidationError("Provide both date_from and date_to.")
        if "resource_id" in attrs and "resource_type" not in attrs:
            raise s.ValidationError({"resource_type": "Required with resource_id."})
        return attrs


class AuditListQuerySerializer(AuditFilterSerializer):
    cursor = s.CharField(max_length=4096, required=False)
    page_size = s.IntegerField(min_value=1, max_value=AUDIT_MAX_PAGE_SIZE, required=False)


class AuditExportQuerySerializer(AuditFilterSerializer):
    date_from = s.DateField()
    date_to = s.DateField()


class AuditEventOutputSerializer(s.Serializer):
    id = s.UUIDField()
    workspace_id = s.UUIDField()
    campaign_id = s.UUIDField(allow_null=True)
    client_id = s.UUIDField(allow_null=True)
    actor_id = s.UUIDField(allow_null=True)
    actor_member_id = s.UUIDField(allow_null=True)
    actor_role = s.CharField()
    request_id = s.UUIDField(allow_null=True)
    source = s.CharField()
    resource_type = s.CharField()
    resource_id = s.CharField()
    action = s.CharField()
    changed_fields = s.ListField(child=s.CharField())
    before = s.JSONField()
    after = s.JSONField()
    occurred_at = s.DateTimeField()
    schema_version = s.IntegerField()
