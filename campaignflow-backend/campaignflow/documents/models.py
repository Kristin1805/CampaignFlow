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
    DocumentTemplateCategory, DocumentTemplateStatus, DocumentStatus,
    DocumentVersionStorageType, DocumentVersionOperationType,
    DocumentVersionEntityType, DocumentVersionChangeType,
)
from campaignflow.documents.storage import (
    task_attachment_storage, task_attachment_upload_to,
)
from campaignflow.documents.validators import validate_template_structure


class TaskAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    task = models.ForeignKey("tasks.Task", on_delete=models.CASCADE, related_name="attachments", db_index=False)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="task_attachments", db_index=False)

    file = models.FileField(storage=task_attachment_storage, upload_to=task_attachment_upload_to, max_length=500)

    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=150)
    file_size = models.PositiveBigIntegerField()

    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(fields=["task", "is_deleted", "created_at"], name="task_attachment_active_idx"),
            models.Index(fields=["uploaded_by", "created_at"], name="task_attachment_uploader_idx"),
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

    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="document_templates", db_index=False)

    name = models.CharField(max_length=255)
    code = models.SlugField(max_length=100)
    description = models.TextField(blank=True, default="")

    category = models.CharField(max_length=30, choices=DocumentTemplateCategory.choices, default=DocumentTemplateCategory.CUSTOM)

    is_system = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)

    draft_structure = models.JSONField(default=default_template_structure, validators=[validate_template_structure])

    latest_version = models.PositiveIntegerField(default=0)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_document_templates")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_document_templates")

    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

        constraints = [
            models.UniqueConstraint(fields=["workspace", "code"], name="unique_workspace_template_code"),
            models.CheckConstraint(
                condition=(
                    models.Q(is_archived=True, archived_at__isnull=False)
                    | models.Q(is_archived=False, archived_at__isnull=True)
                ),
                name="document_template_archive_check",
            ),
        ]

        indexes = [
            models.Index(fields=["workspace", "is_archived", "category"], name="doc_template_category_idx"),
            models.Index(fields=["workspace", "is_system"], name="doc_template_system_idx"),
            models.Index(fields=["workspace", "is_archived", "name", "id"], name="doc_template_listing_idx"),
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

    template = models.ForeignKey(DocumentTemplate, on_delete=models.PROTECT, related_name="versions", db_index=False)

    version = models.PositiveIntegerField()

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    category = models.CharField(max_length=30, choices=DocumentTemplateCategory.choices)

    structure = models.JSONField(validators=[validate_template_structure])

    change_summary = models.TextField(blank=True, default="")

    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="published_document_template_versions")

    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]

        constraints = [
            models.UniqueConstraint(fields=["template", "version"], name="unique_document_template_version"),
            models.CheckConstraint(condition=models.Q(version__gte=1), name="positive_document_template_version"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Published template versions cannot be modified.")

        kwargs["force_insert"] = True
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Published template versions cannot be deleted.")

    def __str__(self):
        return f"{self.template_id} v{self.version}"


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    campaign = models.ForeignKey("campaigns.Campaign", on_delete=models.CASCADE, related_name="documents", db_index=False)

    template_version = models.ForeignKey(DocumentTemplateVersion, on_delete=models.PROTECT, null=True, blank=True, related_name="documents")

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    category = models.CharField(max_length=30, choices=DocumentTemplateCategory.choices, default=DocumentTemplateCategory.CUSTOM)

    structure_snapshot = models.JSONField(default=default_template_structure, validators=[validate_template_structure])

    content = models.JSONField(default=dict, blank=True)

    owner = models.ForeignKey("organization.WorkspaceMember", on_delete=models.SET_NULL, null=True, blank=True, related_name="owned_documents", db_index=False)

    status = models.CharField(max_length=30, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT)

    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)

    revision = models.PositiveBigIntegerField(default=1)
    latest_version = models.PositiveBigIntegerField(default=0)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_documents")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_documents")

    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

        indexes = [
            models.Index(fields=["campaign", "is_archived", "status"], name="document_campaign_status_idx"),
            models.Index(fields=["campaign", "category"], name="document_campaign_cat_idx"),
            models.Index(fields=["owner", "status"], name="document_owner_status_idx"),
            models.Index(fields=["campaign", "is_archived", "-created_at", "-id"], name="document_campaign_created_idx"),
            models.Index(fields=["campaign", "period_start", "period_end"], condition=models.Q(is_archived=False), name="document_campaign_period_idx"),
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
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="document_revision_positive"),
            models.CheckConstraint(condition=models.Q(latest_version__gte=0), name="document_latest_ver_positive"),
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
                        template_workspace_id = self.template_version.template.workspace_id

                        if template_workspace_id != workspace_id:
                            errors["template_version"] = "Template version does not belong to this workspace."

                    except ObjectDoesNotExist:
                        errors["template_version"] = "Template version does not exist."

                if self.owner_id:
                    try:
                        owner = self.owner

                        if owner.workspace_id != workspace_id:
                            errors["owner"] = "Owner does not belong to this workspace."

                        elif owner.role == "guest":
                            errors["owner"] = "Guests cannot own documents."

                    except ObjectDoesNotExist:
                        errors["owner"] = "Document owner does not exist."

        try:
            validate_document_content(structure=self.structure_snapshot, content=self.content)

        except ValidationError as exc:
            errors["content"] = exc.messages

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return self.title


