import hashlib
import hmac
import json

from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .enums import ApprovalTargetType, ApprovalStageType, ApprovalPolicy, ApprovalRequestStatus, ApprovalStageStatus, ApprovalReviewerStatus, ApprovalDecisionType
from .constants import (
    APPROVAL_MESSAGE_MAX_LENGTH,
    APPROVAL_COMMENT_MAX_LENGTH,
    APPROVAL_CANCELLATION_REASON_MAX_LENGTH,
    APPROVAL_WORKFLOW_NAME_MAX_LENGTH,
    APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH,
    APPROVAL_STAGE_NAME_MAX_LENGTH,
    APPROVAL_WORKFLOW_MAX_STAGES,
    APPROVAL_STAGE_MAX_REVIEWERS,
    APPROVAL_WORKFLOW_MAX_REVIEWERS,
    APPROVAL_DEFAULT_STAGE_TYPE,
    APPROVAL_DEFAULT_POLICY,
    APPROVAL_WORKFLOW_CREATE_FIELDS,
    APPROVAL_WORKFLOW_UPDATE_FIELDS,
    APPROVAL_WORKFLOW_STAGE_FIELDS,
    APPROVAL_REQUEST_CREATE_FIELDS,
    APPROVAL_REQUEST_DECISION_FIELDS,
    APPROVAL_REQUEST_CANCELLATION_FIELDS,
    APPROVAL_REQUEST_ACTIVE_STATUSES,
    APPROVAL_REQUEST_RESUBMISSION_STATUSES,
    APPROVAL_REQUEST_ALLOWED_TRANSITIONS,
    APPROVAL_STAGE_ALLOWED_TRANSITIONS,
    APPROVAL_REVIEWER_ALLOWED_TRANSITIONS,
    APPROVAL_DECISIONS_REQUIRING_COMMENT,
    APPROVAL_CONTENT_SNAPSHOT_SCHEMA_VERSION,
    APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES,
    APPROVAL_CONTENT_SNAPSHOT_HASH_ALGORITHM,
    APPROVAL_CONTENT_SNAPSHOT_HASH_LENGTH,
    APPROVAL_CONTENT_SNAPSHOT_ENCODING,
)


class ApprovalInputValidator:
    @staticmethod
    def validate_mapping(data, field_name="data"):
        if not isinstance(data, Mapping):
            raise ValidationError({field_name: "Expected an object."})

        if any(not isinstance(key, str) for key in data):
            raise ValidationError({field_name: "All field names must be strings."})

        return dict(data)

    @classmethod
    def validate_fields(cls, data, allowed_fields, required_fields=None, field_name="data"):
        data = cls.validate_mapping(data, field_name)
        required_fields = required_fields or frozenset()

        unknown_fields = set(data) - set(allowed_fields)
        missing_fields = set(required_fields) - set(data)

        errors = {}

        for field in sorted(unknown_fields):
            errors[field] = "This field is not allowed."

        for field in sorted(missing_fields):
            errors[field] = "This field is required."

        if errors:
            raise ValidationError(errors)

        return data

    @staticmethod
    def validate_string(value, field_name, max_length, allow_blank=False):
        if not isinstance(value, str):
            raise ValidationError({field_name: "Expected a string."})

        if len(value) > max_length:
            raise ValidationError({field_name: f"Ensure this field has no more than {max_length} characters."})

        if "\x00" in value:
            raise ValidationError({field_name: "Null characters are not allowed."})

        value = value.strip()

        if not allow_blank and not value:
            raise ValidationError({field_name: "This field cannot be blank."})

        return value

    @staticmethod
    def validate_uuid(value, field_name, allow_null=False):
        if value is None:
            if allow_null:
                return None

            raise ValidationError({field_name: "This field is required."})

        if isinstance(value, UUID):
            return value

        if not isinstance(value, str) or not value.strip() or len(value) > 64:
            raise ValidationError({field_name: "Invalid UUID."})

        try:
            return UUID(value.strip())
        except (ValueError, TypeError, AttributeError):
            raise ValidationError({field_name: "Invalid UUID."})

    @staticmethod
    def validate_integer(value, field_name, minimum=None, maximum=None):
        if type(value) is not int:
            raise ValidationError({field_name: "Expected an integer."})

        if minimum is not None and value < minimum:
            raise ValidationError({field_name: f"Ensure this value is greater than or equal to {minimum}."})

        if maximum is not None and value > maximum:
            raise ValidationError({field_name: f"Ensure this value is less than or equal to {maximum}."})

        return value

    @staticmethod
    def validate_boolean(value, field_name):
        if type(value) is not bool:
            raise ValidationError({field_name: "Expected a boolean."})

        return value

    @staticmethod
    def validate_choice(value, choices, field_name):
        if not isinstance(value, str) or value not in choices:
            raise ValidationError({field_name: "Invalid choice."})

        return value

    @staticmethod
    def validate_datetime(value, field_name, allow_null=False):
        if value is None and allow_null:
            return None

        if not isinstance(value, datetime):
            raise ValidationError({field_name: "Expected a datetime."})

        if timezone.is_naive(value):
            raise ValidationError({field_name: "A timezone-aware datetime is required."})

        return value

    @classmethod
    def validate_uuid_list(cls, values, field_name, minimum=1, maximum=None):
        if not isinstance(values, (list, tuple)):
            raise ValidationError({field_name: "Expected a list."})

        if len(values) < minimum:
            raise ValidationError({field_name: f"At least {minimum} item(s) are required."})

        if maximum is not None and len(values) > maximum:
            raise ValidationError({field_name: f"A maximum of {maximum} items is allowed."})

        normalized_values = []
        seen = set()

        for value in values:
            normalized_value = cls.validate_uuid(value, field_name)

            if normalized_value in seen:
                raise ValidationError({field_name: "Duplicate identifiers are not allowed."})

            seen.add(normalized_value)
            normalized_values.append(normalized_value)

        return normalized_values


