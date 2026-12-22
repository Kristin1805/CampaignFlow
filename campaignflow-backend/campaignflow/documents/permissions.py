from rest_framework.exceptions import NotFound, PermissionDenied

from campaignflow.documents.constants import DOCUMENT_EDITABLE_STATUSES
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class WorkspaceDocumentPermission:

    MANAGEMENT_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
    })

    ACCESS_ROLES = frozenset({
        WorkspaceMember.Role.ADMIN,
        WorkspaceMember.Role.MANAGER,
        WorkspaceMember.Role.MEMBER,
    })

    @staticmethod
    def require_authenticated(*, user):
        if not user or not user.is_authenticated or not user.is_active:
            raise PermissionDenied("Authentication required.")

    @classmethod
    def require_valid_membership(cls, *, membership, workspace_id, user):
        cls.require_authenticated(user=user)
        cls.require_workspace(membership=membership, workspace_id=workspace_id)
        if membership.user_id != user.id:
            raise PermissionDenied("Invalid workspace membership.")
        current = cls.get_membership(workspace_id=workspace_id, user=user)
        if current.id != membership.id or current.role != membership.role:
            raise PermissionDenied("Invalid workspace membership.")
        return current

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        cls.require_authenticated(user=user)

        membership = WorkspaceSelector.get_membership(
            workspace_id=workspace_id, user=user,
        )

        if membership is None:
            raise NotFound("Workspace not found.")

        return membership

    @classmethod
    def can_access(cls, *, membership):
        return membership.role in cls.ACCESS_ROLES

    @classmethod
    def is_management(cls, *, membership):
        return membership.role in cls.MANAGEMENT_ROLES

    @staticmethod
    def belongs_to_workspace(*, membership, workspace_id):
        return membership.workspace_id == workspace_id

    @classmethod
    def require_workspace(cls, *, membership, workspace_id):
        if not cls.belongs_to_workspace(
            membership=membership, workspace_id=workspace_id,
        ):
            raise NotFound("Resource not found.")


class TaskAttachmentPermission(WorkspaceDocumentPermission):

    @classmethod
    def require_upload(cls, *, membership, task=None):
        if not cls.can_access(membership=membership):
            raise PermissionDenied(
                "You do not have permission to upload attachments.",
            )

        if task is not None:
            cls.require_workspace(
                membership=membership,
                workspace_id=task.campaign.workspace_id,
            )

            if task.campaign.is_archived:
                raise PermissionDenied(
                    "Attachments cannot be uploaded to archived campaigns.",
                )

    @classmethod
    def require_delete(cls, *, membership, attachment, user):
        cls.require_authenticated(user=user)

        if membership.user_id != user.id:
            raise PermissionDenied("Invalid workspace membership.")

        cls.require_workspace(
            membership=membership,
            workspace_id=attachment.task.campaign.workspace_id,
        )

        if attachment.task.campaign.is_archived:
            raise PermissionDenied(
                "Attachments in archived campaigns cannot be deleted.",
            )

        if cls.is_management(membership=membership):
            return

        if (
            membership.role == WorkspaceMember.Role.MEMBER
            and attachment.uploaded_by_id == user.id
        ):
            return

        raise PermissionDenied(
            "You do not have permission to delete this attachment.",
        )


