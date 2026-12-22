from django.db import transaction
from django.db.models import (
    BooleanField, Case, Count, F, IntegerField, OuterRef, Q, Subquery,
    Value, When,
)
from django.db.models.functions import Coalesce
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.approvals.enums import ApprovalRequestStatus
from campaignflow.approvals.permissions import ApprovalBasePermission
from campaignflow.approvals.selectors import ApprovalRequestSelector
from campaignflow.content.models import ContentItem
from campaignflow.content.permissions import ContentPermission
from campaignflow.documents.models import Document
from campaignflow.documents.permissions import DocumentPermission

from .constants import COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS, COMMENT_REPLY_ORDERING, COMMENT_THREAD_ORDERING
from .enums import CommentTargetType, CommentThreadStatus, CommentVisibility
from .models import Comment, CommentThread


class CommentTargetSelector:
    """Raw target lookup for services; never expose to an unverified caller."""

    @staticmethod
    def get_queryset(*, workspace, target_type):
        if target_type == CommentTargetType.CONTENT:
            queryset = ContentItem.objects.filter(
                platform__workspace_id=workspace.pk,
                content_format__workspace_id=workspace.pk,
            )
        elif target_type == CommentTargetType.DOCUMENT:
            queryset = Document.objects.all()
        else:
            raise ValidationError({"target_type": "Unsupported comment target."})

        return queryset.filter(campaign__workspace_id=workspace.pk).filter(
            Q(campaign__client__isnull=True)
            | Q(campaign__client__workspace_id=workspace.pk),
        )

    @classmethod
    def get_scope(cls, *, workspace, target_type, target_id):
        return cls.get_queryset(workspace=workspace, target_type=target_type).filter(
            pk=target_id,
        ).values("campaign_id", "campaign__client_id").first()

    @classmethod
    def get_for_update(cls, *, workspace, campaign, target_type, target_id):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Comment target locking requires an atomic transaction.")

        fields = ["id", "campaign_id", "is_archived"]
        if target_type == CommentTargetType.CONTENT:
            fields.append("approval_revision")
        else:
            fields.extend(("revision", "latest_version"))

        target = cls.get_queryset(workspace=workspace, target_type=target_type).filter(
            pk=target_id, campaign_id=campaign.pk, is_archived=False,
        ).only(*fields).select_for_update(of=("self",)).first()

        if target is not None:
            target.campaign = campaign

        return target