class ApprovalMessageValidator:
    @staticmethod
    def validate_submission_message(value):
        return ApprovalInputValidator.validate_string(
            value, "submission_message", APPROVAL_MESSAGE_MAX_LENGTH, allow_blank=True,
        )

    @staticmethod
    def validate_decision_comment(value, decision):
        ApprovalInputValidator.validate_choice(decision, ApprovalDecisionType.values, "decision")

        return ApprovalInputValidator.validate_string(
            value, "comment", APPROVAL_COMMENT_MAX_LENGTH,
            allow_blank=decision not in APPROVAL_DECISIONS_REQUIRING_COMMENT,
        )

    @staticmethod
    def validate_cancellation_reason(value):
        return ApprovalInputValidator.validate_string(
            value, "reason", APPROVAL_CANCELLATION_REASON_MAX_LENGTH, allow_blank=True,
        )


class ApprovalWorkflowValidator:
    @staticmethod
    def validate_name(value):
        return ApprovalInputValidator.validate_string(
            value, "name", APPROVAL_WORKFLOW_NAME_MAX_LENGTH,
        )

    @staticmethod
    def validate_description(value):
        return ApprovalInputValidator.validate_string(
            value, "description", APPROVAL_WORKFLOW_DESCRIPTION_MAX_LENGTH, allow_blank=True,
        )

    @staticmethod
    def validate_target_type(value):
        return ApprovalInputValidator.validate_choice(
            value, ApprovalTargetType.values, "target_type",
        )

    @staticmethod
    def validate_revision(value):
        return ApprovalInputValidator.validate_integer(
            value, "revision", minimum=1, maximum=9223372036854775807,
        )

    @classmethod
    def validate_expected_revision(cls, workflow, expected_revision):
        expected_revision = cls.validate_revision(expected_revision)

        if workflow.revision != expected_revision:
            raise ValidationError({
                "expected_revision": "The workflow has been modified. Refresh it before continuing.",
            })

        return expected_revision

    @staticmethod
    def validate_client_scope(workspace, client):
        if client is None:
            return

        if client.workspace_id != workspace.id:
            raise ValidationError({"client_id": "The client does not belong to this workspace."})

        if client.is_archived:
            raise ValidationError({"client_id": "Archived clients cannot be used."})

    @staticmethod
    def validate_active_workflow(workflow):
        if not workflow.is_active:
            raise ValidationError({"workflow_id": "This approval workflow is inactive."})

    @staticmethod
    def validate_workflow_scope(workflow, workspace_id, target_type=None, client_id=None):
        if workflow.workspace_id != workspace_id:
            raise ValidationError({"workflow_id": "Invalid approval workflow."})

        if target_type is not None and workflow.target_type != target_type:
            raise ValidationError({"workflow_id": "The workflow does not support this target type."})

        if workflow.client_id is not None and workflow.client_id != client_id:
            raise ValidationError({"workflow_id": "The workflow does not belong to this client."})

    @classmethod
    def validate_create_data(cls, data):
        data = ApprovalInputValidator.validate_fields(
            data, APPROVAL_WORKFLOW_CREATE_FIELDS,
            required_fields={"name", "target_type", "stages"},
        )

        return {
            "name": cls.validate_name(data["name"]),
            "description": cls.validate_description(data.get("description", "")),
            "target_type": cls.validate_target_type(data["target_type"]),
            "client_id": ApprovalInputValidator.validate_uuid(data.get("client_id"), "client_id", allow_null=True),
            "stages": ApprovalWorkflowStageValidator.validate_stages(data["stages"]),
        }

    @classmethod
    def validate_update_data(cls, data):
        data = ApprovalInputValidator.validate_fields(data, APPROVAL_WORKFLOW_UPDATE_FIELDS)
        validated_data = {}

        if "name" in data:
            validated_data["name"] = cls.validate_name(data["name"])

        if "description" in data:
            validated_data["description"] = cls.validate_description(data["description"])

        if "stages" in data:
            validated_data["stages"] = ApprovalWorkflowStageValidator.validate_stages(data["stages"])

        return validated_data