class DocumentTemplatePermission(WorkspaceDocumentPermission):

    @classmethod
    def can_view(cls, *, membership, template=None):
        if not cls.can_access(membership=membership):
            return False

        if template is not None:
            return cls.belongs_to_workspace(
                membership=membership,
                workspace_id=template.workspace_id,
            )

        return True

    @classmethod
    def require_view(cls, *, membership, template=None):
        if template is not None:
            cls.require_workspace(
                membership=membership,
                workspace_id=template.workspace_id,
            )

        if not cls.can_view(
            membership=membership, template=template,
        ):
            raise PermissionDenied(
                "You cannot view document templates.",
            )

    @classmethod
    def require_management(cls, *, membership):
        if not cls.is_management(membership=membership):
            raise PermissionDenied(
                "You cannot manage document templates.",
            )

    @classmethod
    def can_edit(cls, *, membership, template, allow_archived=False):
        return (
            cls.can_view(membership=membership, template=template)
            and cls.is_management(membership=membership)
            and not template.is_system
            and (allow_archived or not template.is_archived)
        )

    @classmethod
    def require_edit(cls, *, membership, template, allow_archived=False):
        cls.require_view(
            membership=membership, template=template,
        )

        cls.require_management(membership=membership)

        if template.is_system:
            raise PermissionDenied(
                "System templates cannot be modified. "
                "Duplicate the template instead.",
            )

        if template.is_archived and not allow_archived:
            raise PermissionDenied(
                "Archived templates cannot be modified.",
            )

    @classmethod
    def can_duplicate(cls, *, membership, template):
        return (
            cls.can_view(membership=membership, template=template)
            and cls.is_management(membership=membership)
            and not template.is_archived
        )

    @classmethod
    def require_duplicate(cls, *, membership, template):
        cls.require_view(
            membership=membership, template=template,
        )

        if not cls.can_duplicate(
            membership=membership, template=template,
        ):
            raise PermissionDenied(
                "You cannot duplicate this document template.",
            )

    @classmethod
    def can_restore(cls, *, membership, template):
        return (
            cls.can_view(membership=membership, template=template)
            and cls.is_management(membership=membership)
            and not template.is_system
            and template.is_archived
        )

    @classmethod
    def require_restore(cls, *, membership, template):
        cls.require_view(
            membership=membership, template=template,
        )

        if not cls.can_restore(
            membership=membership, template=template,
        ):
            raise PermissionDenied(
                "You cannot restore this document template.",
            )

    @classmethod
    def get_actions(cls, *, membership, template):
        can_view = cls.can_view(
            membership=membership, template=template,
        )

        can_edit = cls.can_edit(
            membership=membership, template=template,
        )

        return {
            "can_view": can_view,
            "can_edit": can_edit,
            "can_publish": can_edit,
            "can_duplicate": cls.can_duplicate(
                membership=membership, template=template,
            ),
            "can_archive": can_edit,
            "can_restore": cls.can_restore(
                membership=membership, template=template,
            ),
            "can_view_draft": (
                can_view and cls.is_management(membership=membership)
            ),
            "can_restore_version": can_edit,
        }


