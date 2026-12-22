from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.campaigns.models import Campaign
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.campaigns.permissions import CampaignPermission
from campaignflow.clients.selectors import ClientSelector
from campaignflow.organization.selectors import WorkspaceSelector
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
    def get_locked_workspace(*, workspace):
        locked = WorkspaceSelector.get_for_update(workspace_id=workspace.pk)
        if locked is None:
            raise NotFound("Workspace not found.")
        return locked

    @staticmethod
    def require_management(*, workspace, user):
        membership = CampaignPermission.get_membership(workspace_id=workspace.pk, user=user)
        CampaignPermission.require_management(membership=membership)
        return membership

    @staticmethod
    def require_admin(*, workspace, user):
        membership = CampaignPermission.get_membership(workspace_id=workspace.pk, user=user)
        CampaignPermission.require_admin(membership=membership)
        return membership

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

    @classmethod
    def lock_campaign_scope(cls, *, workspace, campaign_id, include_archived=False, new_client_id=None):
        reference = CampaignSelector.get_by_id(workspace=workspace, campaign_id=campaign_id, include_archived=include_archived)
        if reference is None:
            raise NotFound("Campaign not found.")
        client_ids = {value for value in (reference.client_id, new_client_id) if value is not None}
        for client_id in sorted(client_ids, key=str):
            client = ClientSelector.get_for_update(workspace=workspace, client_id=client_id, include_archived=True)
            if client is None:
                raise ValidationError({"client_id": "Client not found in this workspace."})
            if client_id == new_client_id and client.is_archived:
                raise ValidationError({"client_id": "Active client not found in this workspace."})
        campaign = cls.get_locked_campaign(workspace=workspace, campaign_id=campaign_id, include_archived=include_archived)
        if campaign.client_id != reference.client_id:
            raise ValidationError({"campaign": "Campaign client has changed. Please retry."})
        return campaign

    @staticmethod
    def validate_client_reassignment(*, workspace, campaign, client_id):
        if campaign.client_id == client_id:
            return
        from campaignflow.approvals.models import ApprovalRequest
        if ApprovalRequest.objects.filter(workspace_id=workspace.pk, campaign_id=campaign.pk).exists():
            raise ValidationError({"client_id": "Cannot change the client of a campaign with approval history."})
        from campaignflow.media.selectors import MediaSelector
        if MediaSelector.campaign_has_media_history(workspace.pk, campaign.pk):
            raise ValidationError({"client_id": "Cannot change the client of a campaign with media history."})
        from campaignflow.imports.selectors import ImportSelector
        if ImportSelector.campaign_has_import_history(workspace.pk, campaign.pk):
            raise ValidationError({"client_id": "Cannot change the client of a campaign with import history."})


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
        workspace = cls.get_locked_workspace(workspace=workspace)
        cls.require_management(workspace=workspace, user=user)
        cls.validate_fields(data=data, allowed_fields=cls.CREATE_FIELDS)
        cls.validate_client(workspace=workspace, client_id=data.get("client_id"))

        campaign = Campaign(workspace=workspace, created_by=user, status=Campaign.Status.DRAFT, **data)

        cls.validate_campaign(campaign)
        campaign.save()

        return campaign

    @classmethod
    @transaction.atomic
    def update_campaign(cls, *, workspace, campaign_id, user, data):
        workspace = cls.get_locked_workspace(workspace=workspace)
        cls.require_management(workspace=workspace, user=user)
        cls.validate_fields(data=data, allowed_fields=cls.UPDATE_FIELDS)
        campaign = cls.lock_campaign_scope(workspace=workspace, campaign_id=campaign_id, new_client_id=data.get("client_id"))
        if "client_id" in data:
            cls.validate_client_reassignment(workspace=workspace, campaign=campaign, client_id=data["client_id"])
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
    def change_status(cls, *, workspace, campaign_id, user, new_status):
        workspace = cls.get_locked_workspace(workspace=workspace)
        cls.require_management(workspace=workspace, user=user)
        campaign = cls.lock_campaign_scope(workspace=workspace, campaign_id=campaign_id)
        if campaign.status == new_status:
            return campaign

        cls.validate_status_transition(current_status=campaign.status, new_status=new_status)

        campaign.status = new_status
        cls.validate_campaign(campaign)
        campaign.save(update_fields=["status", "updated_at"])

        return campaign

    @classmethod
    @transaction.atomic
    def archive_campaign(cls, *, workspace, campaign_id, user):
        from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService

        workspace = cls.get_locked_workspace(workspace=workspace)
        cls.require_admin(workspace=workspace, user=user)
        campaign = cls.lock_campaign_scope(workspace=workspace, campaign_id=campaign_id, include_archived=True)

        if not campaign.is_archived:
            campaign.is_archived = True
            campaign.archived_at = timezone.now()
            campaign.save(update_fields=["is_archived", "archived_at", "updated_at"])

        ApprovalLifecycleService.handle_campaign_archived(
            workspace=workspace,
            campaign=campaign,
            user=user,
        )

        return campaign