class ApprovalWorkflowStageValidator:
    @staticmethod
    def validate_name(value):
        return ApprovalInputValidator.validate_string(
            value, "name", APPROVAL_STAGE_NAME_MAX_LENGTH,
        )

    @staticmethod
    def validate_position(value):
        return ApprovalInputValidator.validate_integer(
            value, "position", minimum=1, maximum=APPROVAL_WORKFLOW_MAX_STAGES,
        )

    @staticmethod
    def validate_stage_type(value):
        return ApprovalInputValidator.validate_choice(
            value, ApprovalStageType.values, "stage_type",
        )

    @staticmethod
    def validate_policy(value):
        return ApprovalInputValidator.validate_choice(
            value, ApprovalPolicy.values, "policy",
        )

    @staticmethod
    def validate_reviewer_ids(values):
        return ApprovalInputValidator.validate_uuid_list(
            values, "reviewer_ids", minimum=1, maximum=APPROVAL_STAGE_MAX_REVIEWERS,
        )

    @classmethod
    def validate_stage(cls, data):
        data = ApprovalInputValidator.validate_fields(
            data, APPROVAL_WORKFLOW_STAGE_FIELDS,
            required_fields={"name", "position", "reviewer_ids"},
        )

        return {
            "name": cls.validate_name(data["name"]),
            "position": cls.validate_position(data["position"]),
            "stage_type": cls.validate_stage_type(data.get("stage_type", APPROVAL_DEFAULT_STAGE_TYPE)),
            "policy": cls.validate_policy(data.get("policy", APPROVAL_DEFAULT_POLICY)),
            "reviewer_ids": cls.validate_reviewer_ids(data["reviewer_ids"]),
        }

    @classmethod
    def validate_stages(cls, stages):
        if not isinstance(stages, (list, tuple)):
            raise ValidationError({"stages": "Expected a list of stages."})

        if not stages:
            raise ValidationError({"stages": "At least one approval stage is required."})

        if len(stages) > APPROVAL_WORKFLOW_MAX_STAGES:
            raise ValidationError({
                "stages": f"A maximum of {APPROVAL_WORKFLOW_MAX_STAGES} stages is allowed.",
            })

        validated_stages = []
        positions = set()
        total_reviewers = 0

        for index, stage in enumerate(stages):
            try:
                validated_stage = cls.validate_stage(stage)
            except ValidationError as exc:
                raise ValidationError({"stages": {str(index): exc.detail}})

            position = validated_stage["position"]

            if position in positions:
                raise ValidationError({"stages": "Stage positions must be unique."})

            positions.add(position)
            total_reviewers += len(validated_stage["reviewer_ids"])

            if total_reviewers > APPROVAL_WORKFLOW_MAX_REVIEWERS:
                raise ValidationError({
                    "stages": f"A workflow cannot contain more than {APPROVAL_WORKFLOW_MAX_REVIEWERS} reviewer assignments.",
                })

            validated_stages.append(validated_stage)

        cls.validate_contiguous_positions(positions, len(validated_stages))

        return sorted(validated_stages, key=lambda stage: stage["position"])

    @staticmethod
    def validate_contiguous_positions(positions, stage_count):
        expected_positions = set(range(1, stage_count + 1))

        if set(positions) != expected_positions:
            raise ValidationError({
                "stages": "Stage positions must be consecutive and start at 1.",
            })

    @staticmethod
    def validate_client_stage_scope(stage_type, client_id):
        if stage_type == ApprovalStageType.CLIENT and client_id is None:
            raise ValidationError({
                "stage_type": "Client approval stages require a client-associated target.",
            })


