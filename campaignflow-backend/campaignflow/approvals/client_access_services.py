from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from .models import ClientReviewerAccess, ApprovalRequest, ApprovalRequestReviewer
from .enums import ApprovalRequestStatus, ApprovalReviewerStatus, ApprovalStageType
from .permissions import ClientReviewerAccessPermission
from .selectors import ClientReviewerAccessSelector

from campaignflow.clients.selectors import ClientSelector
from campaignflow.organization.models import WorkspaceMember
from campaignflow.organization.selectors import WorkspaceSelector


class ClientReviewerAccessService:
    ACTIVE_REQUEST_STATUSES = frozenset({
        ApprovalRequestStatus.PENDING,
        ApprovalRequestStatus.IN_PROGRESS,
    })

    UNFINISHED_REVIEWER_STATUSES = frozenset({
        ApprovalReviewerStatus.WAITING,
        ApprovalReviewerStatus.PENDING,
    })

    @staticmethod
    def require_atomic_transaction():
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Client reviewer access mutations require an active transaction.")

    @staticmethod
    def validate_model(instance):
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise ValidationError(exc.message_dict) from exc

            raise ValidationError(exc.messages) from exc

    @classmethod
    def get_current_membership(cls, *, workspace, membership, user):
        ClientReviewerAccessPermission.require_valid_membership(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        current_membership = WorkspaceSelector.get_membership(workspace_id=workspace.id, user=user)

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        ClientReviewerAccessPermission.require_admin(
            membership=current_membership, workspace_id=workspace.id, user=user,
        )

        return current_membership

    @classmethod
    def get_locked_workspace(cls, *, workspace):
        cls.require_atomic_transaction()

        locked_workspace = WorkspaceSelector.get_for_update(workspace_id=workspace.id)

        if locked_workspace is None:
            raise NotFound("Workspace not found.")

        return locked_workspace

    @classmethod
    def get_locked_client(cls, *, workspace, client_id, include_archived=False):
        cls.require_atomic_transaction()

        client = ClientSelector.get_for_update(
            workspace_id=workspace.id, client_id=client_id, include_archived=include_archived,
        )

        if client is None:
            raise NotFound("Client not found.")

        return client

    @classmethod
    def get_locked_member(cls, *, workspace, member_id, active_only=True):
        cls.require_atomic_transaction()

        queryset = WorkspaceMember.objects.select_related("user").filter(
            id=member_id, workspace_id=workspace.id,
        )

        if active_only:
            queryset = queryset.filter(user__is_active=True)

        member = queryset.select_for_update(of=("self",)).first()

        if member is None:
            raise NotFound("Workspace member not found.")

        return member

    @staticmethod
    def get_scoped_queryset(*, workspace, client):
        return ClientReviewerAccess.objects.filter(
            client_id=client.id,
            client__workspace_id=workspace.id,
            member__workspace_id=workspace.id,
        )

    @classmethod
    def get_locked_access(cls, *, workspace, client, access_id):
        cls.require_atomic_transaction()

        access = cls.get_scoped_queryset(
            workspace=workspace, client=client,
        ).select_related(
            "client", "member__user", "granted_by",
        ).select_for_update(of=("self",)).filter(id=access_id).first()

        if access is None:
            raise NotFound("Client reviewer access not found.")

        return access

    @classmethod
    def get_locked_access_by_member(cls, *, workspace, client, member_id):
        cls.require_atomic_transaction()

        return cls.get_scoped_queryset(
            workspace=workspace, client=client,
        ).select_related(
            "client", "member__user", "granted_by",
        ).select_for_update(of=("self",)).filter(member_id=member_id).first()

    @classmethod
    def get_access_details(cls, *, workspace, client, access_id):
        access = cls.get_scoped_queryset(
            workspace=workspace, client=client,
        ).select_related(
            "client", "member__user", "granted_by",
        ).filter(id=access_id).first()

        if access is None:
            raise NotFound("Client reviewer access not found.")

        return access

    @staticmethod
    def validate_reviewer(*, workspace, reviewer):
        if reviewer.workspace_id != workspace.id:
            raise ValidationError({
                "member_id": "The reviewer must belong to this workspace.",
            })

        if not reviewer.user.is_active:
            raise ValidationError({
                "member_id": "Inactive users cannot receive client reviewer access.",
            })

        if reviewer.role != WorkspaceMember.Role.GUEST:
            raise ValidationError({
                "member_id": "Client reviewer access can only be granted to guest members.",
            })

    @staticmethod
    def validate_client(*, workspace, client):
        if client.workspace_id != workspace.id:
            raise ValidationError({
                "client_id": "The client must belong to this workspace.",
            })

        if client.is_archived:
            raise ValidationError({
                "client_id": "Archived clients cannot receive reviewer access.",
            })

    @classmethod
    def get_affected_requests(cls, *, workspace, client, member_id):
        return ApprovalRequest.objects.filter(
            workspace_id=workspace.id,
            client_id=client.id,
            status__in=cls.ACTIVE_REQUEST_STATUSES,
            stages__stage_type=ApprovalStageType.CLIENT,
            stages__reviewers__member_id=member_id,
            stages__reviewers__status__in=cls.UNFINISHED_REVIEWER_STATUSES,
        ).distinct()

    @classmethod
    def get_affected_assignments(cls, *, workspace, client, member_id):
        return ApprovalRequestReviewer.objects.filter(
            member_id=member_id,
            member__workspace_id=workspace.id,
            stage__stage_type=ApprovalStageType.CLIENT,
            stage__request__workspace_id=workspace.id,
            stage__request__client_id=client.id,
            stage__request__status__in=cls.ACTIVE_REQUEST_STATUSES,
            status__in=cls.UNFINISHED_REVIEWER_STATUSES,
        )

    @classmethod
    def get_revocation_impact(cls, *, workspace, client, member_id, membership, user):
        ClientReviewerAccessPermission.require_management(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        current_membership = WorkspaceSelector.get_membership(workspace_id=workspace.id, user=user)

        if current_membership is None or current_membership.id != membership.id:
            raise PermissionDenied("Invalid workspace membership.")

        ClientReviewerAccessPermission.require_management(
            membership=current_membership, workspace_id=workspace.id, user=user,
        )

        if client.workspace_id != workspace.id:
            raise NotFound("Client not found.")

        access = cls.get_scoped_queryset(
            workspace=workspace, client=client,
        ).filter(member_id=member_id).first()

        if access is None:
            raise NotFound("Client reviewer access not found.")

        affected_requests = cls.get_affected_requests(
            workspace=workspace, client=client, member_id=member_id,
        )

        affected_assignments = cls.get_affected_assignments(
            workspace=workspace, client=client, member_id=member_id,
        )

        return {
            "access_id": str(access.id),
            "client_id": str(client.id),
            "member_id": str(member_id),
            "is_active": access.is_active,
            "affected_request_count": affected_requests.count(),
            "affected_assignment_count": affected_assignments.count(),
        }

    @classmethod
    def _create_access(cls, *, workspace, client, reviewer, user):
        cls.require_atomic_transaction()

        access = ClientReviewerAccess(
            client=client,
            member=reviewer,
            granted_by=user,
            is_active=True,
            revoked_at=None,
        )

        cls.validate_model(access)

        try:
            with transaction.atomic():
                access.save(force_insert=True)

        except IntegrityError as exc:
            existing_access = cls.get_locked_access_by_member(
                workspace=workspace, client=client, member_id=reviewer.id,
            )

            if existing_access is None:
                raise

            if existing_access.is_active:
                return existing_access

            raise ValidationError({
                "member_id": "Reviewer access already exists. Reactivate the existing access.",
            }) from exc

        return access

    @classmethod
    def _reactivate_access(cls, *, access):
        cls.require_atomic_transaction()

        if access.is_active:
            return access

        access.is_active = True
        access.revoked_at = None

        cls.validate_model(access)

        access.save(update_fields=(
            "is_active", "revoked_at", "updated_at",
        ))

        return access

    @classmethod
    def _revoke_access(cls, *, access):
        cls.require_atomic_transaction()

        if not access.is_active:
            return access

        access.is_active = False
        access.revoked_at = timezone.now()

        cls.validate_model(access)

        access.save(update_fields=(
            "is_active", "revoked_at", "updated_at",
        ))

        return access

    @classmethod
    @transaction.atomic
    def grant(cls, *, workspace, client_id, member_id, membership, user):
        ClientReviewerAccessPermission.require_admin(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        client = cls.get_locked_client(
            workspace=workspace, client_id=client_id,
        )

        reviewer = cls.get_locked_member(
            workspace=workspace, member_id=member_id,
        )

        ClientReviewerAccessPermission.require_grant(
            membership=membership, client=client, reviewer=reviewer, user=user,
        )

        cls.validate_client(workspace=workspace, client=client)
        cls.validate_reviewer(workspace=workspace, reviewer=reviewer)

        existing_access = cls.get_locked_access_by_member(
            workspace=workspace, client=client, member_id=reviewer.id,
        )

        if existing_access is not None:
            if existing_access.is_active:
                return existing_access

            raise ValidationError({
                "member_id": "Reviewer access already exists. Reactivate the existing access.",
            })

        access = cls._create_access(
            workspace=workspace, client=client, reviewer=reviewer, user=user,
        )

        return cls.get_access_details(
            workspace=workspace, client=client, access_id=access.id,
        )

    @classmethod
    @transaction.atomic
    def revoke(cls, *, workspace, client_id, access_id, membership, user, confirm_affected_requests=False):
        ClientReviewerAccessPermission.require_admin(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        if type(confirm_affected_requests) is not bool:
            raise ValidationError({
                "confirm_affected_requests": "Must be a boolean.",
            })

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        client = cls.get_locked_client(
            workspace=workspace, client_id=client_id, include_archived=True,
        )

        access = cls.get_locked_access(
            workspace=workspace, client=client, access_id=access_id,
        )

        ClientReviewerAccessPermission.require_revoke(
            membership=membership, access=access, user=user,
        )

        if not access.is_active:
            return access

        affected_requests = cls.get_affected_requests(
            workspace=workspace, client=client, member_id=access.member_id,
        )

        if not confirm_affected_requests and affected_requests.exists():
            raise ValidationError({
                "confirm_affected_requests": (
                    "This reviewer has unfinished approval assignments. "
                    "Confirm revocation to continue."
                ),
                "affected_request_count": affected_requests.count(),
            })

        access = cls._revoke_access(access=access)

        return cls.get_access_details(
            workspace=workspace, client=client, access_id=access.id,
        )

    @classmethod
    @transaction.atomic
    def reactivate(cls, *, workspace, client_id, access_id, membership, user):
        ClientReviewerAccessPermission.require_admin(
            membership=membership, workspace_id=workspace.id, user=user,
        )

        workspace = cls.get_locked_workspace(workspace=workspace)

        membership = cls.get_current_membership(
            workspace=workspace, membership=membership, user=user,
        )

        client = cls.get_locked_client(
            workspace=workspace, client_id=client_id,
        )

        access = cls.get_locked_access(
            workspace=workspace, client=client, access_id=access_id,
        )

        reviewer = cls.get_locked_member(
            workspace=workspace, member_id=access.member_id,
        )

        ClientReviewerAccessPermission.require_reactivate(
            membership=membership, access=access, user=user,
        )

        cls.validate_client(workspace=workspace, client=client)
        cls.validate_reviewer(workspace=workspace, reviewer=reviewer)

        access = cls._reactivate_access(access=access)

        return cls.get_access_details(
            workspace=workspace, client=client, access_id=access.id,
        )

    @classmethod
    def has_active_access(cls, *, workspace, client_id, member_id):
        return ClientReviewerAccessSelector.has_active_access(
            workspace_id=workspace.id, client_id=client_id, member_id=member_id,
        )