class DocumentPermission(WorkspaceDocumentPermission):

    @classmethod
    def get_membership(cls, *, workspace_id, user):
        membership = super().get_membership(
            workspace_id=workspace_id, user=user,
        )

        cls.require_view(membership=membership)

        return membership

    @staticmethod
    def is_active(*, document):
        return (
            not document.is_archived
            and not document.campaign.is_archived
        )

    @classmethod
    def can_view(cls, *, membership, document=None):
        if not cls.can_access(membership=membership):
            return False

        if document is not None:
            return cls.belongs_to_workspace(
                membership=membership,
                workspace_id=document.campaign.workspace_id,
            )

        return True

    @classmethod
    def require_view(cls, *, membership, document=None):
        if document is not None:
            cls.require_workspace(
                membership=membership,
                workspace_id=document.campaign.workspace_id,
            )

        if not cls.can_view(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot view workspace documents.",
            )

    @classmethod
    def require_management(cls, *, membership):
        if not cls.is_management(membership=membership):
            raise PermissionDenied(
                "You cannot manage workspace documents.",
            )

    @classmethod
    def require_create(cls, *, membership, campaign=None):
        cls.require_view(membership=membership)

        if campaign is not None:
            cls.require_workspace(
                membership=membership,
                workspace_id=campaign.workspace_id,
            )

            if campaign.is_archived:
                raise PermissionDenied(
                    "Documents cannot be created in archived campaigns.",
                )

    @classmethod
    def can_edit(cls, *, membership, document):
        if not cls.can_view(
            membership=membership, document=document,
        ):
            return False

        if not cls.is_active(document=document):
            return False

        if cls.is_management(membership=membership):
            return True

        return (
            membership.role == WorkspaceMember.Role.MEMBER
            and document.owner_id == membership.id
        )

    @classmethod
    def require_edit(cls, *, membership, document):
        cls.require_view(
            membership=membership, document=document,
        )

        if not cls.can_edit(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot edit this document.",
            )

    @classmethod
    def can_edit_content(cls, *, membership, document):
        return (
            cls.can_edit(membership=membership, document=document)
            and document.status in DOCUMENT_EDITABLE_STATUSES
        )

    @classmethod
    def require_content_edit(cls, *, membership, document):
        cls.require_edit(
            membership=membership, document=document,
        )

        if document.status not in DOCUMENT_EDITABLE_STATUSES:
            raise PermissionDenied(
                "Document content cannot be edited in its current state.",
            )

    @classmethod
    def can_edit_structure(cls, *, membership, document):
        return cls.can_edit_content(
            membership=membership, document=document,
        )

    @classmethod
    def require_structure_edit(cls, *, membership, document):
        cls.require_content_edit(
            membership=membership, document=document,
        )

    @classmethod
    def can_change_status(cls, *, membership, document):
        return cls.can_edit(
            membership=membership, document=document,
        )

    @classmethod
    def require_status_change(cls, *, membership, document):
        cls.require_edit(
            membership=membership, document=document,
        )

    @classmethod
    def can_change_owner(cls, *, membership, document):
        return (
            cls.can_view(membership=membership, document=document)
            and cls.is_management(membership=membership)
            and cls.is_active(document=document)
        )

    @classmethod
    def require_owner_change(cls, *, membership, document):
        cls.require_view(
            membership=membership, document=document,
        )

        if not cls.can_change_owner(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot change the document owner.",
            )

    @classmethod
    def can_duplicate(cls, *, membership, document):
        return (
            cls.can_view(membership=membership, document=document)
            and cls.is_active(document=document)
        )

    @classmethod
    def require_duplicate(cls, *, membership, document):
        cls.require_view(
            membership=membership, document=document,
        )

        if not cls.can_duplicate(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot duplicate this document.",
            )

    @classmethod
    def can_archive(cls, *, membership, document):
        return (
            cls.can_view(membership=membership, document=document)
            and cls.is_management(membership=membership)
            and cls.is_active(document=document)
        )

    @classmethod
    def require_archive(cls, *, membership, document):
        cls.require_view(
            membership=membership, document=document,
        )

        if not cls.can_archive(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot archive this document.",
            )

    @classmethod
    def can_restore(cls, *, membership, document):
        return (
            cls.can_view(membership=membership, document=document)
            and cls.is_management(membership=membership)
            and document.is_archived
            and not document.campaign.is_archived
        )

    @classmethod
    def require_restore(cls, *, membership, document):
        cls.require_view(
            membership=membership, document=document,
        )

        if not cls.can_restore(
            membership=membership, document=document,
        ):
            raise PermissionDenied(
                "You cannot restore this document.",
            )

    @classmethod
    def can_submit_for_approval(cls, *, membership, document, version=None):
        return DocumentApprovalPermission.can_submit(
            membership=membership, document=document, version=version,
        )

    @classmethod
    def require_submit_for_approval(cls, *, membership, document, version=None):
        DocumentApprovalPermission.require_submit(
            membership=membership, document=document, version=version,
        )

    @classmethod
    def get_actions(cls, *, membership, document):
        can_view = cls.can_view(
            membership=membership, document=document,
        )

        can_edit = cls.can_edit(
            membership=membership, document=document,
        )

        can_edit_content = cls.can_edit_content(
            membership=membership, document=document,
        )

        return {
            "can_view": can_view,
            **DocumentVersionPermission.get_actions(membership=membership, document=document),
            **DocumentApprovalPermission.get_actions(membership=membership, document=document),
            "can_edit": can_edit,
            "can_edit_content": can_edit_content,
            "can_edit_structure": can_edit_content,
            "can_change_status": can_edit,
            "can_change_owner": cls.can_change_owner(
                membership=membership, document=document,
            ),
            "can_view_tables": can_view,
            "can_edit_table_rows": can_edit_content,
            "can_edit_table_structure": can_edit_content,
            "can_manage_table_preferences": can_view,
            "can_duplicate": cls.can_duplicate(
                membership=membership, document=document,
            ),
            "can_archive": cls.can_archive(
                membership=membership, document=document,
            ),
            "can_restore": cls.can_restore(
                membership=membership, document=document,
            ),
        }