class ApprovalReviewerValidator:
    @staticmethod
    def validate_member_workspace(member, workspace_id):
        if member.workspace_id != workspace_id:
            raise ValidationError({"reviewer_ids": "Invalid reviewer assignment."})

    @staticmethod
    def validate_active_member(member):
        if not member.user.is_active:
            raise ValidationError({"reviewer_ids": "Inactive users cannot be assigned as reviewers."})

    @staticmethod
    def validate_internal_reviewer(member):
        if member.role not in {"admin", "manager", "member"}:
            raise ValidationError({
                "reviewer_ids": "Only internal workspace members can review internal stages.",
            })

    @staticmethod
    def validate_client_reviewer(member, client_id, active_client_member_ids):
        if client_id is None:
            raise ValidationError({"reviewer_ids": "Client reviewers require a client."})

        if member.id not in active_client_member_ids:
            raise ValidationError({
                "reviewer_ids": "The reviewer does not have active access to this client.",
            })

    @staticmethod
    def validate_not_self_approval(member, requested_by_id):
        if requested_by_id is not None and member.user_id == requested_by_id:
            raise ValidationError({
                "reviewer_ids": "The requester cannot approve their own submission.",
            })

    @classmethod
    def validate_reviewer(cls, member, workspace_id, stage_type, client_id=None, active_client_member_ids=None, requested_by_id=None):
        cls.validate_member_workspace(member, workspace_id)
        cls.validate_active_member(member)
        cls.validate_not_self_approval(member, requested_by_id)

        if stage_type == ApprovalStageType.INTERNAL:
            cls.validate_internal_reviewer(member)

        elif stage_type == ApprovalStageType.CLIENT:
            cls.validate_client_reviewer(
                member, client_id, active_client_member_ids or frozenset(),
            )

        else:
            raise ValidationError({"stage_type": "Invalid approval stage type."})

        return member

    @classmethod
    def validate_stage_reviewers(cls, reviewer_ids, members_by_id, workspace_id, stage_type, client_id=None, active_client_member_ids=None, requested_by_id=None):
        reviewer_ids = ApprovalWorkflowStageValidator.validate_reviewer_ids(reviewer_ids)
        normalized_members = {str(member_id): member for member_id, member in members_by_id.items()}

        validated_members = []

        for reviewer_id in reviewer_ids:
            member = normalized_members.get(str(reviewer_id))

            if member is None or member.id != reviewer_id:
                raise ValidationError({"reviewer_ids": "One or more reviewers are invalid."})

            validated_members.append(cls.validate_reviewer(
                member=member,
                workspace_id=workspace_id,
                stage_type=stage_type,
                client_id=client_id,
                active_client_member_ids=active_client_member_ids,
                requested_by_id=requested_by_id,
            ))

        return validated_members


class ClientReviewerAccessValidator:
    @staticmethod
    def validate_client(client, workspace_id):
        if client.workspace_id != workspace_id:
            raise ValidationError({"client_id": "Invalid client."})

        if client.is_archived:
            raise ValidationError({"client_id": "Archived clients cannot receive reviewer access."})

    @classmethod
    def validate_member(cls, member, workspace_id):
        ApprovalReviewerValidator.validate_member_workspace(member, workspace_id)
        ApprovalReviewerValidator.validate_active_member(member)

    @classmethod
    def validate_grant(cls, client, member, workspace_id):
        cls.validate_client(client, workspace_id)
        cls.validate_member(member, workspace_id)

    @staticmethod
    def validate_active_access(access, client_id, member_id):
        if access is None:
            raise ValidationError({"reviewer": "Active client reviewer access is required."})

        if access.client_id != client_id or access.member_id != member_id:
            raise ValidationError({"reviewer": "Invalid client reviewer access."})

        if not access.is_active or access.revoked_at is not None:
            raise ValidationError({"reviewer": "Client reviewer access is inactive."})


