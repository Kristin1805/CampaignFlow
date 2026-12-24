from django.db.models import Q, F, Subquery, OuterRef
from django.utils import timezone

from campaignflow.approvals.selectors import ApprovalRequestSelector, ApprovalRequestReviewerSelector
from campaignflow.approvals.models import ApprovalRequestReviewer, TaskApproval
from campaignflow.campaigns.models import Campaign
from campaignflow.comments.models import Comment, CommentThread
from campaignflow.comments.selectors import CommentThreadSelector
from campaignflow.content.models import ContentItem
from campaignflow.documents.models import Document
from campaignflow.media.models import MediaAssetVersion
from campaignflow.media.selectors import MediaSelector
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.models import Task, TaskComment
from campaignflow.tasks.enums import TaskStatus
from campaignflow.content.enums import ContentStatus
from .enums import Audience, ResourceType as R, EventType as E, EventStatus, DeliveryStatus
from .models import Notification, NotificationEvent, EmailDelivery, NotificationPreference, NotificationReminderSettings
from .permissions import NotificationPermission as P

TASK_OPEN = ~Q(status__in=(TaskStatus.COMPLETED, TaskStatus.CANCELLED))
CONTENT_OPEN = ~Q(status__in=(ContentStatus.PUBLISHED, ContentStatus.CANCELLED))


def ids(queryset):
    return queryset.order_by().values("pk")


