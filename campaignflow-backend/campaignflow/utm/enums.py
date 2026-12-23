from django.db import models


class UTMNamingConvention(models.TextChoices):
    PRESERVE = "preserve", "Preserve case"
    LOWERCASE = "lowercase", "Lowercase"
    SLUG = "slug", "Lowercase underscore slug"


class UTMVersionAction(models.TextChoices):
    GENERATED = "generated", "Generated"
    ARCHIVED = "archived", "Archived"
    RESTORED = "restored", "Restored"
    APPLIED = "applied", "Applied to content"
