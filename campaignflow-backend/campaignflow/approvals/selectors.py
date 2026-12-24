from django.db.models import Count, Exists, F, OuterRef, Prefetch, Q, Subquery

from .models import TaskApproval, ApprovalStatus, ClientReviewerAccess, ApprovalWorkflow, ApprovalWorkflowStage, ApprovalWorkflowStageReviewer, ApprovalRequest, ApprovalRequestStage, ApprovalRequestReviewer, ApprovalDecision
from .enums import ApprovalTargetType, ApprovalStageType, ApprovalRequestStatus, ApprovalStageStatus, ApprovalReviewerStatus
from .constants import (
    APPROVAL_DEFAULT_ORDERING,
    APPROVAL_WORKFLOW_ORDERING,
    APPROVAL_STAGE_ORDERING,
    APPROVAL_REVIEWER_ORDERING,
    APPROVAL_REQUEST_ORDERING,
    APPROVAL_DECISION_ORDERING,
    APPROVAL_CLIENT_ACCESS_ORDERING,
    APPROVAL_REVIEW_QUEUE_ORDERING,
    APPROVAL_REQUEST_ACTIVE_STATUSES,
    APPROVAL_REQUEST_TERMINAL_STATUSES,
    APPROVAL_STAGE_ACTIVE_STATUSES,
    APPROVAL_REVIEWER_ACTIVE_STATUSES,
)

from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.selectors import TaskSelector


class TaskApprovalSelector:
    RELATED_FIELDS = ("requested_by", "reviewer__user", "decided_by")
    DEFAULT_ORDERING = APPROVAL_DEFAULT_ORDERING

    @staticmethod
    def get_task(*, workspace, task_id, include_archived=False, for_update=False):
        queryset = TaskSelector.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).filter(id=task_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @staticmethod
    def get_scoped_queryset(*, workspace, include_archived=False):
        queryset = TaskApproval.objects.filter(
            task__campaign__workspace_id=workspace.id, reviewer__workspace_id=workspace.id,
        )

        if not include_archived:
            queryset = queryset.filter(task__campaign__is_archived=False)

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace, include_archived=False):
        return cls.get_scoped_queryset(workspace=workspace, include_archived=include_archived).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_approvals(cls, *, workspace, task_id, status=None, reviewer_id=None, include_archived=True):
        queryset = cls.get_base_queryset(workspace=workspace, include_archived=include_archived).filter(task_id=task_id)

        if status is not None:
            queryset = queryset.filter(status=status)

        if reviewer_id is not None:
            queryset = queryset.filter(reviewer_id=reviewer_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_approval(cls, *, workspace, task_id, approval_id, include_archived=True):
        return cls.get_base_queryset(workspace=workspace, include_archived=include_archived).filter(id=approval_id, task_id=task_id).first()

    @classmethod
    def get_approval_for_update(cls, *, workspace, task_id, approval_id):
        return cls.get_scoped_queryset(workspace=workspace).filter(id=approval_id, task_id=task_id).select_for_update(of=("self",)).first()

    @staticmethod
    def get_pending_approval(*, task):
        return TaskApproval.objects.filter(task_id=task.id, status=ApprovalStatus.PENDING).first()

    @staticmethod
    def has_pending_approval(*, task):
        return TaskApproval.objects.filter(task_id=task.id, status=ApprovalStatus.PENDING).exists()

    @staticmethod
    def get_reviewer(*, workspace, reviewer_id):
        return WorkspaceMember.objects.select_related("user").filter(id=reviewer_id, workspace_id=workspace.id, user__is_active=True).first()

    @classmethod
    def get_pending_for_user(cls, *, workspace, user, all_reviews=False, campaign_id=None, reviewer_id=None):
        queryset = cls.get_scoped_queryset(workspace=workspace).filter(status=ApprovalStatus.PENDING)

        if not all_reviews:
            queryset = queryset.filter(reviewer__user_id=user.id)

        if campaign_id is not None:
            queryset = queryset.filter(task__campaign_id=campaign_id)

        if reviewer_id is not None:
            queryset = queryset.filter(reviewer_id=reviewer_id)

        return queryset.select_related("task", "requested_by", "reviewer__user", "decided_by").order_by(*cls.DEFAULT_ORDERING)

class ClientReviewerAccessSelector:
    RELATED_FIELDS = ("client", "member__user", "granted_by")
    DEFAULT_ORDERING = APPROVAL_CLIENT_ACCESS_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        queryset = ClientReviewerAccess.objects.filter(
            client__workspace_id=workspace_id,
            member__workspace_id=workspace_id,
        )

        if not include_archived:
            queryset = queryset.filter(client__is_archived=False)

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace_id, include_archived=False):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_access_list(cls, *, workspace_id, client_id=None, member_id=None, is_active=None, include_archived=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        )

        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)

        if member_id is not None:
            queryset = queryset.filter(member_id=member_id)

        if is_active is not None:
            queryset = queryset.filter(is_active=is_active)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, access_id, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(id=access_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_by_client_and_member(cls, *, workspace_id, client_id, member_id, active_only=False, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(client_id=client_id, member_id=member_id)

        if active_only:
            queryset = queryset.filter(
                is_active=True,
                revoked_at__isnull=True,
                member__user__is_active=True,
                client__is_archived=False,
            )

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_active_access(cls, *, workspace_id, client_id, member_id, for_update=False):
        return cls.get_by_client_and_member(
            workspace_id=workspace_id,
            client_id=client_id,
            member_id=member_id,
            active_only=True,
            for_update=for_update,
        )

    @classmethod
    def has_active_access(cls, *, workspace_id, client_id, member_id):
        return cls.get_scoped_queryset(workspace_id=workspace_id).filter(
            client_id=client_id,
            member_id=member_id,
            is_active=True,
            revoked_at__isnull=True,
            member__user__is_active=True,
        ).exists()

    @classmethod
    def get_active_member_ids(cls, *, workspace_id, client_id, member_ids=None):
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id).filter(
            client_id=client_id,
            is_active=True,
            revoked_at__isnull=True,
            member__user__is_active=True,
        )

        if member_ids is not None:
            queryset = queryset.filter(member_id__in=member_ids)

        return set(queryset.order_by().values_list("member_id", flat=True))

    @classmethod
    def get_active_client_ids(cls, *, workspace_id, member_id):
        return cls.get_scoped_queryset(workspace_id=workspace_id).filter(
            member_id=member_id,
            is_active=True,
            revoked_at__isnull=True,
            member__user__is_active=True,
        ).order_by().values_list("client_id", flat=True)

    @classmethod
    def get_active_members(cls, *, workspace_id, client_id):
        member_ids = cls.get_scoped_queryset(workspace_id=workspace_id).filter(
            client_id=client_id,
            is_active=True,
            revoked_at__isnull=True,
        ).order_by().values("member_id")

        return WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user__is_active=True,
            id__in=member_ids,
        ).select_related("user").order_by(
            "user__first_name", "user__last_name", "id",
        )

    @staticmethod
    def get_members_by_ids(*, workspace_id, member_ids, active_only=True):
        member_ids = set(member_ids)

        if not member_ids:
            return {}

        queryset = WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            id__in=member_ids,
        ).select_related("user")

        if active_only:
            queryset = queryset.filter(user__is_active=True)

        return {
            str(member.id): member
            for member in queryset.order_by()
        }


