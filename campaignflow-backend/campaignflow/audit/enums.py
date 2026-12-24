from django.db import models


class AuditAction(models.TextChoices):
    CREATED = "created", "Created"
    UPDATED = "updated", "Updated"
    DELETED = "deleted", "Deleted"
    ARCHIVED = "archived", "Archived"
    RESTORED = "restored", "Restored"
    ACTIVATED = "activated", "Activated"
    DEACTIVATED = "deactivated", "Deactivated"
    STATUS_CHANGED = "status_changed", "Status changed"
    ROLE_CHANGED = "role_changed", "Role changed"
    DECISION_RECORDED = "decision_recorded", "Decision recorded"
    VERSION_CREATED = "version_created", "Version created"
    MOVED_OUT = "moved_out", "Moved out of scope"
    MOVED_IN = "moved_in", "Moved into scope"
    EXPORTED = "exported", "Audit log exported"


class AuditSource(models.TextChoices):
    API = "api", "API"
    ADMIN = "admin", "Django admin"
    SYSTEM = "system", "System / unattributed"
    JOB = "job", "Background job"
    COMMAND = "command", "Management command"
