import json
import mimetypes
from pathlib import Path
from copy import deepcopy
from datetime import timezone as datetime_timezone
from django.db.models import Max
from campaignflow.documents.models import DocumentTablePreference
from campaignflow.documents.validators import validate_document_period, validate_json_size
from campaignflow.documents.constants import MAX_TABLE_MUTATION_BYTES, TABLE_PAGE_SIZE, MAX_TEMPLATE_SECTIONS
from campaignflow.documents.default_templates import get_default_document_templates
from campaignflow.documents.editor import DocumentEditor, DocumentEditorConfig
from campaignflow.documents.exceptions import DocumentEditingConflict, DocumentTableConflict
from campaignflow.documents.models import DocumentTable, DocumentTableRow
from campaignflow.documents.selectors import DocumentTableSelector
from campaignflow.documents.validators import DocumentCompletionValidator, DocumentTableValidator
from campaignflow.documents.formulas import TableFormulaEngine
from campaignflow.documents.constants import MAX_DOCUMENT_TABLE_ROWS, MAX_DOCUMENT_TOTAL_ROWS, MAX_TABLE_BULK_ROWS, MAX_TABLE_BULK_CELLS

from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.documents.models import TaskAttachment
from campaignflow.documents.permissions import TaskAttachmentPermission, DocumentPermission
from campaignflow.documents.selectors import TaskAttachmentSelector, DocumentSelector
from campaignflow.tasks.models import TaskActivityType
from campaignflow.tasks.services import TaskActivityService

from campaignflow.documents.default_templates import (
    DEFAULT_DOCUMENT_TEMPLATES,
    SYSTEM_TEMPLATE_CODES,
)
from campaignflow.documents.exceptions import DocumentTemplateConflict
from campaignflow.documents.models import DocumentTemplate, DocumentTemplateVersion
from campaignflow.documents.permissions import DocumentTemplatePermission
from campaignflow.documents.selectors import DocumentTemplateSelector
from campaignflow.documents.validators import DocumentTemplateValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction

from campaignflow.documents.constants import DOCUMENT_STATUS_TRANSITIONS
from campaignflow.documents.enums import DocumentStatus, DocumentTemplateCategory
from campaignflow.documents.generators import DocumentGenerator
from campaignflow.documents.models import Document, default_template_structure
from campaignflow.documents.permissions import DocumentPermission
from campaignflow.documents.selectors import DocumentSelector

from contextlib import contextmanager
from campaignflow.documents.changes import DocumentChangeBuilder, _MISSING
from campaignflow.documents.enums import DocumentVersionOperationType as Operation
from campaignflow.documents.snapshots import DocumentSnapshotService
from campaignflow.documents.versioning import DocumentVersionService
from campaignflow.documents.approval_services import DocumentApprovalService
from campaignflow.organization.models import Workspace
from campaignflow.campaigns.models import Campaign


def sync_document_approval(*, workspace, document, user, previous_version):
    document.refresh_from_db()
    # Version persistence already synchronizes all material mutations.
    # An idempotent archive still needs to close any pre-existing request.
    if document.is_archived and document.latest_version == previous_version:
        DocumentApprovalService.handle_document_archived(
            workspace=workspace, document=document, user=user,
        )


@contextmanager
def document_history(*, document, user, operation):
    workspace = document.campaign.workspace
    with transaction.atomic():
        with DocumentVersionService.mutation(workspace=workspace, document_id=document.id, user=user, operation=operation) as locked:
            previous_version = locked.latest_version
            yield
        sync_document_approval(workspace=workspace, document=document, user=user, previous_version=previous_version)


@contextmanager
def row_history(*, table, user, operation, row_ids):
    document = table.document
    workspace = document.campaign.workspace
    before, after = {}, {}

    def build_changes():
        builder = DocumentChangeBuilder(document_id=document.id)
        for row_id in sorted(before.keys() | after.keys()):
            builder.add_row(table_id=table.id, section_id=table.section_id, row_id=row_id, previous=before.get(row_id, _MISSING), new=after.get(row_id, _MISSING))
        return builder.build()

    with transaction.atomic():
        with DocumentVersionService.targeted_mutation(workspace=workspace, document_id=document.id, user=user, operation=operation, build_changes=build_changes) as locked:
            previous_version = locked.latest_version
            before.update({str(row.id): DocumentSnapshotService.serialize_row(row) for row in table.rows.filter(id__in=row_ids).iterator(chunk_size=200)})
            yield
            after.update({str(row.id): DocumentSnapshotService.serialize_row(row) for row in table.rows.filter(id__in=row_ids).iterator(chunk_size=200)})
            if before != after:
                locked.revision += 1
                locked.updated_by = user
                locked.save(update_fields=["revision", "updated_by", "updated_at"])
        sync_document_approval(workspace=workspace, document=document, user=user, previous_version=previous_version)