class CommentThreadSelector:
    """Always filter the complete workspace, target and approval scope.

    Visibility is evaluated in SQL before pagination, counting or lookup.
    No approval snapshot or document content is selected on list endpoints.
    """

    FILTER_FIELDS = frozenset({
        "campaign_id", "target_type", "content_item_id", "content_revision",
        "document_id", "document_version_id", "approval_request_id",
        "visibility", "status", "anchor_type", "is_outdated",
    })

    ARCHIVED = (
        Q(campaign__is_archived=True)
        | Q(campaign__client__is_archived=True)
        | Q(content_item__is_archived=True)
        | Q(document__is_archived=True)
    )

    @staticmethod
    def get_scoped_queryset(*, workspace_id):
        valid_requests = ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=workspace_id, include_archived=True,
        ).order_by().values("pk")

        return CommentThread.objects.filter(
            workspace_id=workspace_id, campaign__workspace_id=workspace_id,
        ).filter(
            Q(campaign__client__isnull=True) | Q(campaign__client__workspace_id=workspace_id),
        ).filter(
            Q(
                target_type=CommentTargetType.CONTENT,
                content_item__campaign_id=F("campaign_id"),
                content_item__platform__workspace_id=workspace_id,
                content_item__content_format__workspace_id=workspace_id,
                content_revision__gte=1,
                document__isnull=True, document_version__isnull=True,
            ) | Q(
                target_type=CommentTargetType.DOCUMENT,
                document__campaign_id=F("campaign_id"),
                document_version__document_id=F("document_id"),
                content_item__isnull=True, content_revision__isnull=True,
            ),
        ).filter(
            Q(approval_request__isnull=True)
            | (
                Q(
                    approval_request_id__in=Subquery(valid_requests),
                    approval_request__campaign_id=F("campaign_id"),
                    approval_request__target_type=F("target_type"),
                )
                & (
                    Q(
                        target_type=CommentTargetType.CONTENT,
                        approval_request__content_item_id=F("content_item_id"),
                        approval_request__content_revision=F("content_revision"),
                    )
                    | Q(
                        target_type=CommentTargetType.DOCUMENT,
                        approval_request__document_id=F("document_id"),
                        approval_request__document_version_id=F("document_version_id"),
                    )
                )
            ),
        ).filter(
            Q(visibility=CommentVisibility.INTERNAL)
            | (
                Q(
                    visibility=CommentVisibility.CLIENT,
                    target_type=CommentTargetType.CONTENT,
                    approval_request__isnull=False,
                    approval_request__client__isnull=False,
                )
                & (
                    Q(content_field="")
                    | Q(content_field__in=COMMENT_CLIENT_VISIBLE_CONTENT_FIELDS)
                )
            ),
        )

    @classmethod
    def get_visible_queryset(cls, *, workspace_id, membership, include_archived=False):
        ApprovalBasePermission.require_valid_membership(
            membership=membership, workspace_id=workspace_id,
        )
        queryset = cls.get_scoped_queryset(workspace_id=workspace_id)

        if ApprovalBasePermission.is_client_member(membership):
            # Current guest role, active client grant and activated assignment
            # are checked by the existing CF-066 selector.
            requests = ApprovalRequestSelector.get_requests_for_reviewer(
                workspace_id=workspace_id, member_id=membership.pk,
                client_only=True, include_archived=False,
            ).order_by().values("pk")
            return queryset.exclude(cls.ARCHIVED).filter(
                visibility=CommentVisibility.CLIENT,
                approval_request_id__in=Subquery(requests),
            )

        ApprovalBasePermission.require_internal_member(
            membership=membership, workspace_id=workspace_id,
        )
        # Ordinary content/document view permissions apply in addition to
        # approval-specific access, not in place of it.
        ContentPermission.require_view(membership=membership)
        DocumentPermission.require_view(membership=membership)

        if not ApprovalBasePermission.can_manage(membership):
            own_requests = ApprovalRequestSelector.get_scoped_queryset(
                workspace_id=workspace_id, include_archived=True,
            ).filter(requested_by_id=membership.user_id).order_by().values("pk")
            review_requests = ApprovalRequestSelector.get_requests_for_reviewer(
                workspace_id=workspace_id, member_id=membership.pk,
                client_only=False, include_archived=True,
            ).order_by().values("pk")
            queryset = queryset.filter(
                Q(approval_request__isnull=True)
                | Q(approval_request_id__in=Subquery(own_requests))
                | Q(approval_request_id__in=Subquery(review_requests)),
            )
            # Archived standalone targets are management-only. Authorized
            # approval history remains available to assigned internal users.
            queryset = queryset.exclude(cls.ARCHIVED & Q(approval_request__isnull=True))

        if not include_archived:
            queryset = queryset.exclude(cls.ARCHIVED)

        return queryset

    @classmethod
    def with_freshness(cls, *, queryset, membership):
        if ApprovalBasePermission.is_client_member(membership):
            # Guests do not receive live draft revision/version metadata.
            # SUPERSEDED is already a visible approval lifecycle state.
            return queryset.annotate(
                is_outdated=Case(
                    When(approval_request__status=ApprovalRequestStatus.SUPERSEDED, then=Value(True)),
                    default=Value(None, output_field=BooleanField()),
                    output_field=BooleanField(),
                ),
                is_archived_target=Value(False, output_field=BooleanField()),
            )

        # Exact recorded revision/version: even a newer checkpoint is a
        # different document version for annotation display purposes.
        current = (
            Q(target_type=CommentTargetType.CONTENT, content_revision=F("content_item__approval_revision"))
            | Q(
                target_type=CommentTargetType.DOCUMENT,
                document_version__version_number=F("document__latest_version"),
                document_version__document_revision=F("document__revision"),
            )
        )
        return queryset.annotate(
            is_outdated=Case(When(current, then=Value(False)), default=Value(True), output_field=BooleanField()),
            is_archived_target=Case(
                When(cls.ARCHIVED, then=Value(True)), default=Value(False), output_field=BooleanField(),
            ),
        )

    @staticmethod
    def with_counts(queryset):
        counts = Comment.objects.filter(thread_id=OuterRef("pk")).order_by().values("thread_id").annotate(
            total=Count("pk"),
            active=Count("pk", filter=Q(is_deleted=False)),
        )
        return queryset.annotate(
            message_count=Coalesce(Subquery(counts.values("total")[:1], output_field=IntegerField()), Value(0)),
            active_comment_count=Coalesce(Subquery(counts.values("active")[:1], output_field=IntegerField()), Value(0)),
        )

    @classmethod
    def get_threads(cls, *, workspace_id, membership, filters=None, with_counts=True):
        filters = dict(filters or {})
        include_archived = filters.pop("include_archived", False)
        unknown = set(filters) - cls.FILTER_FIELDS
        if unknown:
            raise ValidationError({field: "Unsupported filter." for field in sorted(unknown)})
        if ApprovalBasePermission.is_client_member(membership) and filters.get("is_outdated") is not None:
            raise PermissionDenied("Live target freshness is not available to client reviewers.")

        queryset = cls.get_visible_queryset(
            workspace_id=workspace_id, membership=membership, include_archived=include_archived,
        )
        queryset = cls.with_freshness(queryset=queryset, membership=membership)
        queryset = queryset.filter(**{key: value for key, value in filters.items() if value is not None})

        if with_counts:
            queryset = cls.with_counts(queryset)

        return queryset.order_by(*COMMENT_THREAD_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, membership, thread_id, for_update=False):
        queryset = cls.get_visible_queryset(
            workspace_id=workspace_id, membership=membership, include_archived=True,
        ).filter(pk=thread_id)
        if for_update:
            if not transaction.get_connection().in_atomic_block:
                raise RuntimeError("Comment thread locking requires an atomic transaction.")
            return queryset.select_for_update(of=("self",)).first()

        return cls.with_counts(cls.with_freshness(queryset=queryset, membership=membership)).first()

    @classmethod
    def get_summary(cls, *, workspace_id, membership, filters=None):
        queryset = cls.get_threads(
            workspace_id=workspace_id, membership=membership, filters=filters, with_counts=False,
        ).order_by()
        summary = queryset.aggregate(
            total_threads=Count("pk"),
            open_threads=Count("pk", filter=Q(status=CommentThreadStatus.OPEN)),
            resolved_threads=Count("pk", filter=Q(status=CommentThreadStatus.RESOLVED)),
            outdated_threads=Count("pk", filter=Q(is_outdated=True)),
            current_threads=Count("pk", filter=Q(is_outdated=False)),
        )
        summary["unknown_freshness_threads"] = (
            summary["total_threads"] - summary["outdated_threads"] - summary["current_threads"]
        )
        messages = Comment.objects.filter(
            thread_id__in=Subquery(queryset.values("pk")),
        ).aggregate(
            total_comments=Count("pk"),
            active_comments=Count("pk", filter=Q(is_deleted=False)),
        )
        return {**summary, **messages}


class CommentSelector:
    @staticmethod
    def get_visible_queryset(*, workspace_id, membership, thread_id):
        threads = CommentThreadSelector.get_visible_queryset(
            workspace_id=workspace_id, membership=membership, include_archived=True,
        ).filter(pk=thread_id).order_by().values("pk")
        return Comment.objects.filter(thread_id__in=Subquery(threads))

    @classmethod
    def get_comments(cls, *, workspace_id, membership, thread_id):
        return cls.get_visible_queryset(
            workspace_id=workspace_id, membership=membership, thread_id=thread_id,
        ).order_by(*COMMENT_REPLY_ORDERING)

    @classmethod
    def get_by_id(cls, *, workspace_id, membership, thread_id, comment_id, for_update=False):
        queryset = cls.get_visible_queryset(
            workspace_id=workspace_id, membership=membership, thread_id=thread_id,
        ).filter(pk=comment_id)
        if for_update:
            if not transaction.get_connection().in_atomic_block:
                raise RuntimeError("Comment locking requires an atomic transaction.")
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()