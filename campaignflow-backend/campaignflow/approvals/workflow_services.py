from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from .models import ApprovalWorkflow, ApprovalWorkflowStage, ApprovalWorkflowStageReviewer
from .enums import ApprovalStageType
from .constants import (
    APPROVAL_WORKFLOW_INITIAL_REVISION,
    APPROVAL_WORKFLOW_ACTIVE_UPDATE_FIELDS,
    APPROVAL_BULK_CREATE_BATCH_SIZE,
)
from .selectors import ApprovalWorkflowSelector, ClientReviewerAccessSelector
from .permissions import ApprovalWorkflowPermission
from .validators import ApprovalInputValidator, ApprovalWorkflowValidator, ApprovalWorkflowStageValidator, ApprovalReviewerValidator

from campaignflow.clients.selectors import ClientSelector
from campaignflow.organization.selectors import WorkspaceSelector


class ApprovalWorkflowService:
    MAX_REVISION = 9223372036854775807

    @staticmethod
    def validate_model(instance, validate_unique=True, validate_constraints=True):
        try:
            instance.full_clean(
                validate_unique=validate_unique,
                validate_constraints=validate_constraints,
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Workflow mutations require an active transaction.")

    @classmethod
    def get_current_membership(cls, *, workspace, membership, user):
        ApprovalWorkflowPermission.require_valid_membership(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        current_membership = WorkspaceSelector.get_membership(
            workspace_id=workspace.id, user=user,
        )

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        ApprovalWorkflowPermission.require_management(
            membership=current_membership, workspace_id=workspace.id, user=user,
        )

        return current_membership

    @classmethod
    def get_locked_workspace(cls, *, workspace):
        cls.require_atomic_transaction()

        locked_workspace = WorkspaceSelector.get_for_update(
            workspace_id=workspace.id,
        )

        if locked_workspace is None:
            raise NotFound("Workspace not found.")

        return locked_workspace

    @classmethod
    def get_locked_client(cls, *, workspace, client_id):
        cls.require_atomic_transaction()

        if client_id is None:
            return None

        client = ClientSelector.get_for_update(
            workspace_id=workspace.id,
            client_id=client_id,
            include_archived=True,
        )

        if client is None:
            raise NotFound("Client not found.")

        ApprovalWorkflowValidator.validate_client_scope(workspace, client)

        return client

    @classmethod
    def get_locked_workflow(cls, *, workspace, workflow_id, with_configuration=False):
        cls.require_atomic_transaction()

        workflow = ApprovalWorkflowSelector.get_for_update(
            workspace_id=workspace.id,
            workflow_id=workflow_id,
            include_inactive=True,
            include_archived_clients=True,
            with_configuration=with_configuration,
        )

        if workflow is None:
            raise NotFound("Approval workflow not found.")

        return workflow

    @classmethod
    def increment_revision(cls, workflow):
        if workflow.revision >= cls.MAX_REVISION:
            raise ValidationError({
                "revision": "The maximum workflow revision has been reached.",
            })

        workflow.revision += 1

        return workflow.revision

    @staticmethod
    def collect_reviewer_ids(stages):
        return {
            reviewer_id
            for stage in stages
            for reviewer_id in stage["reviewer_ids"]
        }

    @staticmethod
    def collect_client_reviewer_ids(stages):
        return {
            reviewer_id
            for stage in stages
            if stage["stage_type"] == ApprovalStageType.CLIENT
            for reviewer_id in stage["reviewer_ids"]
        }

    @classmethod
    def validate_configuration(cls, *, workspace, client, stages):
        stages = ApprovalWorkflowStageValidator.validate_stages(stages)

        ApprovalWorkflowValidator.validate_client_scope(workspace, client)

        client_id = client.id if client is not None else None
        reviewer_ids = cls.collect_reviewer_ids(stages)
        client_reviewer_ids = cls.collect_client_reviewer_ids(stages)

        if client_reviewer_ids and client_id is None:
            raise ValidationError({
                "client_id": "Workflows containing client approval stages must be associated with a client.",
            })

        members_by_id = ClientReviewerAccessSelector.get_members_by_ids(
            workspace_id=workspace.id,
            member_ids=reviewer_ids,
            active_only=True,
        )

        if len(members_by_id) != len(reviewer_ids):
            raise ValidationError({
                "stages": "One or more reviewers are invalid or inactive.",
            })

        active_client_member_ids = set()

        if client_reviewer_ids:
            active_client_member_ids = ClientReviewerAccessSelector.get_active_member_ids(
                workspace_id=workspace.id,
                client_id=client_id,
                member_ids=client_reviewer_ids,
            )

        for index, stage in enumerate(stages):
            try:
                ApprovalWorkflowStageValidator.validate_client_stage_scope(
                    stage["stage_type"], client_id,
                )

                ApprovalReviewerValidator.validate_stage_reviewers(
                    reviewer_ids=stage["reviewer_ids"],
                    members_by_id=members_by_id,
                    workspace_id=workspace.id,
                    stage_type=stage["stage_type"],
                    client_id=client_id,
                    active_client_member_ids=active_client_member_ids,
                )

            except ValidationError as exc:
                raise ValidationError({
                    "stages": {str(index): exc.detail},
                }) from exc

        return stages

    @staticmethod
    def serialize_stage_configuration(stage, reviewers):
        return {
            "name": stage.name,
            "position": stage.position,
            "stage_type": stage.stage_type,
            "policy": stage.policy,
            "reviewer_ids": [
                reviewer.member_id
                for reviewer in reviewers
            ],
        }

    @classmethod
    def get_configuration(cls, *, workspace, workflow):
        if workflow.workspace_id != workspace.id:
            raise NotFound("Approval workflow not found.")

        stages = getattr(workflow, "prefetched_stages", None)

        if stages is None:
            stages = ApprovalWorkflowSelector.get_stages(
                workspace_id=workspace.id,
                workflow_id=workflow.id,
                with_reviewers=True,
            )

        configuration = []

        for stage in stages:
            reviewers = getattr(stage, "prefetched_reviewers", None)

            if reviewers is None:
                raise RuntimeError("Workflow reviewers must be prefetched.")

            configuration.append(
                cls.serialize_stage_configuration(stage, reviewers),
            )

        return sorted(
            configuration,
            key=lambda stage: stage["position"],
        )

    @staticmethod
    def normalize_configuration(stages):
        return tuple(
            (
                stage["position"],
                stage["name"],
                stage["stage_type"],
                stage["policy"],
                tuple(sorted(str(reviewer_id) for reviewer_id in stage["reviewer_ids"])),
            )
            for stage in sorted(stages, key=lambda item: item["position"])
        )

    @classmethod
    def configurations_equal(cls, current_stages, new_stages):
        return (
            cls.normalize_configuration(current_stages)
            == cls.normalize_configuration(new_stages)
        )

    @staticmethod
    def clear_configuration_cache(workflow):
        if hasattr(workflow, "prefetched_stages"):
            delattr(workflow, "prefetched_stages")

        if hasattr(workflow, "_prefetched_objects_cache"):
            workflow._prefetched_objects_cache.pop("stages", None)

    @classmethod
    def _create_stages(cls, *, workflow, stages):
        cls.require_atomic_transaction()

        now = timezone.now()

        stage_instances = [
            ApprovalWorkflowStage(
                workflow=workflow,
                name=stage["name"],
                position=stage["position"],
                stage_type=stage["stage_type"],
                policy=stage["policy"],
                created_at=now,
                updated_at=now,
            )
            for stage in stages
        ]

        ApprovalWorkflowStage.objects.bulk_create(
            stage_instances,
            batch_size=APPROVAL_BULK_CREATE_BATCH_SIZE,
        )

        stages_by_position = {
            stage.position: stage
            for stage in stage_instances
        }

        reviewer_instances = []

        for stage_data in stages:
            stage = stages_by_position[stage_data["position"]]

            reviewer_instances.extend(
                ApprovalWorkflowStageReviewer(
                    stage=stage,
                    member_id=reviewer_id,
                    created_at=now,
                )
                for reviewer_id in stage_data["reviewer_ids"]
            )

        ApprovalWorkflowStageReviewer.objects.bulk_create(
            reviewer_instances,
            batch_size=APPROVAL_BULK_CREATE_BATCH_SIZE,
        )

        cls.clear_configuration_cache(workflow)

        return stage_instances

    @classmethod
    def _replace_stages(cls, *, workspace, workflow, stages):
        cls.require_atomic_transaction()

        if workflow.workspace_id != workspace.id:
            raise NotFound("Approval workflow not found.")

        ApprovalWorkflowSelector.get_stages(
            workspace_id=workspace.id,
            workflow_id=workflow.id,
        ).delete()

        cls.clear_configuration_cache(workflow)

        return cls._create_stages(
            workflow=workflow,
            stages=stages,
        )

    @staticmethod
    def get_workflow_details(*, workspace, workflow_id):
        workflow = ApprovalWorkflowSelector.get_by_id(
            workspace_id=workspace.id,
            workflow_id=workflow_id,
            include_inactive=True,
            include_archived_clients=True,
            with_configuration=True,
        )

        if workflow is None:
            raise NotFound("Approval workflow not found.")

        return workflow

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace, membership, user, data):
        ApprovalWorkflowPermission.require_create(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        validated_data = ApprovalWorkflowValidator.validate_create_data(data)

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        client = cls.get_locked_client(
            workspace=workspace,
            client_id=validated_data["client_id"],
        )

        stages = cls.validate_configuration(
            workspace=workspace,
            client=client,
            stages=validated_data["stages"],
        )

        workflow = ApprovalWorkflow(
            workspace=workspace,
            client=client,
            name=validated_data["name"],
            description=validated_data["description"],
            target_type=validated_data["target_type"],
            revision=APPROVAL_WORKFLOW_INITIAL_REVISION,
            is_active=True,
            created_by=user,
        )

        cls.validate_model(workflow)

        workflow.save(force_insert=True)

        cls._create_stages(
            workflow=workflow,
            stages=stages,
        )

        return cls.get_workflow_details(
            workspace=workspace,
            workflow_id=workflow.id,
        )

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace, workflow_id, membership, user, data, expected_revision):
        ApprovalWorkflowPermission.require_management(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        validated_data = ApprovalWorkflowValidator.validate_update_data(data)
        expected_revision = ApprovalWorkflowValidator.validate_revision(expected_revision)

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        workflow = cls.get_locked_workflow(
            workspace=workspace,
            workflow_id=workflow_id,
            with_configuration=True,
        )

        ApprovalWorkflowPermission.require_update(
            membership=membership, workflow=workflow, user=user,
        )

        ApprovalWorkflowValidator.validate_expected_revision(
            workflow, expected_revision,
        )

        client = cls.get_locked_client(
            workspace=workspace,
            client_id=workflow.client_id,
        )

        changed_fields = []
        stages_changed = False
        new_stages = None

        if "name" in validated_data:
            name = validated_data["name"]

            if workflow.name != name:
                workflow.name = name
                changed_fields.append("name")

        if "description" in validated_data:
            description = validated_data["description"]

            if workflow.description != description:
                workflow.description = description
                changed_fields.append("description")

        if "stages" in validated_data:
            new_stages = cls.validate_configuration(
                workspace=workspace,
                client=client,
                stages=validated_data["stages"],
            )

            current_stages = cls.get_configuration(
                workspace=workspace,
                workflow=workflow,
            )

            stages_changed = not cls.configurations_equal(
                current_stages, new_stages,
            )

        if not changed_fields and not stages_changed:
            return workflow

        cls.increment_revision(workflow)

        cls.validate_model(workflow)

        workflow.save(
            update_fields=(
                *changed_fields,
                "revision",
                "updated_at",
            ),
        )

        if stages_changed:
            cls._replace_stages(
                workspace=workspace,
                workflow=workflow,
                stages=new_stages,
            )

        return cls.get_workflow_details(
            workspace=workspace,
            workflow_id=workflow.id,
        )

    @classmethod
    @transaction.atomic
    def set_active(cls, *, workspace, workflow_id, membership, user, is_active, expected_revision):
        ApprovalWorkflowPermission.require_management(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        is_active = ApprovalInputValidator.validate_boolean(
            is_active, "is_active",
        )

        expected_revision = ApprovalWorkflowValidator.validate_revision(
            expected_revision,
        )

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        workflow = cls.get_locked_workflow(
            workspace=workspace,
            workflow_id=workflow_id,
            with_configuration=True,
        )

        if is_active:
            ApprovalWorkflowPermission.require_activate(
                membership=membership, workflow=workflow, user=user,
            )
        else:
            ApprovalWorkflowPermission.require_deactivate(
                membership=membership, workflow=workflow, user=user,
            )

        ApprovalWorkflowValidator.validate_expected_revision(
            workflow, expected_revision,
        )

        if workflow.is_active == is_active:
            return workflow

        if is_active:
            client = cls.get_locked_client(
                workspace=workspace,
                client_id=workflow.client_id,
            )

            stages = cls.get_configuration(
                workspace=workspace,
                workflow=workflow,
            )

            cls.validate_configuration(
                workspace=workspace,
                client=client,
                stages=stages,
            )

        workflow.is_active = is_active

        cls.increment_revision(workflow)

        cls.validate_model(workflow)

        workflow.save(
            update_fields=APPROVAL_WORKFLOW_ACTIVE_UPDATE_FIELDS,
        )

        return cls.get_workflow_details(
            workspace=workspace,
            workflow_id=workflow.id,
        )

    @classmethod
    def activate(cls, *, workspace, workflow_id, membership, user, expected_revision):
        return cls.set_active(
            workspace=workspace,
            workflow_id=workflow_id,
            membership=membership,
            user=user,
            is_active=True,
            expected_revision=expected_revision,
        )

    @classmethod
    def deactivate(cls, *, workspace, workflow_id, membership, user, expected_revision):
        return cls.set_active(
            workspace=workspace,
            workflow_id=workflow_id,
            membership=membership,
            user=user,
            is_active=False,
            expected_revision=expected_revision,
        )