class DocumentTablePermission:

    @staticmethod
    def belongs_to_document(*, document, table):
        return table.document_id == document.id

    @staticmethod
    def belongs_to_table(*, table, row):
        return row.table_id == table.id

    @classmethod
    def require_document_scope(cls, *, document, table):
        if not cls.belongs_to_document(
            document=document, table=table,
        ):
            raise NotFound("Document table not found.")

    @classmethod
    def require_row_scope(cls, *, table, row):
        if not cls.belongs_to_table(table=table, row=row):
            raise NotFound("Document table row not found.")

    @classmethod
    def can_view(cls, *, membership, document, table=None):
        if not DocumentPermission.can_view(
            membership=membership, document=document,
        ):
            return False

        if table is not None:
            return cls.belongs_to_document(
                document=document, table=table,
            )

        return True

    @classmethod
    def require_view(cls, *, membership, document, table=None):
        DocumentPermission.require_view(
            membership=membership, document=document,
        )

        if table is not None:
            cls.require_document_scope(
                document=document, table=table,
            )

    @classmethod
    def can_edit_rows(cls, *, membership, document, table=None):
        return (
            cls.can_view(
                membership=membership, document=document, table=table,
            )
            and DocumentPermission.can_edit_content(
                membership=membership, document=document,
            )
        )

    @classmethod
    def require_row_edit(cls, *, membership, document, table, row=None):
        cls.require_view(
            membership=membership, document=document, table=table,
        )

        if row is not None:
            cls.require_row_scope(table=table, row=row)

        DocumentPermission.require_content_edit(
            membership=membership, document=document,
        )

    @classmethod
    def can_edit_structure(cls, *, membership, document, table=None):
        return (
            cls.can_view(
                membership=membership, document=document, table=table,
            )
            and DocumentPermission.can_edit_structure(
                membership=membership, document=document,
            )
        )

    @classmethod
    def require_structure_edit(cls, *, membership, document, table=None):
        cls.require_view(
            membership=membership, document=document, table=table,
        )

        DocumentPermission.require_structure_edit(
            membership=membership, document=document,
        )

    @classmethod
    def require_create(cls, *, membership, document):
        cls.require_structure_edit(
            membership=membership, document=document,
        )

    @classmethod
    def require_delete(cls, *, membership, document, table):
        cls.require_structure_edit(
            membership=membership, document=document, table=table,
        )

    @classmethod
    def require_bulk_edit(cls, *, membership, document, table):
        cls.require_row_edit(
            membership=membership, document=document, table=table,
        )

    @classmethod
    def require_column_edit(cls, *, membership, document, table):
        cls.require_structure_edit(
            membership=membership, document=document, table=table,
        )

    @staticmethod
    def can_edit_column(*, column):
        return (
            column.get("editable", True)
            and column.get("type") != "calculated"
        )

    @classmethod
    def require_cell_edit(
        cls, *, membership, document, table, column, row=None,
    ):
        cls.require_row_edit(
            membership=membership, document=document,
            table=table, row=row,
        )

        if not cls.can_edit_column(column=column):
            raise PermissionDenied(
                f"Column '{column['id']}' is read-only.",
            )

    @classmethod
    def require_writable_columns(
        cls, *, membership, document, table, column_ids,
    ):
        cls.require_row_edit(
            membership=membership, document=document, table=table,
        )

        columns = {
            column["id"]: column
            for column in table.columns
        }

        for column_id in column_ids:
            column = columns.get(column_id)

            if column is None:
                raise NotFound("Document table column not found.")

            if not cls.can_edit_column(column=column):
                raise PermissionDenied(
                    f"Column '{column_id}' is read-only.",
                )

    @classmethod
    def can_manage_preferences(cls, *, membership, document, table):
        return cls.can_view(
            membership=membership, document=document, table=table,
        )

    @classmethod
    def require_preferences(
        cls, *, membership, document, table, user, preference=None,
    ):
        WorkspaceDocumentPermission.require_authenticated(user=user)

        cls.require_view(
            membership=membership, document=document, table=table,
        )

        if membership.user_id != user.id:
            raise PermissionDenied("Invalid workspace membership.")

        if preference is not None:
            if (
                preference.table_id != table.id
                or preference.user_id != user.id
            ):
                raise NotFound("Document table preference not found.")

    @classmethod
    def get_column_actions(cls, *, membership, document, table, column):
        can_edit_rows = cls.can_edit_rows(
            membership=membership, document=document, table=table,
        )

        can_edit_structure = cls.can_edit_structure(
            membership=membership, document=document, table=table,
        )

        is_writable = cls.can_edit_column(column=column)

        return {
            "can_edit_cells": can_edit_rows and is_writable,
            "can_edit_definition": can_edit_structure,
            "can_delete": can_edit_structure,
            "can_reorder": can_edit_structure,
        }

    @classmethod
    def get_actions(cls, *, membership, document, table):
        can_view = cls.can_view(
            membership=membership, document=document, table=table,
        )

        can_edit_rows = cls.can_edit_rows(
            membership=membership, document=document, table=table,
        )

        can_edit_structure = cls.can_edit_structure(
            membership=membership, document=document, table=table,
        )

        return {
            "can_view": can_view,
            "can_edit_rows": can_edit_rows,
            "can_create_rows": can_edit_rows,
            "can_update_rows": can_edit_rows,
            "can_delete_rows": can_edit_rows,
            "can_duplicate_rows": can_edit_rows,
            "can_reorder_rows": can_edit_rows,
            "can_edit_cells": can_edit_rows,
            "can_bulk_update": can_edit_rows,
            "can_bulk_create": can_edit_rows,
            "can_bulk_delete": can_edit_rows,
            "can_paste": can_edit_rows,
            "can_edit_structure": can_edit_structure,
            "can_create_columns": can_edit_structure,
            "can_update_columns": can_edit_structure,
            "can_delete_columns": can_edit_structure,
            "can_reorder_columns": can_edit_structure,
            "can_manage_formulas": can_edit_structure,
            "can_manage_aggregations": can_edit_structure,
            "can_delete_table": can_edit_structure,
            "can_filter": can_view,
            "can_sort": can_view,
            "can_search": can_view,
            "can_view_aggregations": can_view,
            "can_manage_preferences": can_view,
        }