class NotificationSelector:
    @staticmethod
    def members(workspace_id):
        return WorkspaceMember.objects.filter(workspace_id=workspace_id, user__is_active=True, role__in=WorkspaceMember.Role.values)

    @staticmethod
    def campaigns(workspace_id):
        return Campaign.objects.filter(workspace_id=workspace_id, is_archived=False).filter(Q(client_id__isnull=True) | Q(client__workspace_id=workspace_id, client__is_archived=False))

    @classmethod
    def tasks(cls, workspace_id):
        return Task.objects.filter(campaign_id__in=ids(cls.campaigns(workspace_id))).filter(Q(assignee_id__isnull=True) | Q(assignee__workspace_id=workspace_id))

    @classmethod
    def content(cls, workspace_id):
        return ContentItem.objects.filter(campaign_id__in=ids(cls.campaigns(workspace_id)), is_archived=False, platform__workspace_id=workspace_id, content_format__workspace_id=workspace_id).filter(Q(assignee_id__isnull=True) | Q(assignee__workspace_id=workspace_id))

    @classmethod
    def documents(cls, workspace_id):
        return Document.objects.filter(campaign_id__in=ids(cls.campaigns(workspace_id)), is_archived=False).filter(Q(owner_id__isnull=True) | Q(owner__workspace_id=workspace_id)).filter(Q(template_version_id__isnull=True) | Q(template_version__template__workspace_id=workspace_id))

    @classmethod
    def approvals(cls, workspace_id):
        return ApprovalRequestSelector.get_scoped_queryset(workspace_id=workspace_id).filter(campaign_id__in=ids(cls.campaigns(workspace_id)))

    @classmethod
    def task_approvals(cls, workspace_id):
        return TaskApproval.objects.filter(task_id__in=ids(cls.tasks(workspace_id)), reviewer__workspace_id=workspace_id)

    @staticmethod
    def media(workspace_id):
        return MediaAssetVersion.objects.filter(asset_id__in=ids(MediaSelector.assets(workspace_id)), blob__workspace_id=workspace_id)

    @staticmethod
    def preferences(member_ids):
        return NotificationPreference.objects.filter(member_id__in=member_ids)

    @staticmethod
    def reminder_settings(member_ids):
        return NotificationReminderSettings.objects.filter(member_id__in=member_ids)

    @classmethod
    def visible(cls, membership, *, inbox=True):
        """One scoped SQL queryset. All authorization checks run again on reads."""
        workspace_id, member_id = membership.workspace_id, membership.pk
        base = Notification.objects.filter(recipient_id=member_id, recipient__workspace_id=workspace_id, recipient__user_id=membership.user_id, recipient__user__is_active=True, recipient__role=membership.role, event__workspace_id=workspace_id)
        if inbox:
            base = base.filter(in_app=True)
        allowed = Q(event__resource_type=R.MEMBERSHIP, event__resource_id=member_id, event__audience=Audience.PERSONAL)
        guest = membership.role == WorkspaceMember.Role.GUEST
        if not guest and membership.role not in P.INTERNAL:
            return base.none()

        requests = cls.approvals(workspace_id)
        reviewer_requests = ApprovalRequestSelector.get_requests_for_reviewer(workspace_id=workspace_id, member_id=member_id, client_only=guest)
        if guest:
            requests = requests.filter(pk__in=ids(reviewer_requests))
        elif membership.role not in P.MANAGEMENT:
            requests = requests.filter(Q(requested_by_id=membership.user_id) | Q(pk__in=ids(reviewer_requests)))
        allowed |= Q(event__resource_type=R.APPROVAL, event__resource_id__in=ids(requests))
        pending_reviews = ApprovalRequestReviewerSelector.get_pending_queue_queryset(workspace_id=workspace_id, member_id=member_id).filter(stage__request_id__in=ids(requests))
        allowed |= Q(event__resource_type=R.REVIEW, event__resource_id__in=ids(pending_reviews))
        threads = CommentThreadSelector.get_visible_queryset(workspace_id=workspace_id, membership=membership, include_archived=False)
        comments = Comment.objects.filter(thread_id__in=ids(threads), is_deleted=False)
        allowed |= Q(event__resource_type=R.COMMENT, event__resource_id__in=ids(comments))

        from campaignflow.reports.selectors import ReportSelector
        reports = ReportSelector.visible_runs(membership)
        allowed |= Q(event__resource_type=R.REPORT, event__event_type=E.REPORT_READY, event__resource_id__in=ids(reports.filter(status__in=("ready", "expired"))))
        allowed |= Q(event__resource_type=R.REPORT, event__event_type=E.REPORT_FAILED, event__resource_id__in=ids(reports.filter(status="failed")))
        if guest:
            return base.filter(allowed).filter(event__audience__in=(Audience.CLIENT_ALLOWED, Audience.PERSONAL))

        tasks, content, documents = cls.tasks(workspace_id), cls.content(workspace_id), cls.documents(workspace_id)
        # Assignment and status notifications are visible to eligible internal
        # resource readers; deadline reminders require current responsibility.
        task_due = Q(event__event_type__in=(E.TASK_DUE, E.TASK_OVERDUE))
        content_due = Q(event__event_type__in=(E.CONTENT_DUE, E.CONTENT_OVERDUE))
        allowed |= (Q(event__resource_type=R.TASK, event__resource_id__in=ids(tasks)) & ~task_due)
        allowed |= Q(event__resource_type=R.TASK, event__resource_id__in=ids(tasks.filter(TASK_OPEN, assignee_id=member_id))) & task_due
        allowed |= (Q(event__resource_type=R.CONTENT, event__resource_id__in=ids(content)) & ~content_due)
        allowed |= Q(event__resource_type=R.CONTENT, event__resource_id__in=ids(content.filter(CONTENT_OPEN, assignee_id=member_id))) & content_due
        allowed |= Q(event__resource_type=R.DOCUMENT, event__resource_id__in=ids(documents))
        if membership.role in P.MANAGEMENT:
            allowed |= Q(event__resource_type=R.CAMPAIGN, event__resource_id__in=ids(cls.campaigns(workspace_id)))
        task_reviews = cls.task_approvals(workspace_id)
        allowed |= Q(event__resource_type=R.TASK_APPROVAL, event__event_type=E.TASK_APPROVAL_REVIEW, event__resource_id__in=ids(task_reviews.filter(reviewer_id=member_id, status="pending", task__status=TaskStatus.IN_REVIEW).exclude(task__assignee_id=member_id)))
        if membership.role not in P.MANAGEMENT:
            task_reviews = task_reviews.filter(Q(requested_by_id=membership.user_id) | Q(reviewer_id=member_id))
        allowed |= Q(event__resource_type=R.TASK_APPROVAL, event__event_type=E.TASK_APPROVAL_RESULT, event__resource_id__in=ids(task_reviews))
        allowed |= Q(event__resource_type=R.TASK_COMMENT, event__resource_id__in=ids(TaskComment.objects.filter(task_id__in=ids(tasks), is_deleted=False)))
        allowed |= Q(event__resource_type=R.MEDIA, event__resource_id__in=ids(cls.media(workspace_id)))
        return base.filter(allowed)

    @classmethod
    def inbox(cls, membership, *, unread=None, category=None):
        queryset = cls.visible(membership)
        if unread is not None:
            queryset = queryset.filter(read_at__isnull=unread)
        if category:
            queryset = queryset.filter(category=category)
        return queryset.order_by("-created_at", "-id")

    @classmethod
    def with_navigation(cls, queryset):
        # Subqueries return only IDs; content snapshots, bodies and preview
        # storage keys are never fetched.
        return queryset.select_related("event").annotate(
            review_request_id=Subquery(ApprovalRequestReviewer.objects.filter(pk=OuterRef("event__resource_id")).values("stage__request_id")[:1]),
            review_stage_id=Subquery(ApprovalRequestReviewer.objects.filter(pk=OuterRef("event__resource_id")).values("stage_id")[:1]),
            comment_thread_id=Subquery(Comment.objects.filter(pk=OuterRef("event__resource_id")).values("thread_id")[:1]),
            task_approval_task_id=Subquery(TaskApproval.objects.filter(pk=OuterRef("event__resource_id")).values("task_id")[:1]),
            task_comment_task_id=Subquery(TaskComment.objects.filter(pk=OuterRef("event__resource_id")).values("task_id")[:1]),
            media_asset_id=Subquery(MediaAssetVersion.objects.filter(pk=OuterRef("event__resource_id")).values("asset_id")[:1]),
        )

    @staticmethod
    def next_event():
        return NotificationEvent.objects.filter(status=EventStatus.PENDING, available_at__lte=timezone.now()).order_by("available_at", "id").select_for_update(skip_locked=True, of=("self",)).first()

    @staticmethod
    def next_delivery():
        return EmailDelivery.objects.filter(status=DeliveryStatus.PENDING, available_at__lte=timezone.now()).order_by("available_at", "id").select_for_update(skip_locked=True, of=("self",)).first()