class ApprovalRequestValidator:
    @staticmethod
    def validate_target_type(value):
        return ApprovalInputValidator.validate_choice(
            value, ApprovalTargetType.values, "target_type",
        )

    @classmethod
    def validate_create_data(cls, data):
        data = ApprovalInputValidator.validate_fields(
            data, APPROVAL_REQUEST_CREATE_FIELDS,
            required_fields={"workflow_id", "target_type"},
        )

        validated_data = {
            "workflow_id": ApprovalInputValidator.validate_uuid(data["workflow_id"], "workflow_id"),
            "target_type": cls.validate_target_type(data["target_type"]),
            "content_item_id": ApprovalInputValidator.validate_uuid(data.get("content_item_id"), "content_item_id", allow_null=True),
            "document_id": ApprovalInputValidator.validate_uuid(data.get("document_id"), "document_id", allow_null=True),
            "document_version_id": ApprovalInputValidator.validate_uuid(data.get("document_version_id"), "document_version_id", allow_null=True),
            "previous_request_id": ApprovalInputValidator.validate_uuid(data.get("previous_request_id"), "previous_request_id", allow_null=True),
            "submission_message": ApprovalMessageValidator.validate_submission_message(data.get("submission_message", "")),
        }

        cls.validate_target_identifiers(
            target_type=validated_data["target_type"],
            content_item_id=validated_data["content_item_id"],
            document_id=validated_data["document_id"],
            document_version_id=validated_data["document_version_id"],
        )

        return validated_data

    @staticmethod
    def validate_target_identifiers(target_type, content_item_id=None, document_id=None, document_version_id=None):
        errors = {}

        if target_type == ApprovalTargetType.CONTENT:
            if content_item_id is None:
                errors["content_item_id"] = "A content item is required."

            if document_id is not None:
                errors["document_id"] = "This field is not allowed for content approvals."

            if document_version_id is not None:
                errors["document_version_id"] = "This field is not allowed for content approvals."

        elif target_type == ApprovalTargetType.DOCUMENT:
            if document_id is None:
                errors["document_id"] = "A document is required."

            if content_item_id is not None:
                errors["content_item_id"] = "This field is not allowed for document approvals."

        else:
            errors["target_type"] = "Invalid approval target type."

        if errors:
            raise ValidationError(errors)

    @staticmethod
    def validate_campaign(campaign, workspace_id):
        if campaign.workspace_id != workspace_id:
            raise ValidationError({"campaign_id": "Invalid campaign."})

        if campaign.is_archived:
            raise ValidationError({"campaign_id": "Archived campaigns cannot receive approval requests."})

    @staticmethod
    def validate_content_target(content_item, campaign_id):
        if content_item.campaign_id != campaign_id:
            raise ValidationError({"content_item_id": "Invalid content item."})

        if content_item.is_archived:
            raise ValidationError({"content_item_id": "Archived content cannot receive approval requests."})

    @staticmethod
    def validate_document_target(document, document_version, campaign_id):
        if document.campaign_id != campaign_id:
            raise ValidationError({"document_id": "Invalid document."})

        if document.is_archived:
            raise ValidationError({"document_id": "Archived documents cannot receive approval requests."})

        if document_version.document_id != document.id:
            raise ValidationError({"document_version_id": "The version does not belong to this document."})

    @staticmethod
    def validate_active_request(request):
        if request.status not in APPROVAL_REQUEST_ACTIVE_STATUSES:
            raise ValidationError({"status": "This approval request is no longer active."})

    @staticmethod
    def validate_no_active_request(active_request):
        if active_request is not None:
            raise ValidationError({
                "approval_request": "An active approval request already exists for this target.",
            })

    @staticmethod
    def validate_previous_request(previous_request, workspace_id, campaign_id, target_type, content_item_id=None, document_id=None):
        if previous_request is None:
            return

        if previous_request.workspace_id != workspace_id or previous_request.campaign_id != campaign_id:
            raise ValidationError({"previous_request_id": "Invalid previous approval request."})

        if previous_request.target_type != target_type:
            raise ValidationError({"previous_request_id": "The previous request has a different target type."})

        if previous_request.content_item_id != content_item_id or previous_request.document_id != document_id:
            raise ValidationError({"previous_request_id": "The previous request belongs to a different target."})

        if previous_request.status not in APPROVAL_REQUEST_RESUBMISSION_STATUSES:
            raise ValidationError({"previous_request_id": "This approval request cannot be resubmitted."})

    @staticmethod
    def validate_resubmission_changed(previous_request, content_snapshot_hash=None, document_version_id=None):
        if previous_request is None:
            return

        if previous_request.status != ApprovalRequestStatus.CHANGES_REQUESTED:
            return

        if previous_request.target_type == ApprovalTargetType.CONTENT:
            if not content_snapshot_hash or previous_request.content_snapshot_hash == content_snapshot_hash:
                raise ValidationError({
                    "content_item_id": "The content must be changed before resubmission.",
                })

        elif previous_request.target_type == ApprovalTargetType.DOCUMENT:
            if document_version_id is None or previous_request.document_version_id == document_version_id:
                raise ValidationError({
                    "document_version_id": "A new document version is required before resubmission.",
                })

    @staticmethod
    def validate_cancellation_data(data):
        data = ApprovalInputValidator.validate_fields(data, APPROVAL_REQUEST_CANCELLATION_FIELDS)

        return {
            "reason": ApprovalMessageValidator.validate_cancellation_reason(data.get("reason", "")),
        }


class ApprovalTransitionValidator:
    @staticmethod
    def validate_transition(current_status, new_status, allowed_transitions, field_name="status"):
        if current_status not in allowed_transitions:
            raise ValidationError({field_name: "Invalid current status."})

        if new_status not in allowed_transitions[current_status]:
            raise ValidationError({
                field_name: f"Transition from '{current_status}' to '{new_status}' is not allowed.",
            })

        return new_status

    @classmethod
    def validate_request_transition(cls, current_status, new_status):
        return cls.validate_transition(
            current_status, new_status, APPROVAL_REQUEST_ALLOWED_TRANSITIONS,
        )

    @classmethod
    def validate_stage_transition(cls, current_status, new_status):
        return cls.validate_transition(
            current_status, new_status, APPROVAL_STAGE_ALLOWED_TRANSITIONS,
        )

    @classmethod
    def validate_reviewer_transition(cls, current_status, new_status):
        return cls.validate_transition(
            current_status, new_status, APPROVAL_REVIEWER_ALLOWED_TRANSITIONS,
        )


