import structlog
from django.db import transaction
from rest_framework.exceptions import ValidationError

from campaignflow.approvals.enums import ApprovalRequestStatus, ApprovalTargetType
from campaignflow.documents.permissions import (
    DocumentApprovalPermission, WorkspaceDocumentPermission,
)
from campaignflow.documents.selectors import DocumentSelector, DocumentVersionSelector

logger = structlog.get_logger(__name__)


class DocumentApprovalService:
    """Document-side approval integration; requests own workflow state.

    Mutation methods require an outer atomic transaction and a document row
    already locked in the shared Workspace/Client/Campaign/Document order.
    They must run after version persistence and before transaction commit.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Document approval operations require an atomic transaction.")

    @staticmethod
    def require_workspace(*, workspace, document):
        if document.campaign.workspace_id != workspace.pk:
            from rest_framework.exceptions import NotFound
            raise NotFound("Document not found.")

    @classmethod
    def validate_submission(cls, *, workspace, document, membership, user,
                            version_id=None, resubmit=False):
        """Validate the locked target and return its exact recorded head.

        Request creation, workflow eligibility and active-request uniqueness
        remain responsibilities of the Approvals request service.
        """
        cls.require_atomic_transaction()
        cls.require_workspace(workspace=workspace, document=document)
        membership = WorkspaceDocumentPermission.require_valid_membership(
            membership=membership, workspace_id=workspace.pk, user=user,
        )
        permission = (DocumentApprovalPermission.require_resubmit if resubmit
                      else DocumentApprovalPermission.require_submit)
        permission(membership=membership, document=document)
        version = DocumentVersionSelector.get_current_approval_version(
            workspace=workspace, document=document,
        )
        if version_id is not None:
            submitted = DocumentVersionSelector.get_approval_version(
                workspace=workspace, document_id=document.pk, version_id=version_id,
            )
            if submitted.pk != version.pk:
                raise ValidationError({"document_version": "Submit the current document version."})
        permission(membership=membership, document=document, version=version)
        return version

    @classmethod
    def get_summary(cls, *, workspace, document, membership, user):
        cls.require_workspace(workspace=workspace, document=document)
        membership = WorkspaceDocumentPermission.require_valid_membership(
            membership=membership, workspace_id=workspace.pk, user=user,
        )
        DocumentApprovalPermission.require_view_summary(
            membership=membership, document=document,
        )
        queryset = DocumentSelector.get_base_queryset(workspace=workspace).filter(pk=document.pk)
        summary = DocumentSelector.with_approval_summary(
            workspace=workspace, queryset=queryset,
        ).values('has_active_approval', 'latest_approval_id',
                 'latest_approval_status', 'latest_approval_version_id').first()
        if summary is None:
            from rest_framework.exceptions import NotFound
            raise NotFound("Document not found.")
        from campaignflow.documents.versioning import DocumentVersionService
        summary['is_currently_approved'] = bool(
            not summary['has_active_approval']
            and summary['latest_approval_status'] == ApprovalRequestStatus.APPROVED
            and DocumentVersionService.is_approval_version_current(
                workspace=workspace, document=document,
                version_id=summary['latest_approval_version_id'],
            )
        )
        return summary

    @classmethod
    def is_request_current(cls, *, workspace, document, approval_request):
        """Check the submitted immutable version against current lineage."""
        cls.require_workspace(workspace=workspace, document=document)
        if (approval_request.workspace_id != workspace.pk
                or approval_request.target_type != ApprovalTargetType.DOCUMENT
                or not approval_request.document_version_id
                or document.is_archived or document.campaign.is_archived
                or document.campaign.client.is_archived):
            return False
        from campaignflow.documents.versioning import DocumentVersionService
        return DocumentVersionService.is_approval_version_current(
            workspace=workspace, document=document,
            version_id=approval_request.document_version_id,
        )

    @classmethod
    def require_current_request(cls, *, workspace, document, approval_request):
        if not cls.is_request_current(workspace=workspace, document=document,
                                      approval_request=approval_request):
            raise ValidationError({'approval_request': 'The submitted document version is outdated.'})

    @classmethod
    def handle_document_mutation(cls, *, workspace, document, user=None):
        """Delegate superseding to the central lifecycle service, never rewrite decisions."""
        cls.require_atomic_transaction()
        cls.require_workspace(workspace=workspace, document=document)
        from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService
        result = ApprovalLifecycleService.handle_document_mutation(
            workspace=workspace, document=document,
        )
        transaction.on_commit(lambda: logger.info(
            'document_approval_mutation_processed', workspace_id=str(workspace.pk),
            document_id=str(document.pk),
        ))
        return result

    @classmethod
    def handle_document_archived(cls, *, workspace, document, user=None):
        cls.require_atomic_transaction()
        cls.require_workspace(workspace=workspace, document=document)
        if not document.is_archived:
            raise ValidationError({'document': 'Document must be archived first.'})
        from campaignflow.approvals.lifecycle_services import ApprovalLifecycleService
        result = ApprovalLifecycleService.handle_document_archived(
            workspace=workspace, document=document,
        )
        transaction.on_commit(lambda: logger.info(
            'document_approval_archive_processed', workspace_id=str(workspace.pk),
            document_id=str(document.pk),
        ))
        return result