class ApprovalWorkflowSelector:
    RELATED_FIELDS = ("client", "created_by")
    DEFAULT_ORDERING = APPROVAL_WORKFLOW_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_inactive=False, include_archived_clients=False):
        queryset = ApprovalWorkflow.objects.filter(workspace_id=workspace_id).filter(
            Q(client__isnull=True) | Q(client__workspace_id=workspace_id),
        )

        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        if not include_archived_clients:
            queryset = queryset.filter(
                Q(client__isnull=True) | Q(client__is_archived=False),
            )

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace_id, include_inactive=False, include_archived_clients=False):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_inactive=include_inactive,
            include_archived_clients=include_archived_clients,
        ).select_related(*cls.RELATED_FIELDS)

    @staticmethod
    def get_stage_queryset(*, workspace_id):
        return ApprovalWorkflowStage.objects.filter(
            workflow__workspace_id=workspace_id,
        ).order_by(*APPROVAL_STAGE_ORDERING)

    @staticmethod
    def get_stage_reviewer_queryset(*, workspace_id):
        return ApprovalWorkflowStageReviewer.objects.filter(
            stage__workflow__workspace_id=workspace_id,
            member__workspace_id=workspace_id,
        ).select_related("member__user").order_by(*APPROVAL_REVIEWER_ORDERING)

    @classmethod
    def with_configuration(cls, queryset, *, workspace_id):
        reviewer_queryset = cls.get_stage_reviewer_queryset(
            workspace_id=workspace_id,
        )

        stage_queryset = cls.get_stage_queryset(
            workspace_id=workspace_id,
        ).prefetch_related(
            Prefetch("reviewers", queryset=reviewer_queryset, to_attr="prefetched_reviewers"),
        )

        return queryset.prefetch_related(
            Prefetch("stages", queryset=stage_queryset, to_attr="prefetched_stages"),
        )

    @staticmethod
    def with_summary(queryset):
        return queryset.annotate(
            stage_count=Count("stages", distinct=True),
            reviewer_count=Count("stages__reviewers"),
        )

    @classmethod
    def get_workflows(cls, *, workspace_id, target_type=None, client_id=None, include_global=True, include_inactive=False, include_archived_clients=False, search=None, with_summary=True):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_inactive=include_inactive,
            include_archived_clients=include_archived_clients,
        )

        if target_type is not None:
            queryset = queryset.filter(target_type=target_type)

        if client_id is not None:
            if include_global:
                queryset = queryset.filter(
                    Q(client_id=client_id) | Q(client__isnull=True),
                )
            else:
                queryset = queryset.filter(client_id=client_id)

        elif not include_global:
            queryset = queryset.filter(client__isnull=False)

        if search:
            search = search.strip()

            if search:
                queryset = queryset.filter(name__icontains=search)

        if with_summary:
            queryset = cls.with_summary(queryset)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_available_workflows(cls, *, workspace_id, target_type, client_id=None):
        queryset = cls.get_base_queryset(workspace_id=workspace_id).filter(
            target_type=target_type,
        )

        if client_id is None:
            queryset = queryset.filter(client__isnull=True).exclude(
                stages__stage_type=ApprovalStageType.CLIENT,
            )
        else:
            queryset = queryset.filter(
                Q(client_id=client_id) | Q(client__isnull=True),
            )

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, workflow_id, include_inactive=False, include_archived_clients=False, with_configuration=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_inactive=include_inactive,
            include_archived_clients=include_archived_clients,
        ).filter(id=workflow_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        if with_configuration:
            queryset = cls.with_configuration(queryset, workspace_id=workspace_id)

        return queryset.first()

    @classmethod
    def get_for_update(cls, *, workspace_id, workflow_id, include_inactive=False, include_archived_clients=False, with_configuration=False):
        return cls.get_by_id(
            workspace_id=workspace_id,
            workflow_id=workflow_id,
            include_inactive=include_inactive,
            include_archived_clients=include_archived_clients,
            with_configuration=with_configuration,
            for_update=True,
        )

    @classmethod
    def get_stages(cls, *, workspace_id, workflow_id, with_reviewers=False, for_update=False):
        queryset = cls.get_stage_queryset(workspace_id=workspace_id).filter(
            workflow_id=workflow_id,
        )

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        if with_reviewers:
            queryset = queryset.prefetch_related(
                Prefetch(
                    "reviewers",
                    queryset=cls.get_stage_reviewer_queryset(workspace_id=workspace_id),
                    to_attr="prefetched_reviewers",
                ),
            )

        return queryset

    @classmethod
    def get_stage(cls, *, workspace_id, workflow_id, stage_id, for_update=False):
        queryset = cls.get_stage_queryset(workspace_id=workspace_id).filter(
            id=stage_id,
            workflow_id=workflow_id,
        )

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_stage_reviewers(cls, *, workspace_id, workflow_id, stage_id):
        return cls.get_stage_reviewer_queryset(workspace_id=workspace_id).filter(
            stage_id=stage_id,
            stage__workflow_id=workflow_id,
        )

    @classmethod
    def get_workflow_reviewer_ids(cls, *, workspace_id, workflow_id):
        return set(
            cls.get_stage_reviewer_queryset(workspace_id=workspace_id)
            .filter(stage__workflow_id=workflow_id)
            .order_by()
            .values_list("member_id", flat=True)
        )

    @classmethod
    def has_requests(cls, *, workspace_id, workflow_id):
        return ApprovalRequest.objects.filter(
            workspace_id=workspace_id,
            workflow_id=workflow_id,
            workflow__workspace_id=workspace_id,
        ).exists()

    @classmethod
    def has_active_requests(cls, *, workspace_id, workflow_id):
        return ApprovalRequest.objects.filter(
            workspace_id=workspace_id,
            workflow_id=workflow_id,
            workflow__workspace_id=workspace_id,
            status__in=APPROVAL_REQUEST_ACTIVE_STATUSES,
        ).exists()


class ApprovalRequestSelector:
    RELATED_FIELDS = ("campaign", "client", "requested_by", "cancelled_by")
    DEFAULT_ORDERING = APPROVAL_REQUEST_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        queryset = ApprovalRequest.objects.filter(
            workspace_id=workspace_id,
            campaign__workspace_id=workspace_id,
            workflow__workspace_id=workspace_id,
            workflow__target_type=F("target_type"),
        ).filter(
            Q(client__isnull=True, campaign__client__isnull=True)
            | Q(client__workspace_id=workspace_id, client_id=F("campaign__client_id")),
        ).filter(
            Q(workflow__client__isnull=True)
            | Q(workflow__client_id=F("client_id")),
        ).filter(
            Q(
                target_type=ApprovalTargetType.CONTENT,
                content_item__campaign_id=models_field_campaign(),
                document__isnull=True,
                document_version__isnull=True,
            )
            | Q(
                target_type=ApprovalTargetType.DOCUMENT,
                document__campaign_id=models_field_campaign(),
                document_version__document_id=models_field_document(),
                content_item__isnull=True,
            ),
        )

        if not include_archived:
            queryset = queryset.filter(
                campaign__is_archived=False,
            ).filter(
                Q(client__isnull=True) | Q(client__is_archived=False),
            ).filter(
                Q(target_type=ApprovalTargetType.CONTENT, content_item__is_archived=False)
                | Q(target_type=ApprovalTargetType.DOCUMENT, document__is_archived=False),
            )

        return queryset

    @classmethod
    def get_base_queryset(cls, *, workspace_id, include_archived=False, include_snapshot=False):
        queryset = cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).select_related(*cls.RELATED_FIELDS)

        if not include_snapshot:
            queryset = queryset.defer("content_snapshot")

        return queryset

    @staticmethod
    def with_target_details(queryset):
        return queryset.select_related(
            "content_item", "document", "document_version",
        ).defer(
            "content_item__description",
            "content_item__copy", "content_item__creative_instructions",
            "content_item__internal_notes", "content_item__hashtags",
            "document__content", "document__structure_snapshot",
        )

    @staticmethod
    def with_summary(queryset):
        stage_queryset = ApprovalRequestStage.objects.filter(
            request_id=OuterRef("pk"),
            status=ApprovalStageStatus.PENDING,
        )

        return queryset.annotate(
            stage_count=Count("stages", distinct=True),
            approved_stage_count=Count(
                "stages",
                filter=Q(stages__status=ApprovalStageStatus.APPROVED),
                distinct=True,
            ),
            has_pending_stage=Exists(stage_queryset),
        )

    @classmethod
    def get_requests(cls, *, workspace_id, campaign_id=None, client_id=None, workflow_id=None, target_type=None, status=None, requested_by_id=None, content_item_id=None, document_id=None, include_archived=False, active_only=False, with_summary=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        )

        filters = {
            "campaign_id": campaign_id,
            "client_id": client_id,
            "workflow_id": workflow_id,
            "target_type": target_type,
            "status": status,
            "requested_by_id": requested_by_id,
            "content_item_id": content_item_id,
            "document_id": document_id,
        }

        queryset = queryset.filter(**{
            field: value
            for field, value in filters.items()
            if value is not None
        })

        if active_only:
            queryset = queryset.filter(status__in=APPROVAL_REQUEST_ACTIVE_STATUSES)

        if with_summary:
            queryset = cls.with_summary(queryset)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, request_id, include_archived=False, include_snapshot=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
            include_snapshot=include_snapshot,
        ).filter(id=request_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_for_update(cls, *, workspace_id, request_id, include_archived=False, include_snapshot=False):
        return cls.get_by_id(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
            include_snapshot=include_snapshot,
            for_update=True,
        )

    @classmethod
    def get_target_queryset(cls, *, workspace_id, target_type, target_id, include_archived=False):
        queryset = cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(target_type=target_type)

        if target_type == ApprovalTargetType.CONTENT:
            return queryset.filter(content_item_id=target_id)

        if target_type == ApprovalTargetType.DOCUMENT:
            return queryset.filter(document_id=target_id)

        return queryset.none()

    @classmethod
    def get_active_for_target(cls, *, workspace_id, target_type, target_id, for_update=False):
        queryset = cls.get_target_queryset(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
            include_archived=True,
        ).filter(
            status__in=APPROVAL_REQUEST_ACTIVE_STATUSES,
        ).defer("content_snapshot")

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.order_by(*cls.DEFAULT_ORDERING).first()

    @classmethod
    def has_active_for_target(cls, *, workspace_id, target_type, target_id):
        return cls.get_target_queryset(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
            include_archived=True,
        ).filter(
            status__in=APPROVAL_REQUEST_ACTIVE_STATUSES,
        ).exists()

    @classmethod
    def get_target_history(cls, *, workspace_id, target_type, target_id, status=None, include_archived=True):
        queryset = cls.get_target_queryset(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
            include_archived=include_archived,
        ).select_related(*cls.RELATED_FIELDS).defer("content_snapshot")

        if status is not None:
            queryset = queryset.filter(status=status)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_latest_for_target(cls, *, workspace_id, target_type, target_id, include_archived=True):
        return cls.get_target_history(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
            include_archived=include_archived,
        ).first()

    @classmethod
    def get_latest_completed_for_target(cls, *, workspace_id, target_type, target_id):
        return cls.get_target_history(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
        ).filter(
            status__in=APPROVAL_REQUEST_TERMINAL_STATUSES,
        ).first()

    @classmethod
    def get_latest_approved_for_target(cls, *, workspace_id, target_type, target_id):
        return cls.get_target_history(
            workspace_id=workspace_id,
            target_type=target_type,
            target_id=target_id,
            status=ApprovalRequestStatus.APPROVED,
        ).first()

    @classmethod
    def get_approved_document_version(cls, *, workspace_id, document_id, document_version_id):
        return cls.get_target_history(
            workspace_id=workspace_id,
            target_type=ApprovalTargetType.DOCUMENT,
            target_id=document_id,
            status=ApprovalRequestStatus.APPROVED,
        ).filter(document_version_id=document_version_id).first()

    @classmethod
    def get_approved_content_snapshot(cls, *, workspace_id, content_item_id, snapshot_hash, schema_version):
        # This is deliberately stricter than a historical hash lookup:
        # only the latest request for the live, exact revision can qualify.
        history = cls.get_target_history(
            workspace_id=workspace_id,
            target_type=ApprovalTargetType.CONTENT,
            target_id=content_item_id,
            include_archived=False,
        )
        return history.filter(
            pk=Subquery(history.values("pk")[:1]),
            status=ApprovalRequestStatus.APPROVED,
            content_revision=F("content_item__approval_revision"),
            content_revision__isnull=False,
            content_snapshot_hash=snapshot_hash,
            content_snapshot_schema_version=schema_version,
        ).first()

    @classmethod
    def get_resubmissions(cls, *, workspace_id, request_id):
        return cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=True,
        ).filter(previous_request_id=request_id).order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_requests_for_reviewer(cls, *, workspace_id, member_id, client_only=False, include_archived=False, status=None):
        assignments = ApprovalRequestReviewer.objects.filter(
            stage__request_id=OuterRef("pk"),
            member_id=member_id,
            member__workspace_id=workspace_id,
            member__user__is_active=True,
            activated_at__isnull=False,
        )

        if client_only:
            assignments = assignments.filter(
                stage__stage_type=ApprovalStageType.CLIENT,
                member__role=WorkspaceMember.Role.GUEST,
            )
        else:
            assignments = assignments.filter(
                stage__stage_type=ApprovalStageType.INTERNAL,
                member__role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER),
            )

        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived and not client_only,
        ).filter(Exists(assignments))

        if client_only:
            active_access = ClientReviewerAccess.objects.filter(
                client_id=OuterRef("client_id"),
                client__workspace_id=workspace_id,
                client__is_archived=False,
                member_id=member_id,
                member__workspace_id=workspace_id,
                member__user__is_active=True,
                is_active=True,
                revoked_at__isnull=True,
            )

            queryset = queryset.filter(
                target_type=ApprovalTargetType.CONTENT,
            ).filter(Exists(active_access))

        if status is not None:
            queryset = queryset.filter(status=status)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_status_summary(cls, *, workspace_id, campaign_id=None, client_id=None, target_type=None, include_archived=False):
        queryset = cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        )

        if campaign_id is not None:
            queryset = queryset.filter(campaign_id=campaign_id)

        if client_id is not None:
            queryset = queryset.filter(client_id=client_id)

        if target_type is not None:
            queryset = queryset.filter(target_type=target_type)

        result = queryset.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status=ApprovalRequestStatus.PENDING)),
            in_progress=Count("id", filter=Q(status=ApprovalRequestStatus.IN_PROGRESS)),
            approved=Count("id", filter=Q(status=ApprovalRequestStatus.APPROVED)),
            changes_requested=Count("id", filter=Q(status=ApprovalRequestStatus.CHANGES_REQUESTED)),
            cancelled=Count("id", filter=Q(status=ApprovalRequestStatus.CANCELLED)),
            superseded=Count("id", filter=Q(status=ApprovalRequestStatus.SUPERSEDED)),
        )

        result["active"] = result["pending"] + result["in_progress"]

        return result