class ApprovalLifecycleValidator:
    @staticmethod
    def validate_request_in_progress(request):
        if request.status != ApprovalRequestStatus.IN_PROGRESS:
            raise ValidationError({"status": "The approval request is not in progress."})

    @staticmethod
    def validate_pending_stage(stage):
        if stage.status != ApprovalStageStatus.PENDING:
            raise ValidationError({"stage": "This approval stage is not pending."})

    @staticmethod
    def validate_pending_reviewer(reviewer):
        if reviewer.status != ApprovalReviewerStatus.PENDING:
            raise ValidationError({"reviewer": "This reviewer assignment is not pending."})

    @staticmethod
    def validate_stage_request(stage, request):
        if stage.request_id != request.id:
            raise ValidationError({"stage": "Invalid approval stage."})

    @staticmethod
    def validate_reviewer_stage(reviewer, stage):
        if reviewer.stage_id != stage.id:
            raise ValidationError({"reviewer": "Invalid reviewer assignment."})

    @classmethod
    def validate_decision_context(cls, request, stage, reviewer):
        cls.validate_stage_request(stage, request)
        cls.validate_reviewer_stage(reviewer, stage)
        cls.validate_request_in_progress(request)
        cls.validate_pending_stage(stage)
        cls.validate_pending_reviewer(reviewer)

    @staticmethod
    def validate_stage_activation(stage, previous_stages):
        if stage.status != ApprovalStageStatus.WAITING:
            raise ValidationError({"stage": "Only waiting stages can be activated."})

        expected_positions = set(range(1, stage.position))
        actual_positions = set()

        for previous_stage in previous_stages:
            if previous_stage.request_id != stage.request_id:
                raise ValidationError({"stage": "Invalid preceding stage."})

            if previous_stage.position in actual_positions:
                raise ValidationError({"stage": "Duplicate preceding stage position."})

            if previous_stage.status != ApprovalStageStatus.APPROVED:
                raise ValidationError({
                    "stage": "All preceding stages must be approved before activation.",
                })

            actual_positions.add(previous_stage.position)

        if actual_positions != expected_positions:
            raise ValidationError({"stage": "The preceding approval stages are incomplete."})

    @staticmethod
    def validate_final_approval(request, stages):
        stages = list(stages)

        if not stages:
            raise ValidationError({"stages": "The approval request has no stages."})

        positions = set()

        for stage in stages:
            if stage.request_id != request.id:
                raise ValidationError({"stages": "Invalid approval stage."})

            if stage.position in positions:
                raise ValidationError({"stages": "Duplicate approval stage position."})

            if stage.status != ApprovalStageStatus.APPROVED:
                raise ValidationError({"stages": "All approval stages must be approved."})

            positions.add(stage.position)

        ApprovalWorkflowStageValidator.validate_contiguous_positions(positions, len(stages))

    @staticmethod
    def validate_date_order(created_at, started_at=None, completed_at=None):
        created_at = ApprovalInputValidator.validate_datetime(created_at, "created_at")
        started_at = ApprovalInputValidator.validate_datetime(started_at, "started_at", allow_null=True)
        completed_at = ApprovalInputValidator.validate_datetime(completed_at, "completed_at", allow_null=True)

        errors = {}

        if started_at is not None and started_at < created_at:
            errors["started_at"] = "The start date cannot be earlier than the creation date."

        if completed_at is not None and completed_at < created_at:
            errors["completed_at"] = "The completion date cannot be earlier than the creation date."

        if started_at is not None and completed_at is not None and completed_at < started_at:
            errors["completed_at"] = "The completion date cannot be earlier than the start date."

        if errors:
            raise ValidationError(errors)


