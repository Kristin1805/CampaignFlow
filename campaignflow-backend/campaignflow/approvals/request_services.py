import structlog

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from campaignflow.approvals.models import (
    ApprovalRequest,
    ApprovalRequestStage,
    ApprovalRequestReviewer,
)

from campaignflow.approvals.enums import (
    ApprovalTargetType,
    ApprovalStageType,
    ApprovalRequestStatus,
    ApprovalStageStatus,
    ApprovalReviewerStatus,
)

from campaignflow.approvals.constants import (
    APPROVAL_BULK_CREATE_BATCH_SIZE,
    APPROVAL_STAGE_INITIAL_POSITION,
    APPROVAL_REQUEST_ACTIVE_STATUSES,
    APPROVAL_REQUEST_RESUBMISSION_STATUSES,
    APPROVAL_REQUEST_STATUS_UPDATE_FIELDS,
)

from campaignflow.approvals.selectors import (
    ApprovalWorkflowSelector,
    ApprovalRequestSelector,
    ClientReviewerAccessSelector,
)

from campaignflow.approvals.permissions import (
    ApprovalRequestPermission,
    ApprovalWorkflowPermission,
)

from campaignflow.approvals.validators import (
    ApprovalRequestValidator,
    ApprovalWorkflowValidator,
    ApprovalWorkflowStageValidator,
    ApprovalReviewerValidator,
    ApprovalTransitionValidator,
)

from campaignflow.approvals.snapshots import ApprovalSnapshotService
from campaignflow.approvals.workflow_services import ApprovalWorkflowService

from campaignflow.organization.models import Workspace
from campaignflow.organization.selectors import WorkspaceSelector
from campaignflow.clients.selectors import ClientSelector
from campaignflow.campaigns.models import Campaign
from campaignflow.content.models import ContentItem
from campaignflow.documents.models import Document
from campaignflow.documents.versioning import DocumentVersionService


logger = structlog.get_logger(__name__)