class ApprovalRequestStageSelector:
    DEFAULT_ORDERING = APPROVAL_STAGE_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        requests = ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).order_by().values("id")

        return ApprovalRequestStage.objects.filter(request_id__in=requests)

    @classmethod
    def get_stages(cls, *, workspace_id, request_id, include_archived=False, for_update=False):
        queryset = cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(request_id=request_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, request_id, stage_id, include_archived=False, for_update=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
            for_update=for_update,
        ).filter(id=stage_id).first()

    @classmethod
    def get_for_update(cls, *, workspace_id, request_id, stage_id, include_archived=False):
        return cls.get_by_id(
            workspace_id=workspace_id,
            request_id=request_id,
            stage_id=stage_id,
            include_archived=include_archived,
            for_update=True,
        )

    @classmethod
    def get_pending_stage(cls, *, workspace_id, request_id, include_archived=False, for_update=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
            for_update=for_update,
        ).filter(status=ApprovalStageStatus.PENDING).first()

    @classmethod
    def get_first_waiting_stage(cls, *, workspace_id, request_id, for_update=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            for_update=for_update,
        ).filter(status=ApprovalStageStatus.WAITING).first()

    @classmethod
    def get_next_stage(cls, *, workspace_id, request_id, current_position, for_update=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            for_update=for_update,
        ).filter(position__gt=current_position).first()

    @classmethod
    def get_previous_stages(cls, *, workspace_id, request_id, current_position):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
        ).filter(position__lt=current_position)

    @classmethod
    def get_active_stages(cls, *, workspace_id, request_id, include_archived=False, for_update=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
            for_update=for_update,
        ).filter(status__in=APPROVAL_STAGE_ACTIVE_STATUSES)

    @classmethod
    def get_stages_with_reviewers(cls, *, workspace_id, request_id, include_archived=False, include_decisions=False):
        reviewer_queryset = ApprovalRequestReviewerSelector.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        )

        if include_decisions:
            reviewer_queryset = reviewer_queryset.select_related("decision__decided_by")

        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
        ).prefetch_related(
            Prefetch(
                "reviewers",
                queryset=reviewer_queryset.order_by(*APPROVAL_REVIEWER_ORDERING),
                to_attr="prefetched_reviewers",
            ),
        )

    @classmethod
    def get_stage_statuses(cls, *, workspace_id, request_id, include_archived=False):
        return list(
            cls.get_stages(
                workspace_id=workspace_id,
                request_id=request_id,
                include_archived=include_archived,
            ).values_list("status", flat=True)
        )

    @classmethod
    def get_stage_count(cls, *, workspace_id, request_id, include_archived=False):
        return cls.get_stages(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
        ).count()


