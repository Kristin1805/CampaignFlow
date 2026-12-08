from collections.abc import Mapping

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from .models import Client
from .selectors import ClientSelector
from .permissions import ClientPermission


class ClientService:
    CREATE_FIELDS = frozenset({"name", "description"})
    UPDATE_FIELDS = frozenset({"name", "description"})

    @staticmethod
    def validate_fields(*, data, allowed_fields):
        if not isinstance(data, Mapping):
            raise ValidationError("Client data must be an object.")

        unsupported_fields = set(data) - allowed_fields

        if unsupported_fields:
            raise ValidationError({field: "Unsupported client field." for field in sorted(unsupported_fields)})

    @staticmethod
    def validate_client(client):
        try:
            client.full_clean()
        except DjangoValidationError as exc:
            raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc

    @staticmethod
    def require_management(*, workspace, user):
        membership = ClientPermission.get_membership(workspace_id=workspace.pk, user=user)
        ClientPermission.require_management(membership=membership)
        return membership

    @staticmethod
    def get_locked_client(*, workspace, client_id, include_archived=False):
        client = ClientSelector.get_for_update(workspace=workspace, client_id=client_id, include_archived=include_archived)

        if client is None:
            raise NotFound("Client not found.")

        return client

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace, user, data):
        cls.require_management(workspace=workspace, user=user)
        cls.validate_fields(data=data, allowed_fields=cls.CREATE_FIELDS)

        client = Client(workspace=workspace, created_by=user, **data)

        cls.validate_client(client)
        client.save(force_insert=True)

        return client

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace, user, client_id, data):
        cls.require_management(workspace=workspace, user=user)
        cls.validate_fields(data=data, allowed_fields=cls.UPDATE_FIELDS)

        client = cls.get_locked_client(workspace=workspace, client_id=client_id)
        changed_fields = []

        for field, value in data.items():
            if getattr(client, field) != value:
                setattr(client, field, value)
                changed_fields.append(field)

        if not changed_fields:
            return client

        cls.validate_client(client)
        client.save(update_fields=[*changed_fields, "updated_at"])

        return client

    @classmethod
    @transaction.atomic
    def set_archived(cls, *, workspace, user, client_id, archived):
        cls.require_management(workspace=workspace, user=user)

        if not isinstance(archived, bool):
            raise ValidationError({"archived": "Must be a boolean."})

        client = cls.get_locked_client(workspace=workspace, client_id=client_id, include_archived=True)

        if client.is_archived == archived:
            return client

        if archived and client.campaigns.filter(is_archived=False).exists():
            raise ValidationError("Archive active campaigns before archiving this client.")

        client.is_archived = archived
        client.archived_at = timezone.now() if archived else None

        cls.validate_client(client)
        client.save(update_fields=["is_archived", "archived_at", "updated_at"])

        return client