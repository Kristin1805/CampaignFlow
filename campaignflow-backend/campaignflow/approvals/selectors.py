from campaignflow.approvals.models import TaskApproval, ApprovalStatus
from campaignflow.organization.models import WorkspaceMember
from campaignflow.tasks.selectors import TaskSelector


class TaskApprovalSelector:
    RELATED_FIELDS = ("requested_by", "reviewer__user", "decided_by")
    DEFAULT_ORDERING = ("-created_at", "-id")

    @staticmethod
    def get_task(*, workspace, task_id, include_archived=False, for_update=False):
        queryset = TaskSelector.get_scoped_queryset(workspace_id=workspace.id, include_archived=include_archived).filter(id=task_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @staticmethod
    def get_scoped_queryset(*, workspace, include_archived=False):
        queryset = TaskApproval.objects.filter(task__campaign__workspace_id=workspace.id)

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

        return queryset.select_related("task", "requested_by", "reviewer__user").order_by(*cls.DEFAULT_ORDERING)