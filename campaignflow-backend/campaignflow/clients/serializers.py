from collections.abc import Mapping

from rest_framework import serializers


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            return super().to_internal_value(data)

        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({field: "Unknown field." for field in sorted(unknown_fields)})

        return super().to_internal_value(data)


class ClientInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=255, allow_blank=False, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True)


class ClientCreateInputSerializer(ClientInputSerializer):
    pass


class ClientUpdateInputSerializer(StrictSerializer):
    name = serializers.CharField(max_length=255, required=False, allow_blank=False, trim_whitespace=True)
    description = serializers.CharField(required=False, allow_blank=True)


class ClientArchiveInputSerializer(StrictSerializer):
    archived = serializers.BooleanField(required=True)


class ClientListFilterSerializer(StrictSerializer):
    search = serializers.CharField(required=False, max_length=255, allow_blank=True, trim_whitespace=True)
    include_archived = serializers.BooleanField(required=False, default=False)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)


class ClientOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workspace_id = serializers.UUIDField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    is_archived = serializers.BooleanField()
    archived_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()