from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from .models import Client
from .selectors import ClientSelector
from .permissions import ClientPermission


class ClientService:
    @staticmethod
    def save(client, data):
        if set(data) - {"name", "description"}:
            raise ValidationError("Unsupported client fields.")
        for field, value in data.items():
            setattr(client, field, value)
        try:
            client.full_clean()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
        client.save()
        return client

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace, user, data):
        membership = ClientPermission.get_membership(workspace_id=workspace.pk, user=user)
        ClientPermission.require_management(membership=membership)
        return cls.save(Client(workspace=workspace, created_by=user), data)

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace, user, client_id, data):
        membership = ClientPermission.get_membership(workspace_id=workspace.pk, user=user)
        ClientPermission.require_management(membership=membership)
        client = ClientSelector.get_by_id(workspace=workspace, client_id=client_id, lock=True)
        if client is None:
            raise NotFound("Client not found.")
        return cls.save(client, data)

    @staticmethod
    @transaction.atomic
    def set_archived(*, workspace, user, client_id, archived):
        membership = ClientPermission.get_membership(workspace_id=workspace.pk, user=user)
        ClientPermission.require_management(membership=membership)
        client = ClientSelector.get_by_id(workspace=workspace, client_id=client_id, include_archived=True, lock=True)
        if client is None:
            raise NotFound("Client not found.")
        if archived and client.campaigns.filter(is_archived=False).exists():
            raise ValidationError("Archive active campaigns before archiving this client.")
        if client.is_archived != archived:
            client.is_archived = archived
            client.archived_at = timezone.now() if archived else None
            client.save(update_fields=["is_archived", "archived_at", "updated_at"])
        return client
