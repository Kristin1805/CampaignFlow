import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Client(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="clients", db_index=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_clients")
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

        indexes = [
            models.Index(fields=["workspace", "is_archived", "name", "id"], name="client_ws_archive_name_idx"),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(is_archived=True, archived_at__isnull=False) | models.Q(is_archived=False, archived_at__isnull=True),
                name="client_archive_consistency",
            ),
            models.CheckConstraint(
                condition=~models.Q(name=""),
                name="client_name_not_empty",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.name or not self.name.strip():
            errors["name"] = "Client name cannot be empty."

        if self.is_archived and self.archived_at is None:
            errors["archived_at"] = "Archived clients must have an archive date."

        if not self.is_archived and self.archived_at is not None:
            errors["archived_at"] = "Active clients cannot have an archive date."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.name