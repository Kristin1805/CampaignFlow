from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.campaigns.models import Campaign
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.clients.selectors import ClientSelector
from campaignflow.campaigns.constants import (
    CAMPAIGN_ALLOWED_TRANSITIONS, CAMPAIGN_PROTECTED_FIELDS,
    CAMPAIGN_CREATE_FIELDS, CAMPAIGN_UPDATE_FIELDS,
    CAMPAIGN_REVISION_FIELDS, CAMPAIGN_UPDATE_FIELD_MAPPING,
)


class CampaignService:
    ALLOWED_TRANSITIONS = CAMPAIGN_ALLOWED_TRANSITIONS
    PROTECTED_FIELDS = CAMPAIGN_PROTECTED_FIELDS
    CREATE_FIELDS = CAMPAIGN_CREATE_FIELDS
    UPDATE_FIELDS = CAMPAIGN_UPDATE_FIELDS
    REVISION_FIELDS = CAMPAIGN_REVISION_FIELDS
    UPDATE_FIELD_MAPPING = CAMPAIGN_UPDATE_FIELD_MAPPING
    EMPTY_TRANSITIONS = frozenset()

    @staticmethod
    def validate_campaign(campaign):
        try:
            campaign.full_clean()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @classmethod
    def validate_fields(cls, *, data, allowed_fields):
        if not isinstance(data, dict):
            raise ValidationError({"data": "Expected an object."})

        if any(not isinstance(field, str) for field in data):
            raise ValidationError({"fields": "Field names must be strings."})

        fields = set(data)
        protected_fields = fields & cls.PROTECTED_FIELDS

        if protected_fields:
            raise ValidationError({"fields": "These fields cannot be modified directly: " + ", ".join(sorted(protected_fields))})

        unknown_fields = fields - allowed_fields

        if unknown_fields:
            raise ValidationError({"fields": "Unsupported campaign fields: " + ", ".join(sorted(unknown_fields))})

    @staticmethod
    def validate_client(*, workspace, client_id):
        if client_id is None:
            return

        client = ClientSelector.get_by_id(workspace=workspace, client_id=client_id, lock=True)

        if client is None:
            raise ValidationError({"client_id": "Active client not found in this workspace."})

    @staticmethod
    def get_locked_campaign(*, workspace, campaign_id, include_archived=False):
        campaign = CampaignSelector.get_for_update(workspace=workspace, campaign_id=campaign_id, include_archived=include_archived)

        if campaign is None:
            raise NotFound("Campaign not found.")

        return campaign

    @staticmethod
    def get_changed_fields(*, campaign, data):
        return {field: value for field, value in data.items() if getattr(campaign, field) != value}

    @classmethod
    def get_update_fields(cls, *, changed_fields):
        fields = {cls.UPDATE_FIELD_MAPPING.get(field, field) for field in changed_fields}
        fields.add("updated_at")

        return sorted(fields)

    @classmethod
    def validate_status_transition(cls, *, current_status, new_status):
        allowed = cls.ALLOWED_TRANSITIONS.get(current_status, cls.EMPTY_TRANSITIONS)

        if new_status not in allowed:
            raise ValidationError({"status": f"Cannot change campaign status from '{current_status}' to '{new_status}'."})

    @classmethod
    @transaction.atomic
    def create_campaign(cls, *, workspace, user, data):
        cls.validate_fields(data=data, allowed_fields=cls.CREATE_FIELDS)
        cls.validate_client(workspace=workspace, client_id=data.get("client_id"))

        campaign = Campaign(workspace=workspace, created_by=user, status=Campaign.Status.DRAFT, **data)

        cls.validate_campaign(campaign)
        campaign.save()

        return campaign

    @classmethod
    @transaction.atomic
    def update_campaign(cls, *, workspace, campaign_id, data):
        cls.validate_fields(data=data, allowed_fields=cls.UPDATE_FIELDS)

        campaign = cls.get_locked_campaign(workspace=workspace, campaign_id=campaign_id)

        if "client_id" in data:
            cls.validate_client(workspace=workspace, client_id=data["client_id"])

        changed_data = cls.get_changed_fields(campaign=campaign, data=data)

        if not changed_data:
            return campaign

        changed_fields = set(changed_data)

        for field, value in changed_data.items():
            setattr(campaign, field, value)

        if changed_fields & cls.REVISION_FIELDS:
            campaign.revision += 1
            changed_fields.add("revision")

        cls.validate_campaign(campaign)
        campaign.save(update_fields=cls.get_update_fields(changed_fields=changed_fields))

        return campaign

    @classmethod
    @transaction.atomic
    def change_status(cls, *, workspace, campaign_id, new_status):
        campaign = cls.get_locked_campaign(workspace=workspace, campaign_id=campaign_id)

        if campaign.status == new_status:
            return campaign

        cls.validate_status_transition(current_status=campaign.status, new_status=new_status)

        campaign.status = new_status
        cls.validate_campaign(campaign)
        campaign.save(update_fields=["status", "updated_at"])

        return campaign

    @classmethod
    @transaction.atomic
    def archive_campaign(cls, *, workspace, campaign_id):
        campaign = cls.get_locked_campaign(workspace=workspace, campaign_id=campaign_id, include_archived=True)

        if campaign.is_archived:
            return campaign

        campaign.is_archived = True
        campaign.archived_at = timezone.now()

        campaign.save(update_fields=["is_archived", "archived_at", "updated_at"])

        return campaign