class TaskAttachmentService:
    MAX_FILE_SIZE = 20 * 1024 * 1024
    ALLOWED_TYPES = {
        ".pdf": {"application/pdf"},
        ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
        ".xlsx": {"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
        ".png": {"image/png"},
        ".jpg": {"image/jpeg"},
        ".jpeg": {"image/jpeg"},
        ".txt": {"text/plain"},
        ".csv": {"text/csv", "text/plain", "application/csv", "application/vnd.ms-excel"},
    }

    @classmethod
    def validate_file(cls, uploaded_file):
        if uploaded_file is None:
            raise ValidationError({"file": "File is required."})

        filename = Path(uploaded_file.name.replace("\\", "/")).name
        extension = Path(filename).suffix.lower()

        if not filename or len(filename) > 255:
            raise ValidationError({"file": "Invalid filename."})
        if extension not in cls.ALLOWED_TYPES:
            raise ValidationError({"file": "Unsupported file extension."})
        if uploaded_file.size == 0:
            raise ValidationError({"file": "File cannot be empty."})
        if uploaded_file.size > cls.MAX_FILE_SIZE:
            raise ValidationError({"file": "File cannot exceed 20 MB."})

        declared_mime = (getattr(uploaded_file, "content_type", "") or "").lower().split(";")[0].strip()
        if declared_mime and declared_mime not in cls.ALLOWED_TYPES[extension]:
            raise ValidationError({"file": "File MIME type does not match its extension."})

        uploaded_file.seek(0)
        header = uploaded_file.read(16)
        uploaded_file.seek(0)

        if extension == ".pdf" and not header.startswith(b"%PDF-"):
            raise ValidationError({"file": "Invalid PDF signature."})
        if extension == ".png" and not header.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValidationError({"file": "Invalid PNG signature."})
        if extension in (".jpg", ".jpeg") and not header.startswith(b"\xff\xd8\xff"):
            raise ValidationError({"file": "Invalid JPEG signature."})
        if extension in (".docx", ".xlsx") and not header.startswith(b"PK\x03\x04"):
            raise ValidationError({"file": "Invalid Office document signature."})

        if extension in (".txt", ".csv"):
            sample = uploaded_file.read(4096)
            uploaded_file.seek(0)
            if b"\x00" in sample:
                raise ValidationError({"file": "Text files cannot contain binary null bytes."})
            try:
                sample.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise ValidationError({"file": "Text files must use UTF-8 encoding."})

        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return filename, mime_type

    @classmethod
    def create_attachment(cls, *, workspace, task_id, uploaded_by, uploaded_file):
        filename, mime_type = cls.validate_file(uploaded_file)

        with transaction.atomic():
            task = TaskAttachmentSelector.get_task(workspace=workspace, task_id=task_id)
            if task is None:
                raise NotFound("Task not found.")

            attachment = TaskAttachment(
                task=task, uploaded_by=uploaded_by, original_filename=filename,
                mime_type=mime_type, file_size=uploaded_file.size,
            )

            try:
                attachment.file.save(filename, uploaded_file, save=False)
                attachment.save()
                TaskActivityService.record(
                    task=task, actor=uploaded_by, action=TaskActivityType.ATTACHMENT_UPLOADED,
                    metadata={
                        "attachment_id": str(attachment.id),
                        "filename": filename,
                        "file_size": attachment.file_size,
                    },
                )
            except Exception:
                if attachment.file.name:
                    attachment.file.storage.delete(attachment.file.name)
                raise

            return attachment

    @staticmethod
    @transaction.atomic
    def delete_attachment(*, workspace, task_id, attachment_id, user, membership):
        attachment = TaskAttachmentSelector.get_attachment(workspace=workspace, task_id=task_id, attachment_id=attachment_id, for_update=True)
        if attachment is None:
            raise NotFound("Attachment not found.")
        if attachment.task.campaign.is_archived:
            raise ValidationError({"attachment": "Archived campaign attachments cannot be deleted."})

        TaskAttachmentPermission.require_delete(membership=membership, attachment=attachment, user=user)

        attachment.is_deleted = True
        attachment.deleted_at = timezone.now()
        attachment.save(update_fields=["is_deleted", "deleted_at"])

        TaskActivityService.record(
            task=attachment.task, actor=user, action=TaskActivityType.ATTACHMENT_DELETED,
            metadata={"attachment_id": str(attachment.id), "filename": attachment.original_filename},
        )
        return attachment



def validate_document_model(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        errors = exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        raise ValidationError(errors)


def validate_structure(structure, require_sections=False):
    try:
        DocumentTemplateValidator.validate(structure, require_sections=require_sections)
    except DjangoValidationError as exc:
        raise ValidationError({"structure": exc.messages})


class DocumentTemplateDefaultsService:

    @staticmethod
    @transaction.atomic
    def initialize_workspace(*, workspace):
        created_count = 0

        for definition in get_default_document_templates():
            definition = deepcopy(definition)
            code = definition.pop("code")

            validate_structure(definition["draft_structure"], require_sections=True)

            template, created = DocumentTemplate.objects.get_or_create(
                workspace=workspace,
                code=code,
                defaults={
                    **definition,
                    "is_system": True,
                    "latest_version": 1,
                    "created_by": workspace.created_by,
                    "updated_by": workspace.created_by,
                },
            )

            if not created:
                if not template.is_system:
                    raise DocumentTemplateConflict(f"System template code '{code}' is already in use.")

                continue

            DocumentTemplateVersion.objects.create(
                template=template,
                version=1,
                name=template.name,
                description=template.description,
                category=template.category,
                structure=deepcopy(template.draft_structure),
                change_summary="Initial system template.",
                published_by=workspace.created_by,
            )

            created_count += 1

        return created_count


class DocumentTemplateService:
    EDITABLE_METADATA_FIELDS = {
        "name", "code", "description", "category",
    }

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = DocumentTemplatePermission.get_membership(workspace_id=workspace_id, user=user)

        DocumentTemplatePermission.require_view(membership=membership)

        return membership

    @staticmethod
    def validate_fields(*, data, allowed_fields):
        unknown_fields = set(data) - set(allowed_fields)

        if unknown_fields:
            raise ValidationError({ field: "This field cannot be modified." for field in sorted(unknown_fields) })

    @staticmethod
    def validate_code(*, workspace, code, template_id=None):
        if code in SYSTEM_TEMPLATE_CODES:
            raise ValidationError({ "code": "This code is reserved for a system template.", })

        queryset = DocumentTemplate.objects.filter(workspace=workspace, code=code)

        if template_id is not None:
            queryset = queryset.exclude(id=template_id)

        if queryset.exists():
            raise ValidationError({ "code": "A template with this code already exists.", })

    @staticmethod
    def save_template(*, template, update_fields=None):
        validate_document_model(template)

        try:
            with transaction.atomic():
                if update_fields is None:
                    template.save()
                else:
                    template.save(update_fields=update_fields)

        except IntegrityError as exc:
            raise DocumentTemplateConflict("The template could not be saved due to a database conflict.") from exc

        return template

    @classmethod
    def get_list(cls, *, workspace_id, user, filters=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        is_management = DocumentTemplatePermission.is_management(membership=membership)

        if not is_management and (
            (filters or {}).get("is_archived")
            or (filters or {}).get("status") in {"archived", "draft"}
        ):
            raise PermissionDenied("You cannot view draft or archived templates.")

        queryset = DocumentTemplateSelector.get_templates(
            workspace=membership.workspace,
            filters=filters,
            is_management=is_management,
        )

        return queryset, membership

    @classmethod
    def get_details(cls, *, workspace_id, template_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        is_management = DocumentTemplatePermission.is_management(membership=membership)

        template = DocumentTemplateSelector.get_by_id(
            workspace=membership.workspace,
            template_id=template_id,
            include_archived=is_management,
        )

        if not is_management and template.latest_version == 0:
            raise NotFound("Document template not found.")

        return template, membership

    @classmethod
    def get_locked_template(cls, *, workspace_id, template_id, user, allow_archived=False):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        DocumentTemplatePermission.require_management(membership=membership)

        template = DocumentTemplateSelector.get_by_id(
            workspace=membership.workspace,
            template_id=template_id,
            include_archived=allow_archived,
            lock=True,
        )

        return template, membership

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        DocumentTemplatePermission.require_management(membership=membership)

        data = dict(data)

        cls.validate_fields(data=data, allowed_fields=cls.EDITABLE_METADATA_FIELDS | {"draft_structure"})

        missing_fields = {"name", "code"} - set(data)

        if missing_fields:
            raise ValidationError({ field: "This field is required." for field in missing_fields })

        data["code"] = data["code"].lower()

        cls.validate_code(workspace=membership.workspace, code=data["code"])

        template = DocumentTemplate(workspace=membership.workspace, created_by=user, updated_by=user, **data)

        cls.save_template(template=template)

        return template, membership

    @classmethod
    @transaction.atomic
    def update_metadata(cls, *, workspace_id, template_id, user, data):
        template, membership = cls.get_locked_template(workspace_id=workspace_id, template_id=template_id, user=user)

        DocumentTemplatePermission.require_edit(membership=membership, template=template)

        data = dict(data)

        cls.validate_fields(data=data, allowed_fields=cls.EDITABLE_METADATA_FIELDS)

        if "code" in data:
            data["code"] = data["code"].lower()

            cls.validate_code(workspace=membership.workspace, code=data["code"], template_id=template.id)

        changed_fields = []

        for field, value in data.items():
            if getattr(template, field) != value:
                setattr(template, field, value)
                changed_fields.append(field)

        if changed_fields:
            template.updated_by = user

            cls.save_template(template=template, update_fields=[*changed_fields, "updated_by", "updated_at"])

        return template, membership

    @classmethod
    @transaction.atomic
    def update_draft(cls, *, workspace_id, template_id, user, structure, expected_updated_at):
        template, membership = cls.get_locked_template(workspace_id=workspace_id, template_id=template_id, user=user)

        DocumentTemplatePermission.require_edit(membership=membership, template=template)

        if template.updated_at != expected_updated_at:
            raise DocumentTemplateConflict({
                "message": "The template has been modified by another user.",
                "updated_at": template.updated_at.isoformat(),
            })

        validate_structure(structure)

        if template.draft_structure == structure:
            return template, membership

        template.draft_structure = deepcopy(structure)
        template.updated_by = user

        cls.save_template(template=template, update_fields=["draft_structure", "updated_by", "updated_at"])

        return template, membership

    @classmethod
    @transaction.atomic
    def publish(cls, *, workspace_id, template_id, user, expected_updated_at, change_summary=""):
        template, membership = cls.get_locked_template(workspace_id=workspace_id, template_id=template_id, user=user)

        DocumentTemplatePermission.require_edit(membership=membership, template=template)

        if template.updated_at != expected_updated_at:
            raise DocumentTemplateConflict({
                "message": "The template has been modified by another user.",
                "updated_at": template.updated_at.isoformat(),
            })

        validate_structure(template.draft_structure, require_sections=True)

        latest_version = DocumentTemplateSelector.get_latest_version(template=template)

        if latest_version is not None:
            has_changes = any([
                latest_version.structure != template.draft_structure,
                latest_version.name != template.name,
                latest_version.description != template.description,
                latest_version.category != template.category,
            ])

            if not has_changes:
                raise DocumentTemplateConflict("There are no unpublished changes.")

        version_number = template.latest_version + 1

        version = DocumentTemplateVersion(
            template=template,
            version=version_number,
            name=template.name,
            description=template.description,
            category=template.category,
            structure=deepcopy(template.draft_structure),
            change_summary=change_summary,
            published_by=user,
        )

        validate_document_model(version)
        version.save()

        template.latest_version = version_number
        template.updated_by = user

        template.save(update_fields=["latest_version", "updated_by", "updated_at"])

        return version, membership

    @classmethod
    def get_versions(cls, *, workspace_id, template_id, user):
        template, membership = cls.get_details(workspace_id=workspace_id, template_id=template_id, user=user)

        return DocumentTemplateSelector.get_versions(template=template), membership

    @classmethod
    def get_version(cls, *, workspace_id, template_id, version_id, user):
        template, membership = cls.get_details(workspace_id=workspace_id, template_id=template_id, user=user)

        version = DocumentTemplateSelector.get_version(template=template, version_id=version_id)

        return version, membership

    @classmethod
    @transaction.atomic
    def restore_version(cls, *, workspace_id, template_id, version_id, user, expected_updated_at):
        template, membership = cls.get_locked_template(workspace_id=workspace_id, template_id=template_id, user=user)

        DocumentTemplatePermission.require_edit(membership=membership, template=template)

        if template.updated_at != expected_updated_at:
            raise DocumentTemplateConflict({
                "message": "The template has been modified by another user.",
                "updated_at": template.updated_at.isoformat(),
            })

        version = DocumentTemplateSelector.get_version(template=template, version_id=version_id)

        template.draft_structure = deepcopy(version.structure)
        template.name = version.name
        template.description = version.description
        template.category = version.category
        template.updated_by = user

        cls.save_template(
            template=template,
            update_fields=[
                "draft_structure", "name", "description",
                "category", "updated_by", "updated_at",
            ],
        )

        return template, membership

    @classmethod
    @transaction.atomic
    def duplicate(cls, *, workspace_id, template_id, user, data):
        original, membership = cls.get_locked_template(workspace_id=workspace_id, template_id=template_id, user=user)

        data = dict(data)

        cls.validate_fields(data=data, allowed_fields={"name", "code", "version_id"})

        if not data.get("code"):
            raise ValidationError({"code": "This field is required."})

        version_id = data.pop("version_id", None)

        if version_id is not None:
            source = DocumentTemplateSelector.get_version(template=original, version_id=version_id)

            source_structure = source.structure

        else:
            source = original
            source_structure = original.draft_structure

        duplicate_data = {
            "name": data.get("name") or f"{source.name[:248]} (Copy)",
            "code": data["code"],
            "category": source.category,
            "description": source.description,
            "draft_structure": deepcopy(source_structure),
        }

        return cls.create(workspace_id=workspace_id, user=user, data=duplicate_data)

    @classmethod
    @transaction.atomic
    def archive(cls, *, workspace_id, template_id, user):
        template, membership = cls.get_locked_template(
            workspace_id=workspace_id, template_id=template_id,
            user=user, allow_archived=True,
        )

        DocumentTemplatePermission.require_edit(membership=membership, template=template, allow_archived=True)

        if not template.is_archived:
            template.is_archived = True
            template.archived_at = timezone.now()
            template.updated_by = user

            cls.save_template(template=template, update_fields=[ "is_archived", "archived_at", "updated_by", "updated_at", ])

        return template, membership

    @classmethod
    @transaction.atomic
    def restore(cls, *, workspace_id, template_id, user):
        template, membership = cls.get_locked_template(
            workspace_id=workspace_id, template_id=template_id,
            user=user, allow_archived=True,
        )

        DocumentTemplatePermission.require_edit(membership=membership, template=template, allow_archived=True)

        if template.is_archived:
            template.is_archived = False
            template.archived_at = None
            template.updated_by = user

            cls.save_template(template=template, update_fields=[ "is_archived", "archived_at", "updated_by", "updated_at", ])

        return template, membership

class DocumentService:

    EDITABLE_METADATA_FIELDS = {
        "title",
        "description",
        "category",
        "owner_id",
        "period_start",
        "period_end",
    }

    GENERATION_FIELDS = {
        "campaign_id",
        "template_id",
        "template_version_id",
        "title",
        "description",
        "owner_id",
        "period_start",
        "period_end",
        "populate_placeholders",
    }

    BLANK_FIELDS = {
        "campaign_id",
        "title",
        "description",
        "category",
        "owner_id",
        "period_start",
        "period_end",
    }

    @staticmethod
    def get_membership(*, workspace_id, user):
        return DocumentPermission.get_membership(workspace_id=workspace_id, user=user)

    @classmethod
    def get_mutation_membership(cls, *, workspace_id, user):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Document mutations require an atomic transaction.")
        cls.get_membership(workspace_id=workspace_id, user=user)
        if Workspace.objects.select_for_update().filter(pk=workspace_id).first() is None:
            raise NotFound("Workspace not found.")
        return cls.get_membership(workspace_id=workspace_id, user=user)

    @staticmethod
    def lock_campaign_scope(*, workspace, campaign_id):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Campaign locking requires an atomic transaction.")
        campaign = Campaign.objects.filter(pk=campaign_id, workspace=workspace, is_archived=False).first()
        if campaign is None:
            raise NotFound("Campaign not found.")
        client_id = campaign.client_id
        if client_id is not None:
            client_model = Campaign._meta.get_field("client").remote_field.model
            client = client_model.objects.select_for_update().filter(
                pk=client_id, workspace_id=workspace.pk, is_archived=False,
            ).first()
            if client is None:
                raise NotFound("Client not found.")
        campaign = Campaign.objects.select_for_update().filter(
            pk=campaign_id, workspace=workspace, client_id=client_id, is_archived=False,
        ).first()
        if campaign is None:
            raise NotFound("Campaign not found.")
        return campaign

    @staticmethod
    def validate_fields(*, data, allowed_fields):
        unknown_fields = set(data) - allowed_fields

        if unknown_fields:
            raise ValidationError({ field: "This field is not supported." for field in sorted(unknown_fields) })

    @staticmethod
    def get_campaign(*, workspace, campaign_id, lock=False):
        if lock:
            return DocumentService.lock_campaign_scope(workspace=workspace, campaign_id=campaign_id)
        campaign = DocumentSelector.get_campaign(workspace=workspace, campaign_id=campaign_id, lock=False)

        if campaign is None:
            raise NotFound("Campaign not found.")

        return campaign

    @staticmethod
    def resolve_owner(*, membership, owner_id):
        if owner_id is None or owner_id == membership.id:
            return membership

        DocumentPermission.require_management(membership=membership)

        owner = DocumentSelector.get_eligible_owner(workspace=membership.workspace, owner_id=owner_id)

        if owner is None:
            raise ValidationError({ "owner_id": "Invalid document owner.", })

        return owner

    @staticmethod
    def save_document(*, document, update_fields=None):
        validate_document_model(document)

        if update_fields is None:
            document.save()
        else:
            document.revision += 1
            document.save(update_fields=list(dict.fromkeys([*update_fields, "revision"])))

        return document

    @classmethod
    def get_document(
        cls, *, membership, document_id,
        include_archived=False, lock=False,
    ):
        if lock:
            candidate = DocumentSelector.get_by_id(workspace=membership.workspace, document_id=document_id, include_archived=include_archived)
            if candidate is None:
                raise NotFound("Document not found.")
            cls.lock_campaign_scope(workspace=membership.workspace, campaign_id=candidate.campaign_id)
        document = DocumentSelector.get_by_id(
            workspace=membership.workspace,
            document_id=document_id,
            include_archived=include_archived,
            lock=lock,
        )

        if document is None:
            raise NotFound("Document not found.")

        return document

    @classmethod
    def get_list(cls, *, workspace_id, user, filters=None, campaign_id=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        filters = dict(filters or {})

        if filters.get("is_archived"):
            DocumentPermission.require_management(membership=membership)

        if campaign_id is not None:
            if filters.get("campaign_id") not in {None, campaign_id}:
                raise ValidationError({ "campaign_id": "Campaign filter does not match the URL.", })

            filters["campaign_id"] = campaign_id

        if filters.get("campaign_id") is not None:
            cls.get_campaign(workspace=membership.workspace, campaign_id=filters["campaign_id"])

        queryset = DocumentSelector.get_documents(workspace=membership.workspace, filters=filters)

        return DocumentSelector.with_approval_summary(workspace=membership.workspace, queryset=queryset), membership

    @classmethod
    def get_details(cls, *, workspace_id, document_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        document = cls.get_document(
            membership=membership,
            document_id=document_id,
            include_archived=DocumentPermission.is_management(membership=membership),
        )

        return document, membership

    @classmethod
    def prepare_generation(cls, *, membership, data, lock=False):
        data = dict(data)

        cls.validate_fields(data=data, allowed_fields=cls.GENERATION_FIELDS)

        DocumentPermission.require_create(membership=membership)

        missing_fields = {"campaign_id", "template_id"} - set(data)

        if missing_fields:
            raise ValidationError({ field: "This field is required." for field in missing_fields })

        campaign = cls.get_campaign(workspace=membership.workspace, campaign_id=data["campaign_id"], lock=lock)

        version = DocumentSelector.get_published_version(
            workspace=membership.workspace,
            template_id=data["template_id"],
            version_id=data.get("template_version_id"),
            lock=lock,
        )

        if version is None:
            raise NotFound("Published document template version not found.")

        owner = cls.resolve_owner(membership=membership, owner_id=data.get("owner_id"))

        generator = DocumentGenerator(campaign=campaign, populate_placeholders=data.get("populate_placeholders", True), period_start=data.get("period_start"), period_end=data.get("period_end"))

        generated = generator.generate(structure=version.structure)
        DocumentTableService.prepare_generated(campaign=campaign, tables=generated["tables"])

        return {
            "campaign": campaign,
            "version": version,
            "owner": owner,
            "title": data.get("title") or version.name,
            "description": data.get("description", version.description),
            "category": version.category,
            "period_start": data.get("period_start"),
            "period_end": data.get("period_end"),
            "generated": generated,
        }

    @staticmethod
    def build_document(*, prepared, user):
        return Document(
            campaign=prepared["campaign"],
            template_version=prepared.get("version"),
            title=prepared["title"],
            description=prepared["description"],
            category=prepared["category"],
            owner=prepared["owner"],
            period_start=prepared.get("period_start"),
            period_end=prepared.get("period_end"),
            structure_snapshot=deepcopy(prepared["generated"]["structure_snapshot"]),
            content=deepcopy(prepared["generated"]["content"]),
            status=DocumentStatus.DRAFT,
            created_by=user,
            updated_by=user,
        )

    @classmethod
    def preview(cls, *, workspace_id, user, data):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        prepared = cls.prepare_generation(membership=membership, data=data)

        document = cls.build_document(prepared=prepared, user=user)

        validate_document_model(document)

        version = prepared["version"]

        return {
            "workspace_id": str(membership.workspace_id),
            "campaign_id": str(document.campaign_id),
            "template_id": str(version.template_id),
            "template_version_id": str(version.id),
            "template_version": version.version,
            "title": document.title,
            "description": document.description,
            "category": document.category,
            "owner_id": str(document.owner_id),
            "period_start": document.period_start,
            "period_end": document.period_end,
            "status": DocumentStatus.DRAFT,
            **prepared["generated"],
        }

    @classmethod
    @transaction.atomic
    def generate(cls, *, workspace_id, user, data):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        prepared = cls.prepare_generation(membership=membership, data=data, lock=True)

        document = cls.build_document(prepared=prepared, user=user)

        cls.save_document(document=document)
        DocumentTableService.persist_generated(document=document, tables=prepared["generated"]["tables"])

        DocumentVersionService.initialize(workspace=membership.workspace, document_id=document.id, user=user, operation=Operation.GENERATE_DOCUMENT)
        document.refresh_from_db(fields=["latest_version"])

        return document, membership

    @classmethod
    @transaction.atomic
    def create_blank(cls, *, workspace_id, user, data):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        DocumentPermission.require_create(membership=membership)

        data = dict(data)

        cls.validate_fields(data=data, allowed_fields=cls.BLANK_FIELDS)

        missing_fields = {"campaign_id", "title"} - set(data)

        if missing_fields:
            raise ValidationError({ field: "This field is required." for field in missing_fields })

        campaign = cls.get_campaign(workspace=membership.workspace, campaign_id=data["campaign_id"], lock=True)

        owner = cls.resolve_owner(membership=membership, owner_id=data.get("owner_id"))

        generator = DocumentGenerator(campaign=campaign, populate_placeholders=False)

        generated = generator.generate(structure=default_template_structure())

        document = cls.build_document(
            prepared={
                "campaign": campaign,
                "version": None,
                "owner": owner,
                "title": data["title"],
                "description": data.get("description", ""),
                "category": data.get("category", DocumentTemplateCategory.CUSTOM),
                "period_start": data.get("period_start"),
                "period_end": data.get("period_end"),
                "generated": generated,
            },
            user=user,
        )

        cls.save_document(document=document)

        DocumentVersionService.initialize(workspace=membership.workspace, document_id=document.id, user=user, operation=Operation.CREATE_DOCUMENT)
        document.refresh_from_db(fields=["latest_version"])

        return document, membership

    @classmethod
    @transaction.atomic
    def update_metadata(cls, *, workspace_id, document_id, user, data):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        document = cls.get_document(membership=membership, document_id=document_id, lock=True)

        DocumentPermission.require_edit(membership=membership, document=document)

        with document_history(document=document, user=user, operation=Operation.UPDATE_METADATA):
            data = dict(data)

            cls.validate_fields(data=data, allowed_fields=cls.EDITABLE_METADATA_FIELDS)

            if "owner_id" in data:
                DocumentPermission.require_management(membership=membership)

                owner = cls.resolve_owner(membership=membership, owner_id=data.pop("owner_id"))

                data["owner"] = owner

            changed_fields = []

            for field, value in data.items():
                if getattr(document, field) != value:
                    setattr(document, field, value)
                    changed_fields.append(field)

            if changed_fields:
                document.updated_by = user

                cls.save_document(document=document, update_fields=[ *changed_fields, "updated_by", "updated_at", ])

        return document, membership

    @classmethod
    @transaction.atomic
    def duplicate(cls, *, workspace_id, document_id, user, data=None):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        DocumentPermission.require_create(membership=membership)

        original = cls.get_document(membership=membership, document_id=document_id, lock=True)

        data = dict(data or {})

        cls.validate_fields(data=data, allowed_fields={"title"})

        document = Document(
            campaign=original.campaign,
            template_version=original.template_version,
            title=data.get("title") or f"{original.title[:248]} (Copy)",
            description=original.description,
            category=original.category,
            owner=membership,
            structure_snapshot=deepcopy(original.structure_snapshot),
            content=deepcopy(original.content),
            period_start=original.period_start,
            period_end=original.period_end,
            status=DocumentStatus.DRAFT,
            created_by=user,
            updated_by=user,
        )

        cls.save_document(document=document)
        DocumentTableService.copy_tables(source=original, document=document)

        DocumentVersionService.initialize(workspace=membership.workspace, document_id=document.id, user=user, operation=Operation.DUPLICATE_DOCUMENT)
        document.refresh_from_db(fields=["latest_version"])

        return document, membership

    @classmethod
    @transaction.atomic
    def change_status(cls, *, workspace_id, document_id, user, status):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        document = cls.get_document(membership=membership, document_id=document_id, lock=True)

        DocumentPermission.require_edit(membership=membership, document=document)

        with document_history(document=document, user=user, operation=Operation.UPDATE_STATUS):
            if status == document.status:
                return document, membership

            allowed = DOCUMENT_STATUS_TRANSITIONS.get(document.status, set())

            if status not in allowed:
                raise ValidationError({ "status": f"Invalid transition from {document.status} to {status}.", })

            if status == DocumentStatus.COMPLETED:
                result = DocumentCompletionValidator.validate(
                    structure=document.structure_snapshot,
                    content=document.content, tables=DocumentTableService.completion_data(document=document),
                )

                if not result["is_complete"]:
                    raise ValidationError({
                        "code": "document_incomplete",
                        "message": "Complete all required document fields first.",
                        "missing_sections": result["missing_sections"],
                        "missing_fields": result["missing_fields"],
                        "errors": result["errors"],
                    })

            document.status = status
            document.updated_by = user

            cls.save_document(document=document, update_fields=["status", "updated_by", "updated_at"])

        return document, membership
    @classmethod
    @transaction.atomic
    def archive(cls, *, workspace_id, document_id, user):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        DocumentPermission.require_management(membership=membership)

        document = cls.get_document(membership=membership, document_id=document_id, include_archived=True, lock=True)

        with document_history(document=document, user=user, operation=Operation.ARCHIVE_DOCUMENT):
            if not document.is_archived:
                document.is_archived = True
                document.archived_at = timezone.now()
                document.updated_by = user

                cls.save_document(document=document, update_fields=[ "is_archived", "archived_at", "updated_by", "updated_at", ])

        return document, membership

    @classmethod
    @transaction.atomic
    def restore(cls, *, workspace_id, document_id, user):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)

        DocumentPermission.require_management(membership=membership)

        document = cls.get_document(membership=membership, document_id=document_id, include_archived=True, lock=True)

        with document_history(document=document, user=user, operation=Operation.RESTORE_DOCUMENT):
            if document.is_archived:
                document.is_archived = False
                document.archived_at = None
                document.updated_by = user

                cls.save_document(document=document, update_fields=[ "is_archived", "archived_at", "updated_by", "updated_at", ])

        return document, membership

    @classmethod
    @transaction.atomic
    def delete(cls, *, workspace_id, document_id, user, confirm=False):
        membership = cls.get_mutation_membership(workspace_id=workspace_id, user=user)
        DocumentPermission.require_management(membership=membership)
        document = cls.get_document(membership=membership, document_id=document_id, include_archived=True, lock=True)
        if not document.is_archived or confirm is not True:
            raise ValidationError("Only archived documents may be permanently deleted with confirmation.")
        from campaignflow.approvals.models import ApprovalRequest
        if ApprovalRequest.objects.filter(document_version__document_id=document.pk).exists():
            raise ValidationError("Documents with approval history cannot be permanently deleted.")
        document.delete()


class DocumentEditingService:

    @staticmethod
    def validate_version(*, document, expected_updated_at):
        if expected_updated_at is None or timezone.is_naive(expected_updated_at):
            raise ValidationError({ "expected_updated_at": "An aware timestamp is required.", })

        current = document.updated_at.astimezone(datetime_timezone.utc)
        expected = expected_updated_at.astimezone(datetime_timezone.utc)

        if current != expected:
            raise DocumentEditingConflict(document=document)

    @classmethod
    def get_locked_document(
        cls, *, workspace_id, document_id, user,
        expected_updated_at, structure_edit=False,
    ):
        membership = DocumentService.get_mutation_membership(workspace_id=workspace_id, user=user)

        document = DocumentService.get_document(membership=membership, document_id=document_id, lock=True)

        if structure_edit:
            DocumentPermission.require_structure_edit(membership=membership, document=document)
        else:
            DocumentPermission.require_content_edit(membership=membership, document=document)

        cls.validate_version(document=document, expected_updated_at=expected_updated_at)

        return document, membership

    @staticmethod
    def save_editor(*, document, editor, user):
        editor.validate()

        changed_fields = []

        if document.structure_snapshot != editor.structure:
            document.structure_snapshot = editor.structure
            changed_fields.append("structure_snapshot")

        if document.content != editor.content:
            document.content = editor.content
            changed_fields.append("content")

        if not changed_fields:
            return False

        document.updated_by = user

        DocumentService.save_document(document=document, update_fields=[ *changed_fields, "updated_by", "updated_at", ])

        return True

    @staticmethod
    def build_response(*, document, membership, changed=False):
        return {
            "document_id": document.id,
            "structure_snapshot": document.structure_snapshot,
            "content": document.content,
            "updated_at": document.updated_at,
            "revision": document.revision,
            "latest_version": document.latest_version,
            "changed": changed,
            "actions": DocumentPermission.get_actions(membership=membership, document=document),
        }

    @classmethod
    def get_config(cls, *, workspace_id, user):
        DocumentService.get_membership(workspace_id=workspace_id, user=user)

        return DocumentEditorConfig.get_config()

    @classmethod
    def get_content(cls, *, workspace_id, document_id, user):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)

        return cls.build_response(document=document, membership=membership)

    @classmethod
    @transaction.atomic
    def update_content(
        cls, *, workspace_id, document_id, user,
        expected_updated_at, sections, operation=Operation.UPDATE_CONTENT,
    ):
        document, membership = cls.get_locked_document(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
        )

        with document_history(document=document, user=user, operation=operation):
            editor = DocumentEditor(document=document)

            editor.update_sections(sections=sections)

            changed = cls.save_editor(document=document, editor=editor, user=user)

        return cls.build_response(document=document, membership=membership, changed=changed)

    @classmethod
    def update_section(
        cls, *, workspace_id, document_id, section_id,
        user, expected_updated_at, value,
    ):
        return cls.update_content(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            sections={section_id: value},
            operation=Operation.UPDATE_SECTION,
        )

    @classmethod
    @transaction.atomic
    def add_section(
        cls, *, workspace_id, document_id, user,
        expected_updated_at, definition, position=None,
    ):
        document, membership = cls.get_locked_document(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            structure_edit=True,
        )

        with document_history(document=document, user=user, operation=Operation.CREATE_SECTION):
            editor = DocumentEditor(document=document)

            editor.add_section(definition=definition, position=position)

            changed = cls.save_editor(document=document, editor=editor, user=user)

        return cls.build_response(document=document, membership=membership, changed=changed)

    @classmethod
    @transaction.atomic
    def update_definition(
        cls, *, workspace_id, document_id, section_id,
        user, expected_updated_at, definition, confirm=False,
    ):
        document, membership = cls.get_locked_document(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            structure_edit=True,
        )

        with document_history(document=document, user=user, operation=Operation.UPDATE_SECTION_DEFINITION):
            editor = DocumentEditor(document=document)

            editor.update_definition(section_id=section_id, definition=definition, confirm=confirm)

            changed = cls.save_editor(document=document, editor=editor, user=user)

        return cls.build_response(document=document, membership=membership, changed=changed)

    @classmethod
    @transaction.atomic
    def remove_section(
        cls, *, workspace_id, document_id, section_id,
        user, expected_updated_at, confirm=False,
    ):
        document, membership = cls.get_locked_document(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            structure_edit=True,
        )

        with document_history(document=document, user=user, operation=Operation.DELETE_SECTION):
            editor = DocumentEditor(document=document)

            editor.remove_section(section_id=section_id, confirm=confirm)

            changed = cls.save_editor(document=document, editor=editor, user=user)

        return cls.build_response(document=document, membership=membership, changed=changed)

    @classmethod
    @transaction.atomic
    def reorder_sections(
        cls, *, workspace_id, document_id, user,
        expected_updated_at, section_ids,
    ):
        document, membership = cls.get_locked_document(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            structure_edit=True,
        )

        with document_history(document=document, user=user, operation=Operation.REORDER_SECTIONS):
            editor = DocumentEditor(document=document)

            editor.reorder_sections(section_ids=section_ids)

            changed = cls.save_editor(document=document, editor=editor, user=user)

        return cls.build_response(document=document, membership=membership, changed=changed)

    @classmethod
    def autosave(
        cls, *, workspace_id, document_id, user,
        expected_updated_at, sections,
    ):
        return cls.update_content(
            workspace_id=workspace_id,
            document_id=document_id,
            user=user,
            expected_updated_at=expected_updated_at,
            sections=sections,
            operation=Operation.AUTOSAVE,
        )

    @classmethod
    def get_validation(cls, *, workspace_id, document_id, user):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)

        result = DocumentCompletionValidator.validate(
            structure=document.structure_snapshot,
            content=document.content, tables=DocumentTableService.completion_data(document=document),
        )

        return {
            "document_id": document.id,
            "updated_at": document.updated_at,
            "revision": document.revision,
            **result,
        }

class DocumentTableService:
    @staticmethod
    def completion_data(*, document):
        return {table.section_id: {"columns": table.columns, "settings": table.settings, "rows": table.rows.values("id", "values").iterator(chunk_size=200)} for table in document.tables.all()}

    @staticmethod
    def prepare_values(*, table, values):
        try:
            values = TableFormulaEngine(columns=table.columns, formulas=DocumentTableValidator.get_formulas(table.columns, table.settings)).recalculate(values)
            DocumentTableValidator.validate_row(columns=table.columns, values=values)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        return values

    @classmethod
    @transaction.atomic
    def persist_generated(cls, *, document, tables):
        if sum(len(data["rows"]) for data in tables.values()) > MAX_DOCUMENT_TOTAL_ROWS:
            raise ValidationError("Document row limit exceeded.")
        for section_id, data in tables.items():
            if len(data["rows"]) > MAX_DOCUMENT_TABLE_ROWS:
                raise ValidationError("Table row limit exceeded.")
            table = DocumentTable.objects.create(document=document, section_id=section_id, columns=data["columns"], settings=data["settings"])
            DocumentTableRow.objects.bulk_create([DocumentTableRow(table=table, id=row["id"], position=row["position"], values=cls.prepare_values(table=table, values=row["values"])) for row in data["rows"]], batch_size=200)

    @staticmethod
    @transaction.atomic
    def copy_tables(*, source, document):
        for original in source.tables.all():
            table = DocumentTable.objects.create(document=document, section_id=original.section_id, columns=deepcopy(original.columns), settings=deepcopy(original.settings))
            batch = []
            for row in original.rows.iterator(chunk_size=200):
                batch.append(DocumentTableRow(table=table, position=row.position, values=row.values))
                if len(batch) == 200:
                    DocumentTableRow.objects.bulk_create(batch)
                    batch.clear()
            if batch:
                DocumentTableRow.objects.bulk_create(batch)

    @staticmethod
    def get_tables(*, workspace_id, document_id, user):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        return document.tables.order_by("section_id"), membership

    @staticmethod
    def lock_table(*, workspace_id, document_id, table_id, user, expected_schema_revision):
        membership = DocumentService.get_mutation_membership(workspace_id=workspace_id, user=user)
        document = DocumentService.get_document(membership=membership, document_id=document_id, lock=True)
        DocumentPermission.require_content_edit(membership=membership, document=document)
        table = DocumentTableSelector.get_table(workspace=membership.workspace, document_id=document_id, table_id=table_id, lock=True)
        if table.schema_revision != expected_schema_revision:
            raise DocumentTableConflict(table=table)
        return table

    @staticmethod
    def validate_writable(*, table, values):
        columns = {column["id"]: column for column in table.columns}
        if not isinstance(values, dict) or set(values) - set(columns):
            raise ValidationError("Unknown column or invalid row values.")
        for key in values:
            if columns[key].get("editable", True) is False or columns[key]["type"] == "calculated":
                raise ValidationError({key: "Column is read-only."})

    @classmethod
    @transaction.atomic
    def create_rows(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, rows):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = []
        with row_history(table=table, user=user, operation=Operation.BULK_CREATE_ROWS, row_ids=history_ids):
            if not isinstance(rows, list) or not rows or any(not isinstance(values, dict) for values in rows) or len(rows) > MAX_TABLE_BULK_ROWS or sum(len(values) for values in rows) > MAX_TABLE_BULK_CELLS:
                raise ValidationError("Invalid bulk row count.")
            if table.rows.count() + len(rows) > MAX_DOCUMENT_TABLE_ROWS or DocumentTableRow.objects.filter(table__document_id=document_id).count() + len(rows) > MAX_DOCUMENT_TOTAL_ROWS:
                raise ValidationError("Row limit exceeded.")
            cls.validate_payload(rows)
            last = table.rows.aggregate(last=Max("position"))["last"]
            start = 0 if last is None else last + 1
            objects = []
            for index, values in enumerate(rows):
                cls.validate_writable(table=table, values=values)
                defaults = {column["id"]: deepcopy(column.get("default")) for column in table.columns}
                defaults.update(values)
                objects.append(DocumentTableRow(table=table, position=start + index, values=cls.prepare_values(table=table, values=defaults)))
            cls.validate_references(table=table, rows=[row.values for row in objects])
            result = DocumentTableRow.objects.bulk_create(objects, batch_size=200)
            history_ids.extend(row.id for row in result)
            return result

    @classmethod
    @transaction.atomic
    def update_row(cls, *, workspace_id, document_id, table_id, row_id, user, expected_schema_revision, expected_revision, values):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = [row_id]
        with row_history(table=table, user=user, operation=Operation.UPDATE_ROW, row_ids=history_ids):
            row = table.rows.select_for_update().filter(id=row_id).first()
            if row is None:
                raise NotFound("Document table row not found.")
            if row.revision != expected_revision:
                raise DocumentTableConflict(table=table, row=row)
            cls.validate_writable(table=table, values=values)
            updated = cls.prepare_values(table=table, values={**row.values, **values})
            cls.validate_references(table=table, rows=[updated])
            if updated != row.values:
                row.values = updated
                row.revision += 1
                row.save(update_fields=["values", "revision", "updated_at"])
            return row

    @classmethod
    @transaction.atomic
    def delete_row(cls, *, workspace_id, document_id, table_id, row_id, user, expected_schema_revision, expected_revision):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = [row_id]
        with row_history(table=table, user=user, operation=Operation.DELETE_ROW, row_ids=history_ids):
            row = table.rows.select_for_update().filter(id=row_id).first()
            if row is None:
                raise NotFound("Document table row not found.")
            if row.revision != expected_revision:
                raise DocumentTableConflict(table=table, row=row)
            row.delete()

    @classmethod
    def validate_references(cls, *, table, rows):
        from campaignflow.documents.selectors import DocumentReferenceSelector
        grouped = {}
        for column in table.columns:
            if column['type'] != 'reference':
                continue
            ids = {str(values[column['id']]) for values in rows if values.get(column['id']) is not None}
            if ids:
                reference_type = column.get('reference_type')
                if not reference_type:
                    raise ValidationError({column['id']: 'Reference type is required.'})
                grouped.setdefault(reference_type, set()).update(ids)
        for reference_type, ids in grouped.items():
            existing = DocumentReferenceSelector.get_existing_ids(workspace=table.document.campaign.workspace, reference_type=reference_type, reference_ids=ids)
            if ids - {str(value) for value in existing}:
                raise ValidationError({'references': 'Invalid or unavailable workspace reference.'})

    @classmethod
    def get_rows(cls, *, workspace_id, document_id, table_id, user, filters=None, sorting=None, search=None):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        return DocumentTableSelector.get_rows(workspace=membership.workspace, document_id=document.id, table_id=table_id, filters=filters, sorting=sorting, search=search, include_archived=document.is_archived)

    @classmethod
    def get_aggregations(cls, *, workspace_id, document_id, table_id, user, aggregations, filters=None, search=None):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        table = DocumentTableSelector.get_table(workspace=membership.workspace, document_id=document.id, table_id=table_id, include_archived=document.is_archived)
        for definition in aggregations:
            column = DocumentTableSelector.get_column(table=table, column_id=definition.get('column_id'))
            if column['type'] == 'currency' and definition.get('operation') in {'sum', 'avg', 'min', 'max'} and (not column.get('currency') or column.get('currency_column')):
                raise ValidationError('Currency aggregation requires a fixed currency.')
        return DocumentTableSelector.get_aggregations(table=table, aggregations=aggregations, filters=filters, search=search)

    @classmethod
    @transaction.atomic
    def bulk_update_rows(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, rows, operation=Operation.BULK_UPDATE_ROWS):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = [item["row_id"] for item in rows]
        with row_history(table=table, user=user, operation=operation, row_ids=history_ids):
            if not rows or len(rows) > MAX_TABLE_BULK_ROWS or sum(len(item['values']) for item in rows) > MAX_TABLE_BULK_CELLS:
                raise ValidationError('Invalid bulk mutation size.')
            cls.validate_payload(rows)
            ids = [str(item['row_id']) for item in rows]
            if len(ids) != len(set(ids)):
                raise ValidationError('Duplicate row identifiers.')
            locked = {str(row.id): row for row in DocumentTableSelector.get_rows_by_ids(table=table, row_ids=ids, lock=True)}
            if len(locked) != len(ids):
                raise NotFound('Document table row not found.')
            changed = []
            result = []
            for item in rows:
                row = locked[str(item['row_id'])]
                if row.revision != item['expected_revision']:
                    raise DocumentTableConflict(table=table, row=row)
                cls.validate_writable(table=table, values=item['values'])
                values = cls.prepare_values(table=table, values={**row.values, **item['values']})
                if values != row.values:
                    row.values = values
                    row.revision += 1
                    row.updated_at = timezone.now()
                    changed.append(row)
                result.append(row)
            cls.validate_references(table=table, rows=[row.values for row in result])
            DocumentTableRow.objects.bulk_update(changed, ['values', 'revision', 'updated_at'], batch_size=200)
            return result

    @classmethod
    @transaction.atomic
    def bulk_delete_rows(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, rows):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = [item["row_id"] for item in rows]
        with row_history(table=table, user=user, operation=Operation.BULK_DELETE_ROWS, row_ids=history_ids):
            ids = [str(item['row_id']) for item in rows]
            if not ids or len(ids) > MAX_TABLE_BULK_ROWS or len(ids) != len(set(ids)):
                raise ValidationError('Invalid row identifiers.')
            locked = {str(row.id): row for row in DocumentTableSelector.get_rows_by_ids(table=table, row_ids=ids, lock=True)}
            if len(locked) != len(ids):
                raise NotFound('Document table row not found.')
            for item in rows:
                row = locked[str(item['row_id'])]
                if row.revision != item['expected_revision']:
                    raise DocumentTableConflict(table=table, row=row)
            table.rows.filter(id__in=ids).delete()
            return len(ids)


    @staticmethod
    def validate_payload(value):
        try:
            validate_json_size(json.loads(json.dumps(value, default=str)), MAX_TABLE_MUTATION_BYTES, "rows")
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc

    @classmethod
    def prepare_generated(cls, *, campaign, tables):
        from types import SimpleNamespace
        for data in tables.values():
            table = SimpleNamespace(columns=data["columns"], settings=data["settings"], document=SimpleNamespace(campaign=campaign))
            for row in data["rows"]:
                row["values"] = cls.prepare_values(table=table, values=row["values"])
            cls.validate_references(table=table, rows=[row["values"] for row in data["rows"]])

    @classmethod
    @transaction.atomic
    def create_table(cls, *, workspace_id, document_id, user, expected_updated_at, definition, position=None):
        document, membership = DocumentEditingService.get_locked_document(workspace_id=workspace_id, document_id=document_id, user=user, expected_updated_at=expected_updated_at, structure_edit=True)
        with document_history(document=document, user=user, operation=Operation.CREATE_TABLE):
            definition = deepcopy(definition)
            if definition.get("type") != "table":
                raise ValidationError("Expected a table section.")
            sections = document.structure_snapshot["sections"]
            if len(sections) >= MAX_TEMPLATE_SECTIONS or any(item["id"] == definition.get("id") for item in sections):
                raise ValidationError("Duplicate section or section limit exceeded.")
            position = len(sections) if position is None else position
            if type(position) is not int or not 0 <= position <= len(sections):
                raise ValidationError("Invalid section position.")
            sections.insert(position, definition)
            validate_structure(document.structure_snapshot)
            document.content["sections"][definition["id"]] = None
            document.updated_by = user
            DocumentService.save_document(document=document, update_fields=["structure_snapshot", "content", "updated_by", "updated_at"])
            return DocumentTable.objects.create(document=document, section_id=definition["id"], columns=definition["columns"], settings={})

    @classmethod
    @transaction.atomic
    def delete_table(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, confirm=False):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        document = table.document
        membership = DocumentService.get_membership(workspace_id=workspace_id, user=user)
        DocumentPermission.require_structure_edit(membership=membership, document=document)
        with document_history(document=document, user=user, operation=Operation.DELETE_TABLE):
            if confirm is not True:
                raise ValidationError("Table deletion requires confirmation.")
            document = table.document
            document.structure_snapshot["sections"] = [item for item in document.structure_snapshot["sections"] if item["id"] != table.section_id]
            document.content["sections"].pop(table.section_id)
            document.updated_by = user
            DocumentService.save_document(document=document, update_fields=["structure_snapshot", "content", "updated_by", "updated_at"])
            table.delete()

    @classmethod
    @transaction.atomic
    def update_columns(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, columns, confirm=False):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        document = table.document
        membership = DocumentService.get_membership(workspace_id=workspace_id, user=user)
        DocumentPermission.require_structure_edit(membership=membership, document=document)
        with document_history(document=document, user=user, operation=Operation.UPDATE_COLUMNS):
            columns = deepcopy(columns)
            try:
                DocumentTableValidator.validate_columns(columns)
            except DjangoValidationError as exc:
                raise ValidationError(exc.messages) from exc
            old = {column["id"]: column for column in table.columns}
            new = {column["id"]: column for column in columns}
            for key, column in old.items():
                if column.get("editable", True) is False and column["type"] != "calculated" and new.get(key) != column:
                    raise PermissionDenied("Read-only columns cannot be modified.")
            destructive = set(old) - set(new) or any(old[key]["type"] != new[key]["type"] for key in old.keys() & new.keys())
            if destructive and confirm is not True:
                raise ValidationError("Destructive schema changes require confirmation.")
            if columns == table.columns:
                return table
            table.columns = columns
            table.settings = {key: value for key, value in table.settings.items() if key != "formulas"}
            batch = []
            for row in table.rows.select_for_update().order_by("id").iterator(chunk_size=200):
                values = {key: deepcopy(row.values.get(key, column.get("default"))) if key in old and old[key]["type"] == column["type"] else deepcopy(column.get("default")) for key, column in new.items()}
                values = cls.prepare_values(table=table, values=values)
                if values != row.values:
                    row.values = values
                    row.revision += 1
                    row.updated_at = timezone.now()
                    batch.append(row)
                if len(batch) >= 200:
                    cls.validate_references(table=table, rows=[item.values for item in batch])
                    DocumentTableRow.objects.bulk_update(batch, ["values", "revision", "updated_at"])
                    batch.clear()
            if batch:
                cls.validate_references(table=table, rows=[item.values for item in batch])
                DocumentTableRow.objects.bulk_update(batch, ["values", "revision", "updated_at"])
            document = table.document
            for section in document.structure_snapshot["sections"]:
                if section["id"] == table.section_id:
                    section["columns"] = deepcopy(columns)
                    break
            document.updated_by = user
            DocumentService.save_document(document=document, update_fields=["structure_snapshot", "updated_by", "updated_at"])
            table.schema_revision += 1
            table.save(update_fields=["columns", "settings", "schema_revision", "updated_at"])
            DocumentTablePreference.objects.filter(table=table).delete()
            return table

    @classmethod
    @transaction.atomic
    def duplicate_row(cls, *, workspace_id, document_id, table_id, row_id, user, expected_schema_revision, expected_revision):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = []
        with row_history(table=table, user=user, operation=Operation.DUPLICATE_ROW, row_ids=history_ids):
            row = table.rows.filter(id=row_id).first()
            if row is None:
                raise NotFound("Document table row not found.")
            if row.revision != expected_revision:
                raise DocumentTableConflict(table=table, row=row)
            if table.rows.count() >= MAX_DOCUMENT_TABLE_ROWS or DocumentTableRow.objects.filter(table__document_id=document_id).count() >= MAX_DOCUMENT_TOTAL_ROWS:
                raise ValidationError("Row limit exceeded.")
            values = cls.prepare_values(table=table, values=deepcopy(row.values))
            cls.validate_references(table=table, rows=[values])
            result = DocumentTableRow.objects.create(table=table, position=table.rows.aggregate(last=Max("position"))["last"] + 1, values=values)
            history_ids.append(result.id)
            return result

    @classmethod
    @transaction.atomic
    def reorder_rows(cls, *, workspace_id, document_id, table_id, user, expected_schema_revision, rows):
        table = cls.lock_table(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user, expected_schema_revision=expected_schema_revision)
        history_ids = [item["row_id"] for item in rows]
        with row_history(table=table, user=user, operation=Operation.REORDER_ROWS, row_ids=history_ids):
            locked = {str(row.id): row for row in table.rows.select_for_update().order_by("id")}
            ids = [str(item["row_id"]) for item in rows]
            if len(ids) != len(locked) or set(ids) != set(locked):
                raise ValidationError("Supply every row exactly once.")
            changed = []
            for position, item in enumerate(rows):
                row = locked[str(item["row_id"])]
                if row.revision != item["expected_revision"]:
                    raise DocumentTableConflict(table=table, row=row)
                if row.position != position:
                    row.position = position
                    row.revision += 1
                    row.updated_at = timezone.now()
                    changed.append(row)
            DocumentTableRow.objects.bulk_update(changed, ["position", "revision", "updated_at"], batch_size=200)
            return [locked[key] for key in ids]

    @classmethod
    def get_preferences(cls, *, workspace_id, document_id, table_id, user):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        table = DocumentTableSelector.get_table(workspace=membership.workspace, document_id=document.id, table_id=table_id, include_archived=document.is_archived)
        preference = DocumentTablePreference.objects.filter(table=table, user=user).first()
        ids = [column["id"] for column in table.columns]
        defaults = {"visible_columns": ids, "column_order": ids.copy(), "column_widths": {}, "sorting": [], "filters": [], "page_size": TABLE_PAGE_SIZE}
        return {key: getattr(preference, key) if preference else value for key, value in defaults.items()}

    @classmethod
    @transaction.atomic
    def update_preferences(cls, *, workspace_id, document_id, table_id, user, data):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        table = DocumentTableSelector.get_table(workspace=membership.workspace, document_id=document.id, table_id=table_id, lock=True, include_archived=document.is_archived)
        current = cls.get_preferences(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user)
        if set(data) - set(current):
            raise ValidationError("Unknown preference field.")
        current.update(data)
        try:
            DocumentTableValidator.validate_preferences(columns=table.columns, preferences=current)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        DocumentTablePreference.objects.update_or_create(table=table, user=user, defaults=current)
        return current

    @classmethod
    @transaction.atomic
    def reset_preferences(cls, *, workspace_id, document_id, table_id, user):
        document, membership = DocumentService.get_details(workspace_id=workspace_id, document_id=document_id, user=user)
        table = DocumentTableSelector.get_table(workspace=membership.workspace, document_id=document.id, table_id=table_id, lock=True, include_archived=document.is_archived)
        DocumentTablePreference.objects.filter(table=table, user=user).delete()
        return cls.get_preferences(workspace_id=workspace_id, document_id=document_id, table_id=table_id, user=user)