class DocumentTable(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="tables", db_index=False)

    section_id = models.CharField(max_length=100)

    columns = models.JSONField(default=list, blank=True)
    settings = models.JSONField(default=dict, blank=True)

    schema_revision = models.PositiveBigIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["document", "section_id"], name="unique_document_table_section"),
            models.CheckConstraint(condition=models.Q(schema_revision__gte=1), name="doc_table_schema_rev_positive"),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.section_id:
            errors["section_id"] = "Section identifier is required."

        if not isinstance(self.columns, list):
            errors["columns"] = "Columns must be a list."

        elif len(self.columns) > MAX_TABLE_COLUMNS:
            errors["columns"] = f"A table cannot contain more than {MAX_TABLE_COLUMNS} columns."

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

    table = models.ForeignKey(DocumentTable, on_delete=models.CASCADE, related_name="rows", db_index=False)

    position = models.PositiveBigIntegerField()

    values = models.JSONField(default=dict, blank=True)

    revision = models.PositiveBigIntegerField(default=1)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]

        indexes = [
            models.Index(fields=["table", "position", "id"], name="doc_table_row_order_idx"),
        ]

        constraints = [
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="doc_table_row_rev_positive"),
        ]

    def clean(self):
        super().clean()

        from campaignflow.documents.validators import DocumentTableValidator

        if not isinstance(self.values, dict):
            raise ValidationError({"values": "Row values must be an object."})

        if not self.table_id:
            return

        try:
            columns = self.table.columns

        except ObjectDoesNotExist as exc:
            raise ValidationError({
                "table": "Document table does not exist.",
            }) from exc

        try:
            DocumentTableValidator.validate_row(columns=columns, values=self.values)

        except ValidationError as exc:
            raise ValidationError({"values": exc.messages}) from exc

    def __str__(self):
        return str(self.id)


class DocumentTablePreference(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    table = models.ForeignKey(DocumentTable, on_delete=models.CASCADE, related_name="preferences", db_index=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="document_table_preferences")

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
            models.UniqueConstraint(fields=["table", "user"], name="unique_doc_table_user_pref"),
            models.CheckConstraint(condition=models.Q(page_size__gte=1, page_size__lte=TABLE_MAX_PAGE_SIZE), name="doc_table_pref_page_size_check"),
        ]

    def clean(self):
        super().clean()

        errors = {}

        list_fields = ("visible_columns", "column_order", "sorting", "filters")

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
            errors["page_size"] = f"Page size must be between 1 and {TABLE_MAX_PAGE_SIZE}."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.table_id}: {self.user_id}"


class ImmutableHistoryQuerySet(models.QuerySet):

    def update(self, **kwargs):
        raise ValidationError("Document history records cannot be modified.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Document history records cannot be modified.")

    def delete(self):
        raise ValidationError("Document history records cannot be deleted.")

    def bulk_create(self, objs, batch_size=None, ignore_conflicts=False, update_conflicts=False, update_fields=None, unique_fields=None):
        if ignore_conflicts or update_conflicts:
            raise ValidationError("Conflict handling is not allowed for document history records.")

        return super().bulk_create(objs, batch_size=batch_size)


class ImmutableHistoryModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    objects = ImmutableHistoryQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Document history records cannot be modified.")

        if kwargs.get("force_update") or kwargs.get("update_fields") is not None:
            raise ValidationError("Document history records cannot be modified.")

        kwargs["force_insert"] = True

        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Document history records cannot be deleted.")


class DocumentVersion(ImmutableHistoryModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions", db_index=False)

    version_number = models.PositiveBigIntegerField()

    document_revision = models.PositiveBigIntegerField()

    storage_type = models.CharField(max_length=20, choices=DocumentVersionStorageType.choices)

    operation_type = models.CharField(max_length=50, choices=DocumentVersionOperationType.choices)

    summary = models.CharField(max_length=500, blank=True, default="")
    description = models.TextField(blank=True, default="")

    change_count = models.PositiveBigIntegerField(default=0)

    schema_version = models.PositiveIntegerField(default=1)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="created_document_versions", db_index=False)

    restored_from = models.ForeignKey("self", on_delete=models.RESTRICT, null=True, blank=True, related_name="restored_versions")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]

        constraints = [
            models.UniqueConstraint(fields=["document", "version_number"], name="unique_document_history_version"),
            models.CheckConstraint(condition=models.Q(version_number__gte=1), name="doc_version_number_positive"),
            models.CheckConstraint(condition=models.Q(document_revision__gte=1), name="doc_version_revision_positive"),
            models.CheckConstraint(condition=models.Q(schema_version__gte=1), name="doc_version_schema_positive"),
            models.CheckConstraint(condition=models.Q(storage_type__in=DocumentVersionStorageType.values), name="doc_version_storage_valid"),
            models.CheckConstraint(condition=models.Q(operation_type__in=DocumentVersionOperationType.values), name="doc_version_operation_valid"),
            models.CheckConstraint(
                condition=(
                    models.Q(version_number__gt=1)
                    | models.Q(storage_type=DocumentVersionStorageType.SNAPSHOT)
                ),
                name="doc_version_initial_snapshot",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(restored_from__isnull=True)
                    | ~models.Q(id=models.F("restored_from_id"))
                ),
                name="doc_version_not_self_restore",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(operation_type=DocumentVersionOperationType.RESTORE_VERSION, restored_from__isnull=False)
                    | (~models.Q(operation_type=DocumentVersionOperationType.RESTORE_VERSION) & models.Q(restored_from__isnull=True))
                ),
                name="doc_version_restore_source",
            ),
        ]

        indexes = [
            models.Index(fields=["document", "storage_type", "-version_number"], name="doc_version_storage_idx"),
            models.Index(fields=["document", "operation_type", "-version_number"], name="doc_version_operation_idx"),
            models.Index(fields=["document", "created_by", "-version_number"], name="doc_version_author_idx"),
            models.Index(fields=["document", "-created_at", "-version_number"], name="doc_version_created_idx"),
        ]

    @property
    def workspace_id(self):
        return self.document.workspace_id

    @property
    def is_snapshot(self):
        return self.storage_type == DocumentVersionStorageType.SNAPSHOT

    @property
    def is_delta(self):
        return self.storage_type == DocumentVersionStorageType.DELTA

    def clean(self):
        super().clean()

        errors = {}

        if self.version_number is not None and self.version_number < 1:
            errors["version_number"] = "Version number must be positive."

        if self.version_number == 1 and not self.is_snapshot:
            errors["storage_type"] = "The initial document version must be a snapshot."

        if self.document_revision is not None and self.document_revision < 1:
            errors["document_revision"] = "Document revision must be positive."

        if self.schema_version is not None and self.schema_version < 1:
            errors["schema_version"] = "History schema version must be positive."

        if self.is_delta and self.change_count == 0:
            errors["change_count"] = "A delta version must contain at least one change."

        if self.operation_type == DocumentVersionOperationType.RESTORE_VERSION:
            if not self.restored_from_id:
                errors["restored_from"] = "A restoration source is required."

        elif self.restored_from_id:
            errors["restored_from"] = "Only restoration versions can have a restoration source."

        if self.restored_from_id:
            if self.restored_from_id == self.id:
                errors["restored_from"] = "A version cannot restore itself."

            else:
                try:
                    source = self.restored_from

                except ObjectDoesNotExist:
                    errors["restored_from"] = "Restoration source does not exist."

                else:
                    if source.document_id != self.document_id:
                        errors["restored_from"] = "Restoration source must belong to the same document."

                    elif self.version_number is not None and source.version_number >= self.version_number:
                        errors["restored_from"] = "Restoration source must be an earlier version."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.document_id} v{self.version_number}"