class ApprovalRequestReviewerSelector:
    RELATED_FIELDS = ("member__user",)
    DEFAULT_ORDERING = APPROVAL_REVIEWER_ORDERING
    QUEUE_ORDERING = APPROVAL_REVIEW_QUEUE_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        requests = ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).order_by().values("id")

        return ApprovalRequestReviewer.objects.filter(
            stage__request_id__in=requests,
            member__workspace_id=workspace_id,
        )

    @classmethod
    def get_base_queryset(cls, *, workspace_id, include_archived=False):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_by_id(cls, *, workspace_id, request_id, reviewer_id, stage_id=None, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            id=reviewer_id,
            stage__request_id=request_id,
        )

        if stage_id is not None:
            queryset = queryset.filter(stage_id=stage_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_for_update(cls, *, workspace_id, request_id, reviewer_id, stage_id=None, include_archived=False):
        return cls.get_by_id(
            workspace_id=workspace_id,
            request_id=request_id,
            reviewer_id=reviewer_id,
            stage_id=stage_id,
            include_archived=include_archived,
            for_update=True,
        )

    @classmethod
    def get_stage_reviewers(cls, *, workspace_id, request_id, stage_id, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            stage__request_id=request_id,
            stage_id=stage_id,
        )

        if for_update:
            queryset = queryset.select_for_update(of=("self",)).order_by("id")
        else:
            queryset = queryset.order_by(*cls.DEFAULT_ORDERING)

        return queryset

    @classmethod
    def get_request_reviewers(cls, *, workspace_id, request_id, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(stage__request_id=request_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",)).order_by("stage_id", "id")
        else:
            queryset = queryset.order_by("stage__position", *cls.DEFAULT_ORDERING)

        return queryset

    @classmethod
    def get_for_member(cls, *, workspace_id, request_id, stage_id, member_id, include_archived=False, for_update=False):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            stage__request_id=request_id,
            stage_id=stage_id,
            member_id=member_id,
        )

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_pending_for_member(cls, *, workspace_id, request_id, member_id, for_update=False):
        queryset = cls.get_pending_queue_queryset(
            workspace_id=workspace_id, member_id=member_id,
        ).filter(stage__request_id=request_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_active_reviewers(cls, *, workspace_id, request_id, stage_id=None, include_archived=False, for_update=False):
        queryset = cls.get_request_reviewers(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
            for_update=for_update,
        ).filter(status__in=APPROVAL_REVIEWER_ACTIVE_STATUSES)

        if stage_id is not None:
            queryset = queryset.filter(stage_id=stage_id)

        return queryset

    @classmethod
    def get_stage_reviewer_statuses(cls, *, workspace_id, request_id, stage_id):
        return list(
            cls.get_scoped_queryset(workspace_id=workspace_id)
            .filter(stage__request_id=request_id, stage_id=stage_id)
            .order_by()
            .values_list("status", flat=True)
        )

    @classmethod
    def get_stage_reviewer_summary(cls, *, workspace_id, request_id, stage_id, include_archived=False):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            stage__request_id=request_id,
            stage_id=stage_id,
        ).aggregate(
            total=Count("id"),
            waiting=Count("id", filter=Q(status=ApprovalReviewerStatus.WAITING)),
            pending=Count("id", filter=Q(status=ApprovalReviewerStatus.PENDING)),
            approved=Count("id", filter=Q(status=ApprovalReviewerStatus.APPROVED)),
            changes_requested=Count("id", filter=Q(status=ApprovalReviewerStatus.CHANGES_REQUESTED)),
            cancelled=Count("id", filter=Q(status=ApprovalReviewerStatus.CANCELLED)),
            skipped=Count("id", filter=Q(status=ApprovalReviewerStatus.SKIPPED)),
        )

    @classmethod
    def get_pending_queue_queryset(cls, *, workspace_id, member_id=None, campaign_id=None, client_id=None, target_type=None, stage_type=None):
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id).filter(
            status=ApprovalReviewerStatus.PENDING,
            activated_at__isnull=False,
            stage__status=ApprovalStageStatus.PENDING,
            stage__request__status=ApprovalRequestStatus.IN_PROGRESS,
            member__user__is_active=True,
        )

        if member_id is not None:
            queryset = queryset.filter(member_id=member_id)

        if campaign_id is not None:
            queryset = queryset.filter(stage__request__campaign_id=campaign_id)

        if client_id is not None:
            queryset = queryset.filter(stage__request__client_id=client_id)

        if target_type is not None:
            queryset = queryset.filter(stage__request__target_type=target_type)

        if stage_type is not None:
            queryset = queryset.filter(stage__stage_type=stage_type)

        active_access = ClientReviewerAccess.objects.filter(
            client_id=OuterRef("stage__request__client_id"),
            client__workspace_id=workspace_id,
            client__is_archived=False,
            member_id=OuterRef("member_id"),
            member__workspace_id=workspace_id,
            is_active=True,
            revoked_at__isnull=True,
        )

        return queryset.filter(
            Q(
                stage__stage_type=ApprovalStageType.INTERNAL,
                member__role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER),
            )
            | (
                Q(
                    stage__stage_type=ApprovalStageType.CLIENT,
                    stage__request__target_type=ApprovalTargetType.CONTENT,
                    stage__request__client__isnull=False,
                    member__role=WorkspaceMember.Role.GUEST,
                )
                & Q(Exists(active_access))
            ),
        )

    @classmethod
    def get_pending_queue(cls, *, workspace_id, member_id, campaign_id=None, client_id=None, target_type=None, stage_type=None):
        return cls.get_pending_queue_queryset(
            workspace_id=workspace_id,
            member_id=member_id,
            campaign_id=campaign_id,
            client_id=client_id,
            target_type=target_type,
            stage_type=stage_type,
        ).select_related(
            "member__user",
            "stage",
            "stage__request",
            "stage__request__campaign",
            "stage__request__client",
            "stage__request__requested_by",
        ).defer(
            "stage__request__content_snapshot",
        ).order_by(*cls.QUEUE_ORDERING)

    @classmethod
    def get_management_pending_queue(cls, *, workspace_id, campaign_id=None, client_id=None, member_id=None, target_type=None, stage_type=None):
        return cls.get_pending_queue_queryset(
            workspace_id=workspace_id,
            member_id=member_id,
            campaign_id=campaign_id,
            client_id=client_id,
            target_type=target_type,
            stage_type=stage_type,
        ).select_related(
            "member__user",
            "stage",
            "stage__request",
            "stage__request__campaign",
            "stage__request__client",
            "stage__request__requested_by",
        ).defer(
            "stage__request__content_snapshot",
        ).order_by(*cls.QUEUE_ORDERING)

    @classmethod
    def get_pending_count(cls, *, workspace_id, member_id, stage_type=None):
        return cls.get_pending_queue_queryset(
            workspace_id=workspace_id,
            member_id=member_id,
            stage_type=stage_type,
        ).count()

    @classmethod
    def get_pending_summary(cls, *, workspace_id, member_id, stage_type=None):
        return cls.get_pending_queue_queryset(
            workspace_id=workspace_id,
            member_id=member_id,
            stage_type=stage_type,
        ).aggregate(
            total=Count("id"),
            internal=Count("id", filter=Q(stage__stage_type=ApprovalStageType.INTERNAL)),
            client=Count("id", filter=Q(stage__stage_type=ApprovalStageType.CLIENT)),
            content=Count("id", filter=Q(stage__request__target_type=ApprovalTargetType.CONTENT)),
            document=Count("id", filter=Q(stage__request__target_type=ApprovalTargetType.DOCUMENT)),
        )

    @classmethod
    def has_request_assignment(cls, *, workspace_id, request_id, member_id, activated_only=False, include_archived=False):
        queryset = cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            stage__request_id=request_id,
            member_id=member_id,
            member__user__is_active=True,
        )

        if activated_only:
            queryset = queryset.filter(activated_at__isnull=False)

        return queryset.exists()