class ApprovalDecisionValidator:
    @staticmethod
    def validate_decision(value):
        return ApprovalInputValidator.validate_choice(
            value, ApprovalDecisionType.values, "decision",
        )

    @classmethod
    def validate_data(cls, data):
        data = ApprovalInputValidator.validate_fields(
            data, APPROVAL_REQUEST_DECISION_FIELDS,
            required_fields={"decision"},
        )

        decision = cls.validate_decision(data["decision"])

        return {
            "decision": decision,
            "comment": ApprovalMessageValidator.validate_decision_comment(data.get("comment", ""), decision),
        }

    @staticmethod
    def validate_actor(reviewer, actor):
        if not actor.is_authenticated or not actor.is_active:
            raise ValidationError({"reviewer": "An active authenticated reviewer is required."})

        if reviewer.member.user_id != actor.id:
            raise ValidationError({
                "reviewer": "Only the assigned reviewer can submit a decision.",
            })

    @staticmethod
    def validate_not_requester(request, actor):
        if request.requested_by_id == actor.id:
            raise ValidationError({
                "reviewer": "The requester cannot approve their own submission.",
            })

    @staticmethod
    def validate_existing_decision(existing_decision, actor_id, decision, comment):
        if existing_decision is None:
            return None

        if (
            existing_decision.decided_by_id == actor_id
            and existing_decision.decision == decision
            and existing_decision.comment == comment
        ):
            return existing_decision

        raise ValidationError({
            "decision": "A conflicting decision has already been submitted for this reviewer assignment.",
        })

    @classmethod
    def validate_decision_context(cls, request, stage, reviewer, actor):
        cls.validate_actor(reviewer, actor)
        cls.validate_not_requester(request, actor)

        ApprovalLifecycleValidator.validate_decision_context(
            request, stage, reviewer,
        )


class ApprovalStagePolicyValidator:
    @staticmethod
    def validate_reviewer_statuses(reviewer_statuses):
        if not isinstance(reviewer_statuses, (list, tuple)):
            raise ValidationError({"reviewers": "Expected a list of reviewer statuses."})

        if not reviewer_statuses:
            raise ValidationError({"reviewers": "An approval stage must have reviewers."})

        if len(reviewer_statuses) > APPROVAL_STAGE_MAX_REVIEWERS:
            raise ValidationError({"reviewers": "The maximum number of stage reviewers has been exceeded."})

        valid_statuses = {
            ApprovalReviewerStatus.PENDING,
            ApprovalReviewerStatus.APPROVED,
            ApprovalReviewerStatus.CHANGES_REQUESTED,
        }

        for status in reviewer_statuses:
            if not isinstance(status, str) or status not in valid_statuses:
                raise ValidationError({"reviewers": "Invalid reviewer status for an active stage."})

        return reviewer_statuses

    @classmethod
    def evaluate_stage_status(cls, policy, reviewer_statuses):
        ApprovalWorkflowStageValidator.validate_policy(policy)
        reviewer_statuses = cls.validate_reviewer_statuses(reviewer_statuses)

        if ApprovalReviewerStatus.CHANGES_REQUESTED in reviewer_statuses:
            return ApprovalStageStatus.CHANGES_REQUESTED

        if policy == ApprovalPolicy.ANY:
            if ApprovalReviewerStatus.APPROVED in reviewer_statuses:
                return ApprovalStageStatus.APPROVED

        elif policy == ApprovalPolicy.ALL:
            if all(status == ApprovalReviewerStatus.APPROVED for status in reviewer_statuses):
                return ApprovalStageStatus.APPROVED

        return ApprovalStageStatus.PENDING


