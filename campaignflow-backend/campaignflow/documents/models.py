import uuid
from datetime import date

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models

from campaignflow.documents.constants import (
    TEMPLATE_SCHEMA_VERSION, MAX_TABLE_COLUMNS,
    TABLE_PAGE_SIZE, TABLE_MAX_PAGE_SIZE,
)
from campaignflow.documents.enums import (
    DocumentTemplateCategory, DocumentTemplateStatus,
    DocumentStatus,
)
from campaignflow.documents.storage import (
    task_attachment_storage, task_attachment_upload_to,
)
from campaignflow.documents.validators import validate_template_structure


class TaskAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    task = models.ForeignKey(
        "tasks.Task", on_delete=models.CASCADE,
        related_name="attachments", db_index=False,
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="task_attachments", db_index=False,
    )

    file = models.FileField(
        storage=task_attachment_storage,
        upload_to=task_attachment_upload_to,
        max_length=500,
    )

    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=150)
    file_size = models.PositiveBigIntegerField()

    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(
                fields=["task", "is_deleted", "created_at"],
                name="task_attachment_active_idx",
            ),
            models.Index(
                fields=["uploaded_by", "created_at"],
                name="task_attachment_uploader_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(is_deleted=True, deleted_at__isnull=False)
                    | models.Q(is_deleted=False, deleted_at__isnull=True)
                ),
                name="task_attachment_delete_check",
            ),
        ]

    def __str__(self):
        return self.original_filename


def default_template_structure():
    return {
        "schema_version": TEMPLATE_SCHEMA_VERSION,
        "sections": [],
    }


class DocumentTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    workspace = models.ForeignKey(
        "organization.Workspace", on_delete=models.CASCADE,
        related_name="document_templates", db_index=False,
    )

    name = models.CharField(max_length=255)
    code = models.SlugField(max_length=100)
    description = models.TextField(blank=True, default="")

    category = models.CharField(
        max_length=30, choices=DocumentTemplateCategory.choices,
        default=DocumentTemplateCategory.CUSTOM,
    )

    is_system = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)

    draft_structure = models.JSONField(
        default=default_template_structure,
        validators=[validate_template_structure],
    )

    latest_version = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_document_templates",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="updated_document_templates",
    )

    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["workspace", "code"],
                name="unique_workspace_template_code",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(is_archived=True, archived_at__isnull=False)
                    | models.Q(is_archived=False, archived_at__isnull=True)
                ),
                name="document_template_archive_check",
            ),
        ]

        indexes = [
            models.Index(
                fields=["workspace", "is_archived", "category"],
                name="doc_template_category_idx",
            ),
            models.Index(
                fields=["workspace", "is_system"],
                name="doc_template_system_idx",
            ),
            models.Index(
                fields=["workspace", "is_archived", "name", "id"],
                name="doc_template_listing_idx",
            ),
        ]

    @property
    def status(self):
        if self.is_archived:
            return DocumentTemplateStatus.ARCHIVED

        if self.latest_version > 0:
            return DocumentTemplateStatus.PUBLISHED

        return DocumentTemplateStatus.DRAFT

    def __str__(self):
        return self.name


class DocumentTemplateVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    template = models.ForeignKey(
        DocumentTemplate, on_delete=models.PROTECT,
        related_name="versions", db_index=False,
    )

    version = models.PositiveIntegerField()

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    category = models.CharField(
        max_length=30,
        choices=DocumentTemplateCategory.choices,
    )

    structure = models.JSONField(
        validators=[validate_template_structure],
    )

    change_summary = models.TextField(blank=True, default="")

    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="published_document_template_versions",
    )

    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]

        constraints = [
            models.UniqueConstraint(
                fields=["template", "version"],
                name="unique_document_template_version",
            ),
            models.CheckConstraint(
                condition=models.Q(version__gte=1),
                name="positive_document_template_version",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(
                "Published template versions cannot be modified.",
            )

        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(
            "Published template versions cannot be deleted.",
        )

    def __str__(self):
        return f"{self.template_id} v{self.version}"


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    campaign = models.ForeignKey(
        "campaigns.Campaign", on_delete=models.CASCADE,
        related_name="documents", db_index=False,
    )

    template_version = models.ForeignKey(
        DocumentTemplateVersion, on_delete=models.PROTECT,
        null=True, blank=True, related_name="documents",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    category = models.CharField(
        max_length=30, choices=DocumentTemplateCategory.choices,
        default=DocumentTemplateCategory.CUSTOM,
    )

    structure_snapshot = models.JSONField(
        default=default_template_structure,
        validators=[validate_template_structure],
    )

    content = models.JSONField(default=dict, blank=True)

    owner = models.ForeignKey(
        "organization.WorkspaceMember", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="owned_documents",
        db_index=False,
    )

    status = models.CharField(
        max_length=30, choices=DocumentStatus.choices,
        default=DocumentStatus.DRAFT,
    )

    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)

    revision = models.PositiveBigIntegerField(default=1)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="created_documents",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="updated_documents",
    )

    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(
                fields=["campaign", "is_archived", "status"],
                name="document_campaign_status_idx",
            ),
            models.Index(
                fields=["campaign", "category"],
                name="document_campaign_cat_idx",
            ),
            models.Index(
                fields=["owner", "status"],
                name="document_owner_status_idx",
            ),
            models.Index(
                fields=["campaign", "is_archived", "-created_at", "-id"],
                name="document_campaign_created_idx",
            ),
            models.Index(
                fields=["campaign", "period_start", "period_end"],
                condition=models.Q(is_archived=False),
                name="document_campaign_period_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(is_archived=True, archived_at__isnull=False)
                    | models.Q(is_archived=False, archived_at__isnull=True)
                ),
                name="document_archive_consistency",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(period_start__isnull=True, period_end__isnull=True)
                    | models.Q(
                        period_start__isnull=False,
                        period_end__isnull=False,
                        period_end__gte=models.F("period_start"),
                    )
                ),
                name="document_valid_period",
            ),
            models.CheckConstraint(
                condition=models.Q(revision__gte=1),
                name="document_revision_positive",
            ),
        ]

    @property
    def workspace(self):
        return self.campaign.workspace

    @property
    def workspace_id(self):
        return self.campaign.workspace_id

    def clean(self):
        super().clean()

        from campaignflow.documents.validators import validate_document_content

        errors = {}

        if (self.period_start is None) != (self.period_end is None):
            errors["period_end"] = "Both reporting period dates are required."

        elif self.period_start is not None and self.period_end is not None:
            if self.period_start > self.period_end:
                errors["period_end"] = "End date cannot be before start date."

            elif self.period_end == date.max:
                errors["period_end"] = "End date exceeds the supported date range."

        if self.campaign_id:
            try:
                workspace_id = self.campaign.workspace_id

            except ObjectDoesNotExist:
                errors["campaign"] = "Campaign does not exist."

            else:
                if self.template_version_id:
                    try:
                        template_workspace_id = (
                            self.template_version.template.workspace_id
                        )

                        if template_workspace_id != workspace_id:
                            errors["template_version"] = (
                                "Template version does not belong to this workspace."
                            )

                    except ObjectDoesNotExist:
                        errors["template_version"] = "Template version does not exist."

                if self.owner_id:
                    try:
                        owner = self.owner

                        if owner.workspace_id != workspace_id:
                            errors["owner"] = (
                                "Owner does not belong to this workspace."
                            )

                        elif owner.role == "guest":
                            errors["owner"] = "Guests cannot own documents."

                    except ObjectDoesNotExist:
                        errors["owner"] = "Document owner does not exist."

        try:
            validate_document_content(
                structure=self.structure_snapshot,
                content=self.content,
            )

        except ValidationError as exc:
            errors["content"] = exc.messages

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class DocumentTable(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    document = models.ForeignKey(
        Document, on_delete=models.CASCADE,
        related_name="tables", db_index=False,
    )

    section_id = models.CharField(max_length=100)

    columns = models.JSONField(default=list, blank=True)
    settings = models.JSONField(default=dict, blank=True)

    schema_revision = models.PositiveBigIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["document", "section_id"],
                name="unique_document_table_section",
            ),
            models.CheckConstraint(
                condition=models.Q(schema_revision__gte=1),
                name="doc_table_schema_rev_positive",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.section_id:
            errors["section_id"] = "Section identifier is required."

        if not isinstance(self.columns, list):
            errors["columns"] = "Columns must be a list."

        elif len(self.columns) > MAX_TABLE_COLUMNS:
            errors["columns"] = (
                f"A table cannot contain more than {MAX_TABLE_COLUMNS} columns."
            )

        else:
            column_ids = set()

            for column in self.columns:
                if not isinstance(column, dict):
                    errors["columns"] = "Each column must be an object."
                    break

                column_id = column.get("id")

                if not isinstance(column_id, str) or not column_id:
                    errors["columns"] = "Each column must have a valid identifier."
                    break

                if column_id in column_ids:
                    errors["columns"] = "Column identifiers must be unique."
                    break

                column_ids.add(column_id)

        if not isinstance(self.settings, dict):
            errors["settings"] = "Table settings must be an object."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.document_id}: {self.section_id}"