class ApprovalDecisionSelector:
    RELATED_FIELDS = ("decided_by", "reviewer__member__user")
    DEFAULT_ORDERING = APPROVAL_DECISION_ORDERING

    @staticmethod
    def get_scoped_queryset(*, workspace_id, include_archived=False):
        reviewers = ApprovalRequestReviewerSelector.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).order_by().values("id")

        return ApprovalDecision.objects.filter(reviewer_id__in=reviewers)

    @classmethod
    def get_base_queryset(cls, *, workspace_id, include_archived=False):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).select_related(*cls.RELATED_FIELDS)

    @classmethod
    def get_by_id(cls, *, workspace_id, request_id, decision_id, include_archived=True):
        return cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            id=decision_id,
            reviewer__stage__request_id=request_id,
        ).first()

    @classmethod
    def get_for_reviewer(cls, *, workspace_id, request_id, reviewer_id, include_archived=True):
        return cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            reviewer_id=reviewer_id,
            reviewer__stage__request_id=request_id,
        ).first()

    @classmethod
    def get_request_decisions(cls, *, workspace_id, request_id, decision=None, member_id=None, include_archived=True):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            reviewer__stage__request_id=request_id,
        ).select_related("reviewer__stage")

        if decision is not None:
            queryset = queryset.filter(decision=decision)

        if member_id is not None:
            queryset = queryset.filter(reviewer__member_id=member_id)

        return queryset.order_by(*cls.DEFAULT_ORDERING)

    @classmethod
    def get_stage_decisions(cls, *, workspace_id, request_id, stage_id, include_archived=True):
        return cls.get_request_decisions(
            workspace_id=workspace_id,
            request_id=request_id,
            include_archived=include_archived,
        ).filter(reviewer__stage_id=stage_id)

    @classmethod
    def get_member_decisions(cls, *, workspace_id, member_id, decision=None, include_archived=True):
        queryset = cls.get_base_queryset(
            workspace_id=workspace_id,
            include_archived=include_archived,
        ).filter(
            reviewer__member_id=member_id,
        ).select_related(
            "reviewer__stage",
            "reviewer__stage__request",
        ).defer(
            "reviewer__stage__request__content_snapshot",
        )

        if decision is not None:
            queryset = queryset.filter(decision=decision)

        return queryset.order_by("-created_at", "-id")

    @classmethod
    def has_decision(cls, *, workspace_id, request_id, reviewer_id):
        return cls.get_scoped_queryset(
            workspace_id=workspace_id,
            include_archived=True,
        ).filter(
            reviewer_id=reviewer_id,
            reviewer__stage__request_id=request_id,
        ).exists()


# Foreign key expressions used by approval scope validation.

def models_field_campaign():
    from django.db.models import F

    return F("campaign_id")


def models_field_document():
    from django.db.models import F

    return F("document_id")