class DocumentVersionSnapshot(ImmutableHistoryModel):
    version = models.OneToOneField(DocumentVersion, on_delete=models.CASCADE, related_name="snapshot")

    metadata = models.JSONField(default=dict)
    structure = models.JSONField(default=default_template_structure)
    content = models.JSONField(default=dict)

    table_count = models.PositiveIntegerField(default=0)
    row_count = models.PositiveBigIntegerField(default=0)

    payload_size = models.PositiveBigIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()

        errors = {}

        for field_name in ("metadata", "structure", "content"):
            if not isinstance(getattr(self, field_name), dict):
                errors[field_name] = "Value must be an object."

        if self.version_id:
            try:
                version = self.version

            except ObjectDoesNotExist:
                errors["version"] = "Document version does not exist."

            else:
                if not version.is_snapshot:
                    errors["version"] = "Snapshot data requires a snapshot version."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"Snapshot: {self.version_id}"


class DocumentVersionSnapshotTable(ImmutableHistoryModel):
    snapshot = models.ForeignKey(DocumentVersionSnapshot, on_delete=models.CASCADE, related_name="tables", db_index=False)

    table_id = models.UUIDField()

    section_id = models.CharField(max_length=100)

    columns = models.JSONField(default=list)
    settings = models.JSONField(default=dict)

    schema_revision = models.PositiveBigIntegerField()

    row_count = models.PositiveBigIntegerField(default=0)

    original_created_at = models.DateTimeField(null=True, blank=True)
    original_updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["section_id", "table_id"]

        constraints = [
            models.UniqueConstraint(fields=["snapshot", "table_id"], name="unique_doc_snapshot_table"),
            models.UniqueConstraint(fields=["snapshot", "section_id"], name="unique_doc_snapshot_section"),
            models.CheckConstraint(condition=models.Q(schema_revision__gte=1), name="doc_snap_table_rev_positive"),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not self.section_id:
            errors["section_id"] = "Section identifier is required."

        if not isinstance(self.columns, list):
            errors["columns"] = "Columns must be a list."

        if not isinstance(self.settings, dict):
            errors["settings"] = "Table settings must be an object."

        if self.schema_revision is not None and self.schema_revision < 1:
            errors["schema_revision"] = "Schema revision must be positive."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.snapshot_id}: {self.section_id}"


class DocumentVersionSnapshotRow(ImmutableHistoryModel):
    snapshot_table = models.ForeignKey(DocumentVersionSnapshotTable, on_delete=models.CASCADE, related_name="rows", db_index=False)

    row_id = models.UUIDField()

    position = models.PositiveBigIntegerField()

    values = models.JSONField(default=dict)

    revision = models.PositiveBigIntegerField()

    original_created_at = models.DateTimeField(null=True, blank=True)
    original_updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["position", "row_id"]

        constraints = [
            models.UniqueConstraint(fields=["snapshot_table", "row_id"], name="unique_doc_snapshot_row"),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="doc_snap_row_rev_positive"),
        ]

        indexes = [
            models.Index(fields=["snapshot_table", "position", "row_id"], name="doc_snapshot_row_order_idx"),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if not isinstance(self.values, dict):
            errors["values"] = "Row values must be an object."

        if self.revision is not None and self.revision < 1:
            errors["revision"] = "Row revision must be positive."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.snapshot_table_id}: {self.row_id}"


