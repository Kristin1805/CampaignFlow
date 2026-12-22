from django.db import models


class MediaKind(models.TextChoices):
    IMAGE = "image", "Image"
    VIDEO = "video", "Video"
    DOCUMENT = "document", "Document"


class PreviewStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    PROCESSING = "processing", "Processing"
    READY = "ready", "Ready"
    FAILED = "failed", "Failed"
    NOT_REQUIRED = "not_required", "Not required"


class MappingStatus(models.TextChoices):
    MAPPED = "mapped", "Mapped"
    UNMATCHED = "unmatched", "Unmatched"
    CONFLICT = "conflict", "Conflict"
    ALREADY_MAPPED = "already_mapped", "Already mapped"
