
from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal

from django.utils.dateparse import parse_datetime
from django.utils.timezone import is_naive
from rest_framework import serializers as s

from campaignflow.campaigns.models import Campaign
from campaignflow.campaigns.constants import (
    CAMPAIGN_NAME_MAX_LENGTH, CAMPAIGN_MAX_PAGE_SIZE,
    CAMPAIGN_ORDERING_FIELDS, CAMPAIGN_DEFAULT_ORDERING,
)


class StrictSerializer(s.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unknown_fields = set(data) - set(self.fields)

            if unknown_fields:
                raise s.ValidationError({field: "Unknown field." for field in sorted(unknown_fields)})

        return super().to_internal_value(data)


class AwareDateTimeField(s.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else value

            if not isinstance(parsed, datetime) or is_naive(parsed):
                raise ValueError

        except (ValueError, TypeError, AttributeError, OverflowError) as exc:
            raise s.ValidationError("Expected a timezone-aware ISO 8601 datetime.") from exc

        return super().to_internal_value(parsed)


class CampaignInputSerializer(StrictSerializer):
    client_id = s.UUIDField(required=False, allow_null=True)
    name = s.CharField(max_length=CAMPAIGN_NAME_MAX_LENGTH, required=False, allow_blank=False)
    description = s.CharField(required=False, allow_blank=True)
    goal = s.CharField(required=False, allow_blank=True)
    starts_on = s.DateField(required=False, allow_null=True)
    ends_on = s.DateField(required=False, allow_null=True)
    launch_at = AwareDateTimeField(required=False, allow_null=True)
    budget_total = s.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.00"), required=False, allow_null=True)

    def validate(self, attrs):
        starts_on = attrs.get("starts_on")
        ends_on = attrs.get("ends_on")

        if starts_on is not None and ends_on is not None and starts_on > ends_on:
            raise s.ValidationError({"ends_on": "End date must be on or after start date."})

        return attrs


class CampaignCreateInputSerializer(CampaignInputSerializer):
    name = s.CharField(max_length=CAMPAIGN_NAME_MAX_LENGTH, required=True, allow_blank=False)


class CampaignUpdateInputSerializer(CampaignInputSerializer):
    pass


class CampaignListQuerySerializer(StrictSerializer):
    client_id = s.UUIDField(required=False)
    status = s.ChoiceField(choices=Campaign.Status.choices, required=False)
    search = s.CharField(required=False, allow_blank=True)
    ordering = s.ChoiceField(choices=tuple(CAMPAIGN_ORDERING_FIELDS), required=False, default=CAMPAIGN_DEFAULT_ORDERING)
    page = s.IntegerField(min_value=1, required=False)
    page_size = s.IntegerField(min_value=1, max_value=CAMPAIGN_MAX_PAGE_SIZE, required=False)


class CampaignStatusInputSerializer(StrictSerializer):
    status = s.ChoiceField(choices=Campaign.Status.choices)


class CampaignOutputSerializer(s.Serializer):
    id = s.UUIDField()
    workspace_id = s.UUIDField()
    client_id = s.UUIDField(allow_null=True)
    name = s.CharField()
    description = s.CharField()
    goal = s.CharField()
    status = s.CharField()

    starts_on = s.DateField(allow_null=True)
    ends_on = s.DateField(allow_null=True)
    launch_at = s.DateTimeField(allow_null=True)

    revision = s.IntegerField()
    budget_total = s.DecimalField(max_digits=12, decimal_places=2, allow_null=True)
    created_by_id = s.UUIDField()

    is_archived = s.BooleanField()
    archived_at = s.DateTimeField(allow_null=True)

    created_at = s.DateTimeField()
    updated_at = s.DateTimeField()