class DocumentVersionPermission(WorkspaceDocumentPermission):
    """Workspace-scoped authorization for immutable document history."""

    @staticmethod
    def belongs_to_document(*, document, version):
        return version.document_id == document.id

    @classmethod
    def require_version_scope(cls, *, document, version):
        if not cls.belongs_to_document(document=document, version=version):
            raise NotFound("Document version not found.")

    @classmethod
    def can_view(cls, *, membership, document, version=None):
        return (DocumentPermission.can_view(membership=membership, document=document)
                and not document.campaign.is_archived
                and (version is None or cls.belongs_to_document(document=document, version=version)))

    @classmethod
    def require_view(cls, *, membership, document, version=None):
        DocumentPermission.require_view(membership=membership, document=document)
        if document.campaign.is_archived:
            raise NotFound("Document not found.")
        if version is not None:
            cls.require_version_scope(document=document, version=version)

    @classmethod
    def can_compare(cls, *, membership, document, source_version=None, target_version=None):
        return (cls.can_view(membership=membership, document=document, version=source_version)
                and cls.can_view(membership=membership, document=document, version=target_version))

    @classmethod
    def require_compare(cls, *, membership, document, source_version=None, target_version=None):
        cls.require_view(membership=membership, document=document, version=source_version)
        cls.require_view(membership=membership, document=document, version=target_version)

    @classmethod
    def can_checkpoint(cls, *, membership, document):
        return cls.can_view(membership=membership, document=document) and DocumentPermission.can_edit(membership=membership, document=document)

    @classmethod
    def require_checkpoint(cls, *, membership, document):
        cls.require_view(membership=membership, document=document)
        if not cls.can_checkpoint(membership=membership, document=document):
            raise PermissionDenied("You cannot create a document checkpoint.")

    @classmethod
    def can_restore(cls, *, membership, document, version=None):
        return (cls.can_view(membership=membership, document=document, version=version)
                and cls.is_management(membership=membership)
                and DocumentPermission.can_edit(membership=membership, document=document))

    @classmethod
    def require_restore(cls, *, membership, document, version=None):
        cls.require_view(membership=membership, document=document, version=version)
        if not cls.can_restore(membership=membership, document=document, version=version):
            raise PermissionDenied("You cannot restore this document version.")

    @classmethod
    def can_restore_preview(cls, *, membership, document, version=None):
        return cls.can_restore(membership=membership, document=document, version=version)

    @classmethod
    def require_restore_preview(cls, *, membership, document, version=None):
        cls.require_restore(membership=membership, document=document, version=version)

    @classmethod
    def get_actions(cls, *, membership, document):
        can_view = cls.can_view(membership=membership, document=document)
        can_restore = cls.can_restore(membership=membership, document=document)
        return {
            "can_view_versions": can_view,
            "can_compare_versions": can_view,
            "can_create_checkpoint": cls.can_checkpoint(membership=membership, document=document),
            "can_preview_restore_version": can_restore,
            "can_restore_version": can_restore,
        }