class ApprovalRequestService:
    """
    Application service responsible for approval submission,
    resubmission and runtime workflow initialization.

    Runtime approval configuration is independent of subsequent
    workflow configuration changes.
    """

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Approval request mutations require an active transaction.")

    @staticmethod
    def validate_model(instance):
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @staticmethod
    def validate_actor(*, workspace, membership, user):
        ApprovalRequestPermission.require_internal_member(
            membership=membership, workspace_id=workspace.id, user=user,
        )

    @classmethod
    def get_current_membership(cls, *, workspace, membership, user):
        cls.validate_actor(workspace=workspace, membership=membership, user=user)

        current_membership = WorkspaceSelector.get_membership(
            workspace_id=workspace.id, user=user,
        )

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        cls.validate_actor(
            workspace=workspace, membership=current_membership, user=user,
        )

        return current_membership

    @classmethod
    def get_locked_workspace(cls, *, workspace):
        cls.require_atomic_transaction()

        locked_workspace = Workspace.objects.select_for_update().filter(pk=workspace.id).first()

        if locked_workspace is None:
            raise NotFound("Workspace not found.")

        return locked_workspace

    @classmethod
    def get_locked_client(cls, *, workspace, client_id):
        cls.require_atomic_transaction()

        if client_id is None:
            return None

        client = ClientSelector.get_by_id(
            workspace=workspace, client_id=client_id, include_archived=True, lock=True,
        )

        if client is None:
            raise NotFound("Client not found.")

        ApprovalWorkflowValidator.validate_client_scope(workspace, client)

        return client

    @staticmethod
    def get_target_id(*, target_type, content_item_id=None, document_id=None):
        if target_type == ApprovalTargetType.CONTENT:
            return content_item_id

        if target_type == ApprovalTargetType.DOCUMENT:
            return document_id

        raise ValidationError({"target_type": "Unsupported approval target type."})

    @staticmethod
    def get_target_model(target_type):
        if target_type == ApprovalTargetType.CONTENT:
            return ContentItem

        if target_type == ApprovalTargetType.DOCUMENT:
            return Document

        raise ValidationError({"target_type": "Unsupported approval target type."})

    @classmethod
    def get_target_scope(cls, *, workspace, target_type, target_id):
        model = cls.get_target_model(target_type)

        scope = model.objects.filter(
            id=target_id,
            campaign__workspace_id=workspace.id,
        ).values(
            "campaign_id",
            "campaign__client_id",
        ).first()

        if scope is None:
            raise NotFound("Approval target not found.")

        return scope

    @classmethod
    def get_locked_campaign(cls, *, workspace, campaign_id):
        cls.require_atomic_transaction()

        campaign = Campaign.objects.filter(
            id=campaign_id,
            workspace_id=workspace.id,
        ).select_related(
            "client",
        ).select_for_update(
            of=("self",),
        ).first()

        if campaign is None:
            raise NotFound("Campaign not found.")

        ApprovalRequestValidator.validate_campaign(campaign, workspace.id)

        return campaign

    @classmethod
    def get_locked_content_item(cls, *, workspace, campaign, content_item_id):
        cls.require_atomic_transaction()

        content_item = ContentItem.objects.filter(
            id=content_item_id,
            campaign_id=campaign.id,
            campaign__workspace_id=workspace.id,
        ).select_related(
            "campaign",
            "campaign__client",
            "platform",
            "content_format",
        ).select_for_update(
            of=("self",),
        ).first()

        if content_item is None:
            raise NotFound("Content item not found.")

        ApprovalRequestValidator.validate_content_target(
            content_item, campaign.id,
        )

        if content_item.is_archived:
            raise ValidationError({
                "content_item_id": "Archived content cannot be submitted for approval.",
            })

        return content_item

    @classmethod
    def get_locked_document(cls, *, workspace, campaign, document_id):
        cls.require_atomic_transaction()

        document = DocumentVersionService.lock_document(
            workspace=workspace, document_id=document_id,
        )

        if document.campaign_id != campaign.id:
            raise NotFound("Document not found.")

        if document.is_archived:
            raise ValidationError({
                "document_id": "Archived documents cannot be submitted for approval.",
            })

        return document

    @classmethod
    def get_locked_target(cls, *, workspace, campaign, target_type, target_id):
        if target_type == ApprovalTargetType.CONTENT:
            return cls.get_locked_content_item(
                workspace=workspace, campaign=campaign, content_item_id=target_id,
            )

        if target_type == ApprovalTargetType.DOCUMENT:
            return cls.get_locked_document(
                workspace=workspace, campaign=campaign, document_id=target_id,
            )

        raise ValidationError({"target_type": "Unsupported approval target type."})

    @classmethod
    def get_locked_target_context(cls, *, workspace, target_type, target_id):
        cls.require_atomic_transaction()

        scope = cls.get_target_scope(
            workspace=workspace, target_type=target_type, target_id=target_id,
        )

        client = cls.get_locked_client(
            workspace=workspace, client_id=scope["campaign__client_id"],
        )

        campaign = cls.get_locked_campaign(
            workspace=workspace, campaign_id=scope["campaign_id"],
        )

        expected_client_id = client.id if client is not None else None

        if campaign.client_id != expected_client_id:
            raise ValidationError({
                "campaign": "Campaign client has changed. Please retry.",
            })

        target = cls.get_locked_target(
            workspace=workspace, campaign=campaign,
            target_type=target_type, target_id=target_id,
        )

        return campaign, client, target

    @classmethod
    def get_locked_workflow(cls, *, workspace, workflow_id):
        cls.require_atomic_transaction()

        workflow = ApprovalWorkflowSelector.get_for_update(
            workspace_id=workspace.id,
            workflow_id=workflow_id,
            include_inactive=True,
            include_archived_clients=False,
            with_configuration=True,
        )

        if workflow is None:
            raise NotFound("Approval workflow not found.")

        ApprovalWorkflowValidator.validate_active_workflow(workflow)

        return workflow

    @staticmethod
    def validate_workflow_scope(*, workspace, campaign, workflow, target_type):
        ApprovalWorkflowValidator.validate_workflow_scope(
            workflow=workflow,
            workspace_id=workspace.id,
            target_type=target_type,
            client_id=campaign.client_id,
        )

        if workflow.client_id is not None and workflow.client_id != campaign.client_id:
            raise ValidationError({
                "workflow_id": "The workflow does not belong to the target client.",
            })

    @staticmethod
    def get_workflow_stages(workflow):
        stages = getattr(workflow, "prefetched_stages", None)

        if stages is None:
            raise RuntimeError("Workflow stages must be prefetched.")

        if not stages:
            raise ValidationError({
                "workflow_id": "The workflow does not contain any approval stages.",
            })

        return sorted(stages, key=lambda stage: stage.position)

    @staticmethod
    def get_workflow_stage_reviewers(stage):
        reviewers = getattr(stage, "prefetched_reviewers", None)

        if reviewers is None:
            raise RuntimeError("Workflow stage reviewers must be prefetched.")

        if not reviewers:
            raise ValidationError({
                "workflow_id": f"Stage '{stage.name}' does not contain any reviewers.",
            })

        return reviewers

    @classmethod
    def build_runtime_configuration(cls, *, workspace, workflow, client, requested_by):
        stages = cls.get_workflow_stages(workflow)

        configuration = ApprovalWorkflowService.get_configuration(
            workspace=workspace, workflow=workflow,
        )

        configuration = ApprovalWorkflowService.validate_configuration(
            workspace=workspace, client=client, stages=configuration,
        )

        source_stages_by_position = {
            stage.position: stage
            for stage in stages
        }

        reviewer_ids = {
            reviewer_id
            for stage in configuration
            for reviewer_id in stage["reviewer_ids"]
        }

        members_by_id = ClientReviewerAccessSelector.get_members_by_ids(
            workspace_id=workspace.id,
            member_ids=reviewer_ids,
            active_only=True,
        )

        if len(members_by_id) != len(reviewer_ids):
            raise ValidationError({
                "workflow_id": "The workflow contains inactive or invalid reviewers.",
            })

        client_id = client.id if client is not None else None

        client_reviewer_ids = {
            reviewer_id
            for stage in configuration
            if stage["stage_type"] == ApprovalStageType.CLIENT
            for reviewer_id in stage["reviewer_ids"]
        }

        active_client_member_ids = set()

        if client_reviewer_ids:
            if client_id is None:
                raise ValidationError({
                    "workflow_id": "Client approval stages require a client.",
                })

            active_client_member_ids = ClientReviewerAccessSelector.get_active_member_ids(
                workspace_id=workspace.id,
                client_id=client_id,
                member_ids=client_reviewer_ids,
            )

        runtime_configuration = []

        for stage_data in configuration:
            source_stage = source_stages_by_position.get(stage_data["position"])

            if source_stage is None:
                raise ValidationError({
                    "workflow_id": "Invalid workflow stage configuration.",
                })

            ApprovalWorkflowStageValidator.validate_client_stage_scope(
                stage_data["stage_type"], client_id,
            )

            ApprovalReviewerValidator.validate_stage_reviewers(
                reviewer_ids=stage_data["reviewer_ids"],
                members_by_id=members_by_id,
                workspace_id=workspace.id,
                stage_type=stage_data["stage_type"],
                client_id=client_id,
                active_client_member_ids=active_client_member_ids,
                requested_by_id=requested_by.id,
            )

            runtime_configuration.append({
                "source_stage_id": source_stage.id,
                "name": stage_data["name"],
                "position": stage_data["position"],
                "stage_type": stage_data["stage_type"],
                "policy": stage_data["policy"],
                "reviewer_ids": tuple(stage_data["reviewer_ids"]),
            })

        return runtime_configuration

    @staticmethod
    def validate_supported_configuration(*, target_type, runtime_configuration):
        if target_type == ApprovalTargetType.DOCUMENT:
            has_client_stages = any(
                stage["stage_type"] == ApprovalStageType.CLIENT
                for stage in runtime_configuration
            )

            if has_client_stages:
                raise ValidationError({
                    "workflow_id": (
                        "Document approval workflows support internal stages only."
                    ),
                })

    @classmethod
    def get_active_request(cls, *, workspace, target_type, target_id, for_update=False):
        if for_update:
            cls.require_atomic_transaction()

        return ApprovalRequestSelector.get_active_for_target(
            workspace_id=workspace.id,
            target_type=target_type,
            target_id=target_id,
            for_update=for_update,
        )

    @classmethod
    def validate_no_active_request(cls, *, workspace, target_type, target_id):
        active_request = cls.get_active_request(
            workspace=workspace,
            target_type=target_type,
            target_id=target_id,
            for_update=True,
        )

        ApprovalRequestValidator.validate_no_active_request(active_request)

    @classmethod
    def get_previous_request(cls, *, workspace, previous_request_id):
        cls.require_atomic_transaction()

        if previous_request_id is None:
            return None

        previous_request = ApprovalRequestSelector.get_for_update(
            workspace_id=workspace.id,
            request_id=previous_request_id,
            include_archived=True,
            include_snapshot=True,
        )

        if previous_request is None:
            raise NotFound("Previous approval request not found.")

        return previous_request

    @classmethod
    def validate_previous_request(
        cls, *, workspace, campaign, target_type, target, previous_request,
    ):
        if previous_request is None:
            return

        ApprovalRequestValidator.validate_previous_request(
            previous_request=previous_request,
            workspace_id=workspace.id,
            campaign_id=campaign.id,
            target_type=target_type,
            content_item_id=target.id if target_type == ApprovalTargetType.CONTENT else None,
            document_id=target.id if target_type == ApprovalTargetType.DOCUMENT else None,
        )

        if previous_request.status not in APPROVAL_REQUEST_RESUBMISSION_STATUSES:
            raise ValidationError({
                "previous_request_id": "This approval request cannot be resubmitted.",
            })

        if previous_request.client_id != campaign.client_id:
            raise ValidationError({
                "previous_request_id": "The previous request belongs to a different client scope.",
            })

        latest_request = ApprovalRequestSelector.get_latest_for_target(
            workspace_id=workspace.id,
            target_type=target_type,
            target_id=target.id,
            include_archived=True,
        )

        if latest_request is None or latest_request.id != previous_request.id:
            raise ValidationError({
                "previous_request_id": "Only the latest approval request can be resubmitted.",
            })

    @staticmethod
    def validate_resubmission_snapshot(*, workspace, target, previous_request, snapshot_data):
        if previous_request is None:
            return

        document_version = snapshot_data.get("document_version")

        ApprovalRequestValidator.validate_resubmission_changed(
            previous_request=previous_request,
            content_snapshot_hash=snapshot_data.get("content_snapshot_hash"),
            document_version_id=document_version.id if document_version is not None else None,
        )

        if (
            previous_request.target_type == ApprovalTargetType.DOCUMENT
            and previous_request.status == ApprovalRequestStatus.CHANGES_REQUESTED
            and DocumentVersionService.is_approval_version_current(
                workspace=workspace, document=target,
                version_id=previous_request.document_version_id,
            )
        ):
            raise ValidationError({
                "document_version_id": "Make a material document change before resubmission; a checkpoint is not enough.",
            })

    @staticmethod
    def capture_target_snapshot(*, workspace, target_type, target, document_version_id=None):
        return ApprovalSnapshotService.capture(
            workspace=workspace,
            target_type=target_type,
            content_item=target if target_type == ApprovalTargetType.CONTENT else None,
            document=target if target_type == ApprovalTargetType.DOCUMENT else None,
            document_version_id=document_version_id,
        )

    @classmethod
    def _create_request(
        cls, *, workspace, campaign, client, workflow, target_type,
        target, requested_by, submission_message, previous_request, snapshot_data,
    ):
        cls.require_atomic_transaction()

        approval_request = ApprovalRequest(
            workspace=workspace,
            campaign=campaign,
            client=client,
            workflow=workflow,
            workflow_name=workflow.name,
            workflow_revision=workflow.revision,
            target_type=target_type,
            previous_request=previous_request,
            requested_by=requested_by,
            submission_message=submission_message,
            status=ApprovalRequestStatus.PENDING,
            **snapshot_data,
        )

        cls.validate_model(approval_request)

        try:
            with transaction.atomic():
                approval_request.save(force_insert=True)

        except IntegrityError as exc:
            active_request = cls.get_active_request(
                workspace=workspace,
                target_type=target_type,
                target_id=target.id,
            )

            if active_request is not None:
                raise ValidationError({
                    "approval_request": "An active approval request already exists for this target.",
                }) from exc

            raise

        return approval_request

    @classmethod
    def _create_runtime_stages(cls, *, approval_request, runtime_configuration, now):
        cls.require_atomic_transaction()

        stage_instances = [
            ApprovalRequestStage(
                request=approval_request,
                source_stage_id=stage["source_stage_id"],
                name=stage["name"],
                position=stage["position"],
                stage_type=stage["stage_type"],
                policy=stage["policy"],
                status=ApprovalStageStatus.WAITING,
                started_at=None,
                completed_at=None,
                created_at=now,
                updated_at=now,
            )
            for stage in runtime_configuration
        ]

        ApprovalRequestStage.objects.bulk_create(
            stage_instances,
            batch_size=APPROVAL_BULK_CREATE_BATCH_SIZE,
        )

        return stage_instances

    @classmethod
    def _create_runtime_reviewers(
        cls, *, runtime_stages, runtime_configuration, now,
    ):
        cls.require_atomic_transaction()

        stages_by_position = {
            stage.position: stage
            for stage in runtime_stages
        }

        reviewer_instances = []

        for stage_data in runtime_configuration:
            runtime_stage = stages_by_position.get(stage_data["position"])

            if runtime_stage is None:
                raise RuntimeError("Runtime approval stage was not created.")

            reviewer_instances.extend(
                ApprovalRequestReviewer(
                    stage=runtime_stage,
                    member_id=reviewer_id,
                    status=ApprovalReviewerStatus.WAITING,
                    activated_at=None,
                    completed_at=None,
                    created_at=now,
                    updated_at=now,
                )
                for reviewer_id in stage_data["reviewer_ids"]
            )

        ApprovalRequestReviewer.objects.bulk_create(
            reviewer_instances,
            batch_size=APPROVAL_BULK_CREATE_BATCH_SIZE,
        )

        return reviewer_instances

    @classmethod
    def _activate_initial_stage(
        cls, *, approval_request, runtime_stages, runtime_reviewers, now,
    ):
        cls.require_atomic_transaction()

        first_stage = next(
            (
                stage for stage in runtime_stages
                if stage.position == APPROVAL_STAGE_INITIAL_POSITION
            ),
            None,
        )

        if first_stage is None:
            raise RuntimeError("Initial approval stage is missing.")

        first_stage_reviewers = [
            reviewer
            for reviewer in runtime_reviewers
            if reviewer.stage_id == first_stage.id
        ]

        if not first_stage_reviewers:
            raise RuntimeError("Initial approval stage has no reviewers.")

        ApprovalTransitionValidator.validate_stage_transition(
            first_stage.status, ApprovalStageStatus.PENDING,
        )

        ApprovalTransitionValidator.validate_request_transition(
            approval_request.status, ApprovalRequestStatus.IN_PROGRESS,
        )

        first_stage.status = ApprovalStageStatus.PENDING
        first_stage.started_at = now

        first_stage.save(update_fields=(
            "status", "started_at", "updated_at",
        ))

        for reviewer in first_stage_reviewers:
            ApprovalTransitionValidator.validate_reviewer_transition(
                reviewer.status, ApprovalReviewerStatus.PENDING,
            )

            reviewer.status = ApprovalReviewerStatus.PENDING
            reviewer.activated_at = now
            reviewer.updated_at = now

        ApprovalRequestReviewer.objects.bulk_update(
            first_stage_reviewers,
            fields=("status", "activated_at", "updated_at"),
            batch_size=APPROVAL_BULK_CREATE_BATCH_SIZE,
        )

        approval_request.status = ApprovalRequestStatus.IN_PROGRESS

        approval_request.save(
            update_fields=APPROVAL_REQUEST_STATUS_UPDATE_FIELDS,
        )

        return first_stage

    @classmethod
    def _initialize_runtime_workflow(cls, *, approval_request, runtime_configuration):
        cls.require_atomic_transaction()

        now = timezone.now()

        runtime_stages = cls._create_runtime_stages(
            approval_request=approval_request,
            runtime_configuration=runtime_configuration,
            now=now,
        )

        runtime_reviewers = cls._create_runtime_reviewers(
            runtime_stages=runtime_stages,
            runtime_configuration=runtime_configuration,
            now=now,
        )

        cls._activate_initial_stage(
            approval_request=approval_request,
            runtime_stages=runtime_stages,
            runtime_reviewers=runtime_reviewers,
            now=now,
        )

        return approval_request

    @staticmethod
    def get_request_details(*, workspace, request_id):
        approval_request = ApprovalRequestSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=request_id,
            include_archived=False,
            include_snapshot=False,
        )

        if approval_request is None:
            raise NotFound("Approval request not found.")

        return approval_request

    @classmethod
    @transaction.atomic
    def submit(cls, *, workspace, membership, user, data):
        cls.validate_actor(
            workspace=workspace, membership=membership, user=user,
        )

        validated_data = ApprovalRequestValidator.validate_create_data(data)

        target_type = validated_data["target_type"]

        target_id = cls.get_target_id(
            target_type=target_type,
            content_item_id=validated_data.get("content_item_id"),
            document_id=validated_data.get("document_id"),
        )

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        campaign, client, target = cls.get_locked_target_context(
            workspace=workspace,
            target_type=target_type,
            target_id=target_id,
        )

        workflow = cls.get_locked_workflow(
            workspace=workspace,
            workflow_id=validated_data["workflow_id"],
        )

        ApprovalWorkflowPermission.require_use(
            membership=membership, workflow=workflow, user=user,
        )

        cls.validate_workflow_scope(
            workspace=workspace,
            campaign=campaign,
            workflow=workflow,
            target_type=target_type,
        )

        ApprovalRequestPermission.require_submit(
            membership=membership,
            target_type=target_type,
            target=target,
            workflow=workflow,
            user=user,
        )

        if target_type == ApprovalTargetType.CONTENT:
            from campaignflow.content.approval_services import ContentApprovalService

            ContentApprovalService.validate_submission(
                workspace=workspace, content_item=target, membership=membership, user=user,
            )
        else:
            cls.validate_no_active_request(
                workspace=workspace, target_type=target_type, target_id=target.id,
            )

        previous_request = cls.get_previous_request(
            workspace=workspace,
            previous_request_id=validated_data.get("previous_request_id"),
        )

        if previous_request is None:
            latest = ApprovalRequestSelector.get_latest_for_target(
                workspace_id=workspace.pk,
                target_type=target_type,
                target_id=target.pk,
                include_archived=True,
            )
            if latest is not None and latest.status == ApprovalRequestStatus.CHANGES_REQUESTED:
                previous_request = cls.get_previous_request(
                    workspace=workspace, previous_request_id=latest.pk,
                )

        cls.validate_previous_request(
            workspace=workspace,
            campaign=campaign,
            target_type=target_type,
            target=target,
            previous_request=previous_request,
        )

        if previous_request is not None:
            ApprovalRequestPermission.require_resubmit(
                membership=membership,
                previous_request=previous_request,
                target=target,
                workflow=workflow,
                user=user,
            )

        if target_type == ApprovalTargetType.DOCUMENT:
            from campaignflow.documents.approval_services import DocumentApprovalService

            DocumentApprovalService.validate_submission(
                workspace=workspace, document=target, membership=membership,
                user=user, version_id=validated_data.get("document_version_id"),
                resubmit=previous_request is not None,
            )

        runtime_configuration = cls.build_runtime_configuration(
            workspace=workspace,
            workflow=workflow,
            client=client,
            requested_by=user,
        )

        cls.validate_supported_configuration(
            target_type=target_type,
            runtime_configuration=runtime_configuration,
        )

        snapshot_data = cls.capture_target_snapshot(
            workspace=workspace,
            target_type=target_type,
            target=target,
            document_version_id=validated_data.get("document_version_id"),
        )

        cls.validate_resubmission_snapshot(
            workspace=workspace,
            target=target,
            previous_request=previous_request,
            snapshot_data=snapshot_data,
        )

        approval_request = cls._create_request(
            workspace=workspace,
            campaign=campaign,
            client=client,
            workflow=workflow,
            target_type=target_type,
            target=target,
            requested_by=user,
            submission_message=validated_data["submission_message"],
            previous_request=previous_request,
            snapshot_data=snapshot_data,
        )

        cls._initialize_runtime_workflow(
            approval_request=approval_request,
            runtime_configuration=runtime_configuration,
        )

        if target_type == ApprovalTargetType.CONTENT:
            ContentApprovalService.handle_submission(
                workspace=workspace, content_item=target, approval_request=approval_request, user=user,
            )

        event = {
            "workspace_id": str(workspace.pk),
            "request_id": str(approval_request.pk),
            "workflow_id": str(workflow.pk),
            "target_type": str(target_type),
            "target_id": str(target.pk),
            "requested_by_id": str(user.pk),
        }
        transaction.on_commit(lambda: logger.info("approval_request_submitted", **event))

        return cls.get_request_details(
            workspace=workspace,
            request_id=approval_request.id,
        )

    @classmethod
    def submit_content(
        cls, *, workspace, membership, user, workflow_id,
        content_item_id, submission_message="", previous_request_id=None,
    ):
        return cls.submit(
            workspace=workspace,
            membership=membership,
            user=user,
            data={
                "workflow_id": workflow_id,
                "target_type": ApprovalTargetType.CONTENT,
                "content_item_id": content_item_id,
                "submission_message": submission_message,
                "previous_request_id": previous_request_id,
            },
        )

    @classmethod
    def submit_document(
        cls, *, workspace, membership, user, workflow_id,
        document_id, document_version_id=None,
        submission_message="", previous_request_id=None,
    ):
        return cls.submit(
            workspace=workspace,
            membership=membership,
            user=user,
            data={
                "workflow_id": workflow_id,
                "target_type": ApprovalTargetType.DOCUMENT,
                "document_id": document_id,
                "document_version_id": document_version_id,
                "submission_message": submission_message,
                "previous_request_id": previous_request_id,
            },
        )

    @classmethod
    @transaction.atomic
    def resubmit(
        cls, *, workspace, membership, user, previous_request_id,
        workflow_id=None, document_version_id=None, submission_message="",
    ):
        cls.validate_actor(
            workspace=workspace, membership=membership, user=user,
        )

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        previous_request = ApprovalRequestSelector.get_by_id(
            workspace_id=workspace.id,
            request_id=previous_request_id,
            include_archived=True,
            include_snapshot=False,
        )

        if previous_request is None:
            raise NotFound("Previous approval request not found.")

        ApprovalRequestPermission.require_view(
            membership=membership,
            approval_request=previous_request,
            user=user,
        )

        if previous_request.status not in APPROVAL_REQUEST_RESUBMISSION_STATUSES:
            raise ValidationError({
                "previous_request_id": "This approval request cannot be resubmitted.",
            })

        data = {
            "workflow_id": workflow_id or previous_request.workflow_id,
            "target_type": previous_request.target_type,
            "previous_request_id": previous_request.id,
            "submission_message": submission_message,
        }

        if previous_request.target_type == ApprovalTargetType.CONTENT:
            if document_version_id is not None:
                raise ValidationError({
                    "document_version_id": "Document version is not supported for content approvals.",
                })

            data["content_item_id"] = previous_request.content_item_id

        elif previous_request.target_type == ApprovalTargetType.DOCUMENT:
            data["document_id"] = previous_request.document_id
            data["document_version_id"] = document_version_id

        else:
            raise ValidationError({
                "target_type": "Unsupported approval target type.",
            })

        return cls.submit(
            workspace=workspace,
            membership=membership,
            user=user,
            data=data,
        )