from django.db import models


class CommentTargetType(models.TextChoices):
    CONTENT = "content", "Content item"
    DOCUMENT = "document", "Document"


class CommentVisibility(models.TextChoices):
    INTERNAL = "internal", "Internal"
    CLIENT = "client", "Client review"


class CommentThreadStatus(models.TextChoices):
    OPEN = "open", "Open"
    RESOLVED = "resolved", "Resolved"


class CommentAnchorType(models.TextChoices):
    GENERAL = "general", "General"
    CONTENT_FIELD = "content_field", "Content field"
    DOCUMENT_SECTION = "document_section", "Document section"
    DOCUMENT_CELL = "document_cell", "Document table cell"


class CommentContentField(models.TextChoices):
    TITLE = "title", "Title"
    TOPIC = "topic", "Topic"
    DESCRIPTION = "description", "Description"
    COPY = "copy", "Caption"
    CREATIVE_INSTRUCTIONS = "creative_instructions", "Visual concept"
    CTA = "cta", "Call to action"
    DESTINATION_URL = "destination_url", "Destination URL"
    UTM_URL = "utm_url", "UTM URL"