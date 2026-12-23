from django.apps import apps
from django.db.models.signals import post_save, post_delete
import structlog

from .cache import invalidate_workspace

logger = structlog.get_logger(__name__)

# Direct workspace IDs avoid additional queries on the common mutation paths.
DIRECT = ("campaigns.Campaign", "clients.Client", "organization.WorkspaceMember", "content.ContentPlatform", "content.ContentFormat", "approvals.ApprovalRequest", "analytics.FinanceSettings", "analytics.ExpenseCategory", "analytics.Expense", "analytics.TaskLaborCost", "analytics.MemberHourlyRate", "analytics.PerformanceRecord", "analytics.FinanceRevision", "utm.UTMLink")

# Resolve source foreign keys, not the changed row: works in post_delete too.
PARENTS = {
    "tasks.Task": ("campaign_id", "campaigns.Campaign", "workspace_id"),
    "tasks.TaskActivity": ("task_id", "tasks.Task", "campaign__workspace_id"),
    "tasks.TaskStatusHistory": ("task_id", "tasks.Task", "campaign__workspace_id"),
    "tasks.TaskDependency": ("task_id", "tasks.Task", "campaign__workspace_id"),
    "content.ContentItem": ("campaign_id", "campaigns.Campaign", "workspace_id"),
    "documents.Document": ("campaign_id", "campaigns.Campaign", "workspace_id"),
    "documents.DocumentVersion": ("document_id", "documents.Document", "campaign__workspace_id"),
    "approvals.TaskApproval": ("task_id", "tasks.Task", "campaign__workspace_id"),
    "approvals.ApprovalRequestStage": ("request_id", "approvals.ApprovalRequest", "workspace_id"),
    "approvals.ApprovalRequestReviewer": ("stage_id", "approvals.ApprovalRequestStage", "request__workspace_id"),
    "approvals.ClientReviewerAccess": ("client_id", "clients.Client", "workspace_id"),
    "organization.WorkspaceMemberSkill": ("workspace_member_id", "organization.WorkspaceMember", "workspace_id"),
    "organization.WorkspaceMemberAvailability": ("workspace_member_id", "organization.WorkspaceMember", "workspace_id"),
    "organization.WorkspaceMemberTimeOff": ("workspace_member_id", "organization.WorkspaceMember", "workspace_id"),
    "optimizer.OptimizationRun": ("campaign_id", "campaigns.Campaign", "workspace_id"),
    "utm.UTMLinkVersion": ("link_id", "utm.UTMLink", "workspace_id"),
}


def changed(sender, instance, using, **kwargs):
    if kwargs.get("raw"):
        return
    label = sender._meta.label
    try:
        if label == "organization.Workspace":
            workspace_id = instance.pk
        elif label in DIRECT:
            workspace_id = instance.workspace_id
        else:
            field, model, path = PARENTS[label]
            parent_id = getattr(instance, field, None)
            workspace_id = apps.get_model(model)._base_manager.using(using).filter(pk=parent_id).values_list(path, flat=True).first() if parent_id else None
        invalidate_workspace(workspace_id, using=using)
    except Exception as exc:
        # Cached values have a bounded TTL even when invalidation fails.
        logger.warning("dashboard_invalidation_source_failed", model=label, error_type=type(exc).__name__)


def register():
    for label in ("organization.Workspace", *DIRECT, *PARENTS):
        model = apps.get_model(label)
        post_save.connect(changed, sender=model, weak=False, dispatch_uid=f"cf073.dashboard.save.{label}")
        post_delete.connect(changed, sender=model, weak=False, dispatch_uid=f"cf073.dashboard.delete.{label}")