class DocumentTableRow(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    table = models.ForeignKey(
        DocumentTable, on_delete=models.CASCADE,
        related_name="rows", db_index=False,
    )

    position = models.PositiveBigIntegerField()

    values = models.JSONField(default=dict, blank=True)

    revision = models.PositiveBigIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]

        indexes = [
            models.Index(
                fields=["table", "position", "id"],
                name="doc_table_row_order_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(revision__gte=1),
                name="doc_table_row_rev_positive",
            ),
        ]

    def clean(self):
        super().clean()

        from campaignflow.documents.validators import DocumentTableValidator

        if not isinstance(self.values, dict):
            raise ValidationError({
                "values": "Row values must be an object.",
            })

        if not self.table_id:
            return

        try:
            columns = self.table.columns

        except ObjectDoesNotExist as exc:
            raise ValidationError({
                "table": "Document table does not exist.",
            }) from exc

        try:
            DocumentTableValidator.validate_row(
                columns=columns,
                values=self.values,
            )

        except ValidationError as exc:
            raise ValidationError({
                "values": exc.messages,
            }) from exc

    def __str__(self):
        return str(self.id)


class DocumentTablePreference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    table = models.ForeignKey(
        DocumentTable, on_delete=models.CASCADE,
        related_name="preferences", db_index=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="document_table_preferences",
    )

    visible_columns = models.JSONField(default=list, blank=True)
    column_order = models.JSONField(default=list, blank=True)
    column_widths = models.JSONField(default=dict, blank=True)

    sorting = models.JSONField(default=list, blank=True)
    filters = models.JSONField(default=list, blank=True)

    page_size = models.PositiveSmallIntegerField(default=TABLE_PAGE_SIZE)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["table", "user"],
                name="unique_doc_table_user_pref",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    page_size__gte=1,
                    page_size__lte=TABLE_MAX_PAGE_SIZE,
                ),
                name="doc_table_pref_page_size_check",
            ),
        ]

    def clean(self):
        super().clean()

        errors = {}

        list_fields = (
            "visible_columns",
            "column_order",
            "sorting",
            "filters",
        )

        for field_name in list_fields:
            if not isinstance(getattr(self, field_name), list):
                errors[field_name] = "Value must be a list."

        if not isinstance(self.column_widths, dict):
            errors["column_widths"] = "Column widths must be an object."

        if (
            not isinstance(self.page_size, int)
            or isinstance(self.page_size, bool)
            or not 1 <= self.page_size <= TABLE_MAX_PAGE_SIZE
        ):
            errors["page_size"] = (
                f"Page size must be between 1 and {TABLE_MAX_PAGE_SIZE}."
            )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.table_id}: {self.user_id}"