class ApprovalSnapshotValidator:
    MAX_NESTING_DEPTH = 32
    MAX_JSON_NODES = 100000

    @classmethod
    def validate_json_structure(cls, snapshot):
        if not isinstance(snapshot, dict) or not snapshot:
            raise ValidationError({"content_snapshot": "A non-empty JSON object is required."})

        stack = [(snapshot, 0)]
        node_count = 0

        while stack:
            value, depth = stack.pop()
            node_count += 1

            if node_count > cls.MAX_JSON_NODES:
                raise ValidationError({"content_snapshot": "The snapshot contains too many JSON elements."})

            if depth > cls.MAX_NESTING_DEPTH:
                raise ValidationError({"content_snapshot": "The snapshot nesting depth has been exceeded."})

            if isinstance(value, dict):
                if node_count + len(stack) + len(value) > cls.MAX_JSON_NODES:
                    raise ValidationError({"content_snapshot": "The snapshot contains too many JSON elements."})

                for key, child in value.items():
                    if not isinstance(key, str):
                        raise ValidationError({"content_snapshot": "JSON object keys must be strings."})

                    if "\x00" in key:
                        raise ValidationError({"content_snapshot": "Null characters are not allowed."})

                    stack.append((child, depth + 1))

            elif isinstance(value, list):
                if node_count + len(stack) + len(value) > cls.MAX_JSON_NODES:
                    raise ValidationError({"content_snapshot": "The snapshot contains too many JSON elements."})

                stack.extend((child, depth + 1) for child in value)

            elif isinstance(value, str):
                if "\x00" in value:
                    raise ValidationError({"content_snapshot": "Null characters are not allowed."})

                if len(value) > APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES:
                    raise ValidationError({"content_snapshot": "A snapshot value exceeds the maximum size."})

            elif value is not None and type(value) not in (int, float, bool):
                raise ValidationError({"content_snapshot": "The snapshot contains an unsupported JSON value."})

        return snapshot

    @classmethod
    def serialize_snapshot(cls, snapshot):
        cls.validate_json_structure(snapshot)

        encoder = json.JSONEncoder(
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )

        chunks = []
        total_bytes = 0

        try:
            for chunk in encoder.iterencode(snapshot):
                encoded_chunk = chunk.encode(APPROVAL_CONTENT_SNAPSHOT_ENCODING)
                total_bytes += len(encoded_chunk)

                if total_bytes > APPROVAL_CONTENT_SNAPSHOT_MAX_BYTES:
                    raise ValidationError({
                        "content_snapshot": "The snapshot exceeds the maximum allowed size.",
                    })

                chunks.append(encoded_chunk)

        except (TypeError, ValueError, OverflowError, UnicodeError, RecursionError):
            raise ValidationError({
                "content_snapshot": "The snapshot contains invalid JSON data.",
            })

        return b"".join(chunks)

    @classmethod
    def validate_snapshot(cls, snapshot):
        cls.serialize_snapshot(snapshot)

        return snapshot

    @staticmethod
    def validate_schema_version(schema_version):
        if type(schema_version) is not int:
            raise ValidationError({"content_snapshot_schema_version": "Expected an integer."})

        if schema_version != APPROVAL_CONTENT_SNAPSHOT_SCHEMA_VERSION:
            raise ValidationError({
                "content_snapshot_schema_version": "Unsupported content snapshot schema version.",
            })

        return schema_version

    @classmethod
    def calculate_hash(cls, snapshot):
        serialized_snapshot = cls.serialize_snapshot(snapshot)

        return hashlib.new(
            APPROVAL_CONTENT_SNAPSHOT_HASH_ALGORITHM,
            serialized_snapshot,
        ).hexdigest()

    @staticmethod
    def validate_hash_format(snapshot_hash):
        if not isinstance(snapshot_hash, str):
            raise ValidationError({"content_snapshot_hash": "Invalid snapshot hash."})

        if len(snapshot_hash) != APPROVAL_CONTENT_SNAPSHOT_HASH_LENGTH:
            raise ValidationError({"content_snapshot_hash": "Invalid snapshot hash length."})

        if any(character not in "0123456789abcdef" for character in snapshot_hash):
            raise ValidationError({"content_snapshot_hash": "Invalid snapshot hash format."})

        return snapshot_hash

    @classmethod
    def validate_snapshot_hash(cls, snapshot, snapshot_hash):
        snapshot_hash = cls.validate_hash_format(snapshot_hash)
        calculated_hash = cls.calculate_hash(snapshot)

        if not hmac.compare_digest(calculated_hash, snapshot_hash):
            raise ValidationError({
                "content_snapshot_hash": "The snapshot hash does not match the submitted content.",
            })

        return snapshot_hash

    @classmethod
    def validate_snapshot_integrity(cls, snapshot, snapshot_hash, schema_version):
        cls.validate_schema_version(schema_version)
        cls.validate_snapshot_hash(snapshot, snapshot_hash)

    @classmethod
    def matches_snapshot(cls, snapshot, snapshot_hash):
        snapshot_hash = cls.validate_hash_format(snapshot_hash)
        calculated_hash = cls.calculate_hash(snapshot)

        return hmac.compare_digest(calculated_hash, snapshot_hash)


class ApprovalFreshnessValidator:
    @staticmethod
    def is_content_current(request, current_snapshot, *, current_revision=None):
        if request.target_type != ApprovalTargetType.CONTENT:
            raise ValidationError({"target_type": "This is not a content approval request."})

        ApprovalSnapshotValidator.validate_schema_version(
            request.content_snapshot_schema_version,
        )

        if current_revision is None or request.content_revision != current_revision:
            return False

        return ApprovalSnapshotValidator.matches_snapshot(
            current_snapshot, request.content_snapshot_hash,
        )

    @staticmethod
    def is_document_current(request, current_document_version_id):
        if request.target_type != ApprovalTargetType.DOCUMENT:
            raise ValidationError({"target_type": "This is not a document approval request."})

        current_document_version_id = ApprovalInputValidator.validate_uuid(
            current_document_version_id, "document_version_id",
        )

        return request.document_version_id == current_document_version_id

    @classmethod
    def validate_current_content(cls, request, current_snapshot, *, current_revision=None):
        if not cls.is_content_current(request, current_snapshot, current_revision=current_revision):
            raise ValidationError({
                "content_item_id": "The submitted content is outdated. A new approval request is required.",
            })

    @classmethod
    def validate_current_document(cls, request, current_document_version_id):
        if not cls.is_document_current(request, current_document_version_id):
            raise ValidationError({
                "document_version_id": "The submitted document version is outdated. A new approval request is required.",
            })