from uuid import UUID

from django.db.models import Q
from campaignflow.approvals.models import ApprovalRequestReviewer, ClientReviewerAccess
from campaignflow.approvals.selectors import ApprovalRequestReviewerSelector
from campaignflow.comments.models import Comment, CommentThread
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.models import TaskComment
from campaignflow.tasks.enums import TaskStatus
from .enums import Audience, EventType as E, ResourceType as R
from .permissions import NotificationPermission as P
from .selectors import NotificationSelector as S, ids, TASK_OPEN, CONTENT_OPEN


def mention_ids(event):
    result = set()
    for value in (event.payload.get("mentions") or [])[:50]:
        try:
            result.add(UUID(str(value)))
        except (ValueError, TypeError):
            continue
    return result


class RecipientSelector:
    """Resolve each event in bounded SQL queries, not one lookup per user."""

    @classmethod
    def approval_members(cls, workspace_id, request_id, *, clients=True):
        request = S.approvals(workspace_id).filter(pk=request_id).values("id", "client_id", "target_type", "requested_by_id").first()
        if request is None:
            return S.members(workspace_id).none()
        assignments = ApprovalRequestReviewer.objects.filter(stage__request_id=request_id, activated_at__isnull=False, member__workspace_id=workspace_id)
        internal_ids = assignments.filter(stage__stage_type="internal").values("member_id")
        internal = Q(role__in=P.INTERNAL) & (Q(pk__in=internal_ids) | Q(user_id=request["requested_by_id"]))
        if clients and request["target_type"] == "content" and request["client_id"]:
            client_ids = assignments.filter(stage__stage_type="client").values("member_id")
            grants = ClientReviewerAccess.objects.filter(client_id=request["client_id"], client__workspace_id=workspace_id, client__is_archived=False, member__workspace_id=workspace_id, is_active=True, revoked_at__isnull=True).values("member_id")
            internal |= Q(role=WorkspaceMember.Role.GUEST, pk__in=client_ids) & Q(pk__in=grants)
        return S.members(workspace_id).filter(internal)

    @classmethod
    def comment_members(cls, event):
        ws = event.workspace_id
        mentions = mention_ids(event)
        members = S.members(ws)
        if event.resource_type == R.TASK_COMMENT:
            row = TaskComment.objects.filter(pk=event.resource_id, task_id__in=ids(S.tasks(ws)), is_deleted=False).values("task_id", "task__assignee_id").first()
            if row is None:
                return members.none()
            candidates = Q(pk=row["task__assignee_id"]) | Q(user_id__in=TaskComment.objects.filter(task_id=row["task_id"], is_deleted=False).order_by().values("author_id"))
            allowed = members.filter(role__in=P.INTERNAL)
        else:
            row = Comment.objects.filter(pk=event.resource_id, thread__workspace_id=ws, thread__campaign_id__in=ids(S.campaigns(ws)), is_deleted=False).values("thread_id", "thread__approval_request_id", "thread__visibility", "thread__created_by_id", "thread__content_item_id", "thread__document_id").first()
            if row is None:
                return members.none()
            if row["thread__content_item_id"]:
                owner = S.content(ws).filter(pk=row["thread__content_item_id"]).values("assignee_id").first()
                if owner is None:
                    return members.none()
                owner_id = owner["assignee_id"]
            elif row["thread__document_id"]:
                owner = S.documents(ws).filter(pk=row["thread__document_id"]).values("owner_id").first()
                if owner is None:
                    return members.none()
                owner_id = owner["owner_id"]
            else:
                return members.none()
            candidates = Q(pk=owner_id) | Q(user_id=row["thread__created_by_id"]) | Q(user_id__in=Comment.objects.filter(thread_id=row["thread_id"], is_deleted=False).order_by().values("author_id"))
            request_id = row["thread__approval_request_id"]
            if request_id:
                permitted = cls.approval_members(ws, request_id, clients=row["thread__visibility"] == "client" and event.audience == Audience.CLIENT_ALLOWED)
                allowed = members.filter(Q(role__in=P.MANAGEMENT) | Q(pk__in=ids(permitted)))
            else:
                allowed = members.filter(role__in=P.INTERNAL)
            if row["thread__visibility"] != "client":
                allowed = allowed.filter(role__in=P.INTERNAL)
        if event.event_type == E.MENTION:
            return allowed.filter(pk__in=mentions)
        return allowed.filter(candidates).exclude(pk__in=mentions)

    @classmethod
    def resolve(cls, event):
        ws, kind, et = event.workspace_id, event.resource_type, event.event_type
        members = S.members(ws)
        internal = members.filter(role__in=P.INTERNAL)
        target_id = event.resource_id
        if kind == R.MEMBERSHIP and et == E.MEMBER_JOINED:
            result = members.filter(pk=target_id, pk__in=[event.recipient_hint])
        elif kind == R.REPORT:
            from campaignflow.reports.selectors import ReportSelector
            result = ReportSelector.notification_recipients(event)
        elif kind == R.TASK:
            tasks = S.tasks(ws).filter(pk=target_id, assignee_id=event.recipient_hint)
            if et in (E.TASK_DUE, E.TASK_OVERDUE):
                tasks = tasks.filter(TASK_OPEN, due_at=event.payload.get("deadline"))
            result = internal.filter(pk__in=tasks.values("assignee_id"))
        elif kind == R.CONTENT:
            posts = S.content(ws).filter(pk=target_id, assignee_id=event.recipient_hint)
            if et in (E.CONTENT_DUE, E.CONTENT_OVERDUE):
                posts = posts.filter(CONTENT_OPEN, publication_at=event.payload.get("deadline"))
            result = internal.filter(pk__in=posts.values("assignee_id"))
        elif kind == R.DOCUMENT:
            documents = S.documents(ws).filter(pk=target_id)
            if et == E.DOCUMENT_ASSIGNED:
                documents = documents.filter(owner_id=event.recipient_hint)
            result = internal.filter(pk__in=documents.values("owner_id"))
        elif kind == R.CAMPAIGN:
            if not S.campaigns(ws).filter(pk=target_id).exclude(status__in=("completed", "cancelled")).exists():
                return members.none()
            result = internal.filter(role__in=P.MANAGEMENT, pk=event.recipient_hint)
        elif kind == R.REVIEW:
            eligible = ApprovalRequestReviewerSelector.get_pending_queue_queryset(workspace_id=ws, member_id=event.recipient_hint).filter(pk=target_id, stage__request_id__in=ids(S.approvals(ws)))
            result = members.filter(pk__in=eligible.values("member_id"))
        elif kind == R.APPROVAL:
            requests = S.approvals(ws).filter(pk=target_id)
            if et == E.APPROVAL_REQUESTED:
                result = internal.filter(role__in=P.MANAGEMENT) if requests.exists() else members.none()
            elif et == E.APPROVAL_DECISION:
                result = internal.filter(user_id__in=requests.values("requested_by_id"))
            else:
                result = cls.approval_members(ws, target_id, clients=event.audience == Audience.CLIENT_ALLOWED)
        elif kind == R.TASK_APPROVAL:
            reviews = S.task_approvals(ws).filter(pk=target_id)
            if et == E.TASK_APPROVAL_REVIEW:
                reviews = reviews.filter(status="pending", task__status=TaskStatus.IN_REVIEW, reviewer_id=event.recipient_hint).exclude(task__assignee_id=event.recipient_hint)
                result = internal.filter(pk__in=reviews.values("reviewer_id"))
            else:
                result = internal.filter(user_id__in=reviews.values("requested_by_id"))
        elif kind in (R.COMMENT, R.TASK_COMMENT):
            result = cls.comment_members(event)
        elif kind == R.MEDIA:
            result = internal.filter(user_id__in=S.media(ws).filter(pk=target_id).values("uploaded_by_id"))
        else:
            return members.none()
        if event.audience == Audience.INTERNAL:
            result = result.filter(role__in=P.INTERNAL)
        if event.actor_id and et not in (E.TASK_ASSIGNED, E.CONTENT_ASSIGNED, E.DOCUMENT_ASSIGNED):
            result = result.exclude(user_id=event.actor_id)
        return result.order_by("pk")