class DocumentVersionChange(ImmutableHistoryModel):
    version = models.ForeignKey(DocumentVersion, on_delete=models.CASCADE, related_name="changes", db_index=False)

    sequence = models.PositiveBigIntegerField()

    entity_type = models.CharField(max_length=30, choices=DocumentVersionEntityType.choices)

    operation_type = models.CharField(max_length=30, choices=DocumentVersionChangeType.choices)

    entity_id = models.CharField(max_length=100)

    parent_entity_id = models.CharField(max_length=100, blank=True, default="")

    section_id = models.CharField(max_length=100, blank=True, default="")

    table_id = models.UUIDField(null=True, blank=True)
    row_id = models.UUIDField(null=True, blank=True)

    column_id = models.CharField(max_length=100, blank=True, default="")

    field_name = models.CharField(max_length=100, blank=True, default="")

    path = models.JSONField(default=list, blank=True)

    previous_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)

    previous_exists = models.BooleanField(default=False)
    new_exists = models.BooleanField(default=False)

    class Meta:
        ordering = ["sequence"]

        constraints = [
            models.UniqueConstraint(fields=["version", "sequence"], name="unique_doc_version_change_seq"),
            models.CheckConstraint(condition=models.Q(sequence__gte=1), name="doc_change_sequence_positive"),
            models.CheckConstraint(condition=~models.Q(entity_id=""), name="doc_change_entity_required"),
            models.CheckConstraint(condition=models.Q(entity_type__in=DocumentVersionEntityType.values), name="doc_change_entity_valid"),
            models.CheckConstraint(condition=models.Q(operation_type__in=DocumentVersionChangeType.values), name="doc_change_operation_valid"),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_exists=True)
                    | models.Q(new_exists=True)
                ),
                name="doc_change_value_exists",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(previous_exists=True)
                    | models.Q(previous_value__isnull=True)
                ),
                name="doc_change_previous_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(new_exists=True)
                    | models.Q(new_value__isnull=True)
                ),
                name="doc_change_new_value_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(entity_type=DocumentVersionEntityType.CELL)
                    | (
                        models.Q(table_id__isnull=False, row_id__isnull=False)
                        & ~models.Q(column_id="")
                    )
                ),
                name="doc_change_cell_identity",
            ),
        ]

        indexes = [
            models.Index(fields=["version", "entity_type", "sequence"], name="doc_change_entity_idx"),
            models.Index(fields=["version", "table_id", "sequence"], condition=models.Q(table_id__isnull=False), name="doc_change_table_idx"),
        ]

    def clean(self):
        super().clean()

        errors = {}

        if self.sequence is not None and self.sequence < 1:
            errors["sequence"] = "Change sequence must be positive."

        if not isinstance(self.entity_id, str) or not self.entity_id:
            errors["entity_id"] = "Entity identifier is required."

        if not isinstance(self.path, list):
            errors["path"] = "Change path must be a list."

        elif any(not isinstance(item, str) or not item for item in self.path):
            errors["path"] = "Change path must contain non-empty string identifiers."

        if not self.previous_exists and not self.new_exists:
            errors["new_exists"] = "A change must contain a previous or new value."

        if not self.previous_exists and self.previous_value is not None:
            errors["previous_value"] = "Previous value must be null when it does not exist."

        if not self.new_exists and self.new_value is not None:
            errors["new_value"] = "New value must be null when it does not exist."

        if self.entity_type == DocumentVersionEntityType.CELL:
            if not self.table_id:
                errors["table_id"] = "Table identifier is required for cell changes."

            if not self.row_id:
                errors["row_id"] = "Row identifier is required for cell changes."

            if not self.column_id:
                errors["column_id"] = "Column identifier is required for cell changes."

        if self.operation_type == DocumentVersionChangeType.CREATE:
            if self.previous_exists or not self.new_exists:
                errors["operation_type"] = "Creation requires a new value and no previous value."

        elif self.operation_type == DocumentVersionChangeType.DELETE:
            if not self.previous_exists or self.new_exists:
                errors["operation_type"] = "Deletion requires a previous value and no new value."

        elif self.operation_type in (
            DocumentVersionChangeType.UPDATE,
            DocumentVersionChangeType.REORDER,
        ):
            if not self.previous_exists or not self.new_exists:
                errors["operation_type"] = "Modification requires both previous and new values."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.version_id}: {self.sequence} - {self.entity_type}"