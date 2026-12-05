import uuid
from django.conf import settings
from django.db import models


class Client(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="clients")
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_clients")
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["workspace", "is_archived", "name", "id"])]
        constraints = [models.CheckConstraint(condition=models.Q(is_archived=True, archived_at__isnull=False) | models.Q(is_archived=False, archived_at__isnull=True), name="client_archive_consistency")]

    def __str__(self):
        return self.name
