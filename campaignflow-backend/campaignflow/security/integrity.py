"""Read-only checks of redundant tenant/parent relationships.

Never compare mutable current data with historical snapshots except for
relationships whose identity is expressly immutable.
"""
from dataclasses import dataclass

from django.apps import apps
from django.db.models import F, Q


@dataclass(frozen=True)
class ScopeRule:
    model: str
    left: str
    right: str
    match_nulls: bool = False

    @property
    def name(self):
        return f"{self.model}: {self.left} = {self.right}"


def rule(model, left, right, match_nulls=False):
    return ScopeRule(model, left, right, match_nulls)


RULES = (
    rule("campaigns.Campaign", "workspace_id", "client__workspace_id"),
    rule("tasks.Task", "campaign__workspace_id", "assignee__workspace_id"),
    rule("tasks.TaskDependency", "task__campaign_id", "depends_on_task__campaign_id"),
    rule("content.ContentItem", "campaign__workspace_id", "platform__workspace_id"),
    rule("content.ContentItem", "campaign__workspace_id", "content_format__workspace_id"),
    rule("content.ContentItem", "campaign__workspace_id", "assignee__workspace_id"),
    rule("content.ContentItem", "campaign_id", "related_task__campaign_id"),
    rule("documents.Document", "campaign__workspace_id", "owner__workspace_id"),
    rule("documents.Document", "campaign__workspace_id", "template_version__template__workspace_id"),
    rule("documents.DocumentVersion", "document_id", "restored_from__document_id"),
    rule("approvals.TaskApproval", "task__campaign__workspace_id", "reviewer__workspace_id"),
    rule("approvals.ClientReviewerAccess", "client__workspace_id", "member__workspace_id"),
    rule("approvals.ApprovalWorkflow", "workspace_id", "client__workspace_id"),
    rule("approvals.ApprovalWorkflowStageReviewer", "stage__workflow__workspace_id", "member__workspace_id"),
    rule("approvals.ApprovalRequest", "workspace_id", "campaign__workspace_id"),
    rule("approvals.ApprovalRequest", "workspace_id", "client__workspace_id"),
    rule("approvals.ApprovalRequest", "workspace_id", "workflow__workspace_id"),
    rule("approvals.ApprovalRequest", "client_id", "campaign__client_id", True),
    rule("approvals.ApprovalRequest", "campaign_id", "content_item__campaign_id"),
    rule("approvals.ApprovalRequest", "campaign_id", "document__campaign_id"),
    rule("approvals.ApprovalRequest", "document_id", "document_version__document_id"),
    rule("approvals.ApprovalRequest", "workspace_id", "previous_request__workspace_id"),
    rule("approvals.ApprovalRequest", "campaign_id", "previous_request__campaign_id"),
    rule("approvals.ApprovalRequestReviewer", "stage__request__workspace_id", "member__workspace_id"),
    rule("approvals.ApprovalDecision", "reviewer__member__user_id", "decided_by_id"),
    rule("comments.CommentThread", "workspace_id", "campaign__workspace_id"),
    rule("comments.CommentThread", "campaign_id", "content_item__campaign_id"),
    rule("comments.CommentThread", "campaign_id", "document__campaign_id"),
    rule("comments.CommentThread", "document_id", "document_version__document_id"),
    rule("comments.CommentThread", "workspace_id", "approval_request__workspace_id"),
    rule("comments.CommentThread", "campaign_id", "approval_request__campaign_id"),
    rule("media.MediaAsset", "workspace_id", "campaign__workspace_id"),
    rule("media.MediaAsset", "workspace_id", "client__workspace_id"),
    rule("media.MediaAssetVersion", "asset__workspace_id", "blob__workspace_id"),
    rule("media.MediaCollection", "document_id", "document_version__document_id"),
    rule("media.MediaCollectionEntry", "collection__content_item__campaign__workspace_id", "version__asset__workspace_id"),
    rule("media.MediaCollectionEntry", "collection__document__campaign__workspace_id", "version__asset__workspace_id"),
    rule("media.MediaPostingPlan", "campaign__workspace_id", "client__workspace_id"),
    rule("media.MediaPostingPlanSlot", "plan__campaign_id", "content_item__campaign_id"),
    rule("media.CreativeTaskMapping", "task__campaign_id", "plan__campaign_id"),
    rule("media.TaskMediaAttachment", "task__campaign__workspace_id", "version__asset__workspace_id"),
    rule("media.TaskMediaAttachment", "task__campaign_id", "mapped_content__campaign_id"),
    rule("imports.ImportJob", "workspace_id", "campaign__workspace_id"),
    rule("imports.ImportJob", "workspace_id", "client__workspace_id"),
    rule("utm.UTMLink", "workspace_id", "campaign__workspace_id"),
    rule("utm.UTMLink", "workspace_id", "client__workspace_id"),
    rule("utm.UTMLink", "workspace_id", "template__workspace_id"),
    rule("utm.UTMLink", "campaign_id", "content_item__campaign_id"),
    rule("analytics.Expense", "workspace_id", "campaign__workspace_id"),
    rule("analytics.Expense", "workspace_id", "client__workspace_id"),
    rule("analytics.Expense", "workspace_id", "category__workspace_id"),
    rule("analytics.Expense", "campaign_id", "task__campaign_id"),
    rule("analytics.Expense", "campaign_id", "content_item__campaign_id"),
    rule("analytics.TaskLaborCost", "workspace_id", "campaign__workspace_id"),
    rule("analytics.TaskLaborCost", "workspace_id", "client__workspace_id"),
    rule("analytics.TaskLaborCost", "workspace_id", "rate__workspace_id"),
    rule("analytics.TaskLaborCost", "campaign_id", "task__campaign_id"),
    rule("analytics.PerformanceRecord", "workspace_id", "campaign__workspace_id"),
    rule("analytics.PerformanceRecord", "workspace_id", "client__workspace_id"),
    rule("analytics.PerformanceRecord", "workspace_id", "platform__workspace_id"),
    rule("analytics.PerformanceRecord", "campaign_id", "content_item__campaign_id"),
    rule("analytics.PerformanceRecord", "workspace_id", "utm_version__link__workspace_id"),
    rule("analytics.FinanceRevision", "workspace_id", "campaign__workspace_id"),
    rule("analytics.FinanceRevision", "workspace_id", "client__workspace_id"),
    rule("notifications.EmailDelivery", "workspace_id", "member__workspace_id"),
    rule("notifications.EmailDelivery", "workspace_id", "invitation__workspace_id"),
    rule("notifications.Notification", "event__workspace_id", "recipient__workspace_id"),
    rule("notifications.Notification", "event__workspace_id", "email_delivery__workspace_id"),
    rule("reports.ReportTemplate", "workspace_id", "client__workspace_id"),
    rule("reports.ReportTemplate", "workspace_id", "campaign__workspace_id"),
    rule("reports.ReportScheduleRecipient", "schedule__template__workspace_id", "member__workspace_id"),
    rule("reports.ReportRun", "workspace_id", "template__workspace_id"),
    rule("reports.ReportRun", "workspace_id", "client__workspace_id"),
    rule("reports.ReportRun", "workspace_id", "campaign__workspace_id"),
    rule("reports.ReportRun", "template_id", "schedule__template_id"),
    rule("reports.ReportRecipient", "run__workspace_id", "member__workspace_id"),
    rule("reports.ReportRunCampaign", "run__workspace_id", "campaign__workspace_id"),
)


def violations(scope_rule, *, using="default"):
    model = apps.get_model(scope_rule.model)
    # Base manager avoids soft-delete/default filters. No snapshots or PII selected.
    base = model._base_manager.using(using).all().order_by()
    left_present = Q(**{scope_rule.left + "__isnull": False})
    right_present = Q(**{scope_rule.right + "__isnull": False})
    # Explicit non-null predicates avoid SQL's three-valued comparison ambiguity.
    different = left_present & right_present & ~Q(**{scope_rule.left: F(scope_rule.right)})
    if scope_rule.match_nulls:
        different |= (left_present & ~right_present) | (~left_present & right_present)
    return base.filter(different)


def find_violations(*, using="default", sample_limit=20):
    if not 1 <= sample_limit <= 100:
        raise ValueError("sample_limit must be between 1 and 100.")
    for scope_rule in RULES:
        # Bounded result, no count(*) scans after finding violations.
        sample = tuple(violations(scope_rule, using=using).values_list("pk", flat=True)[:sample_limit + 1])
        if sample:
            yield scope_rule, sample[:sample_limit], len(sample) > sample_limit