class DocumentApprovalPermission(WorkspaceDocumentPermission):
    """Internal target authorization; workflow state is enforced by services."""

    @classmethod
    def can_view_summary(cls, *, membership, document):
        return DocumentPermission.can_view(
            membership=membership, document=document,
        )

    @classmethod
    def require_view_summary(cls, *, membership, document):
        DocumentPermission.require_view(
            membership=membership, document=document,
        )

    @classmethod
    def can_submit(cls, *, membership, document, version=None):
        if not DocumentPermission.can_edit(
            membership=membership, document=document,
        ):
            return False

        campaign = document.campaign
        if campaign.client_id is not None:
            if (
                campaign.client.workspace_id != membership.workspace_id
                or campaign.client.is_archived
            ):
                return False

        if document.status not in DOCUMENT_EDITABLE_STATUSES:
            return False

        if version is not None:
            return DocumentVersionPermission.can_view(
                membership=membership, document=document, version=version,
            )

        return True

    @classmethod
    def require_submit(cls, *, membership, document, version=None):
        DocumentPermission.require_view(
            membership=membership, document=document,
        )
        if version is not None:
            DocumentVersionPermission.require_version_scope(
                document=document, version=version,
            )
        if not cls.can_submit(
            membership=membership, document=document, version=version,
        ):
            raise PermissionDenied("You cannot submit this document for approval.")

    @classmethod
    def can_resubmit(cls, *, membership, document, version=None):
        return cls.can_submit(
            membership=membership, document=document, version=version,
        )

    @classmethod
    def require_resubmit(cls, *, membership, document, version=None):
        cls.require_submit(
            membership=membership, document=document, version=version,
        )

    @classmethod
    def get_actions(cls, *, membership, document):
        can_submit = cls.can_submit(membership=membership, document=document)
        return {
            "can_view_approval_summary": cls.can_view_summary(
                membership=membership, document=document,
            ),
            "can_submit_for_approval": can_submit,
            "can_resubmit_for_approval": can_submit,
        }