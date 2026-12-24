"""Coarse workspace gate; object-level permission services remain mandatory."""
from rest_framework.exceptions import NotFound, PermissionDenied

# Explicit classes, not URL substrings or names supplied by a caller.
READ = frozenset({"GET", "HEAD"})
READ_POST = READ | {"POST"}
POST = frozenset({"POST"})
GUEST_ENDPOINTS = {
    "organization.apis": {"WorkspaceDetailApi": READ},
    "approvals.apis": {
        "ApprovalRequestListCreateApi": READ,
        "ApprovalRequestDetailApi": READ,
        "ApprovalRequestSnapshotApi": READ,
        "ApprovalRequestDecisionApi": POST,
        "ApprovalRequestHistoryApi": READ,
        "ApprovalRequestDecisionListApi": READ,
        "ApprovalPersonalQueueApi": READ,
    },
    "comments.apis": {
        "CommentThreadListCreateApi": READ_POST,
        "CommentThreadSummaryApi": READ,
        "CommentThreadDetailApi": READ,
        "CommentReplyListCreateApi": READ_POST,
        "CommentDetailApi": frozenset({"GET", "HEAD", "PATCH", "DELETE"}),
        "CommentThreadResolveApi": POST,
        "CommentThreadReopenApi": POST,
    },
    "media.apis": {
        "SubmittedMediaListApi": READ,
        "SubmittedMediaDownloadApi": READ,
    },
    "dashboard.apis": {
        "DashboardPersonalApi": READ,
        "DashboardApprovalSummaryApi": READ,
        "DashboardApprovalQueueApi": READ,
    },
    "notifications.apis": {
        "NotificationListApi": READ,
        "NotificationDetailApi": READ,
        "NotificationUnreadCountApi": READ,
        "NotificationReadApi": POST,
        "NotificationReadAllApi": POST,
        "NotificationPreferencesApi": READ | {"PATCH"},
    },
    "reports.apis": {
        "ReportRunListCreateApi": READ,
        "ReportRunDetailApi": READ,
        "ReportPreviewApi": READ,
        "ReportDownloadApi": READ,
    },
}

PUBLIC_ENDPOINTS = frozenset({
    ("campaignflow.authentication.apis", "CsrfTokenApi"),
    ("campaignflow.authentication.apis", "LoginApi"),
    ("campaignflow.authentication.apis", "RegisterApi"),
})

GLOBAL_PRIVATE = frozenset({
    ("campaignflow.authentication.apis", "CurrentUserApi"),
    ("campaignflow.authentication.apis", "LogoutApi"),
    ("campaignflow.organization.apis", "WorkspaceListCreateApi"),
    ("campaignflow.organization.apis", "WorkspaceInvitationAcceptApi"),
    ("campaignflow.organization.apis", "SkillListApi"),
})
LEGACY_OPTIMIZER = frozenset({
    "OptimizationPreviewApi", "OptimizationApplyApi", "OptimizationHistoryApi",
    "OptimizationDetailsApi", "CampaignScheduleApi", "CampaignCriticalPathApi",
    "CampaignRiskAnalysisApi",
})


def view_identity(view_class):
    return view_class.__module__, view_class.__name__


def unscoped_private_allowed(view_class):
    module, name = view_identity(view_class)
    return (module, name) in GLOBAL_PRIVATE or (
        module == "campaignflow.optimizer.apis" and name in LEGACY_OPTIMIZER
    )


INTERNAL_ROLES = frozenset({"admin", "manager", "member"})


def guest_method_allowed(view_class, method):
    module = view_class.__module__
    if not module.startswith("campaignflow."):
        return False
    allowed = GUEST_ENDPOINTS.get(module.removeprefix("campaignflow."), {}).get(view_class.__name__, frozenset())
    # DRF metadata can expose POST/PATCH schemas. Do not grant OPTIONS on a
    # guest-only read endpoint. CorsMiddleware handles actual CORS preflights.
    return method.upper() in allowed


def require_active_user(user):
    if not user or not user.is_authenticated or not user.is_active:
        raise PermissionDenied("Active authentication required.")


def require_workspace_member(*, workspace_id, user, view_class, method):
    from campaignflow.organization.selectors import WorkspaceSelector

    require_active_user(user)
    membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=user)
    if membership is None:
        raise NotFound("Workspace not found.")
    if membership.role in INTERNAL_ROLES:
        return membership
    if membership.role == "guest" and guest_method_allowed(view_class, method):
        return membership
    raise PermissionDenied("You do not have permission to access this resource.")


def require_optimizer_workspace(*, request, explicit_workspace_id=None):
    """Legacy optimizer routes use server-resolved context, scoped routes a URL UUID."""
    from campaignflow.organization.selectors import WorkspaceSelector

    require_active_user(request.user)
    context = getattr(request, "workspace", None)
    if explicit_workspace_id is None:
        if context is None:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"workspace": "Workspace context is required."})
        workspace_id = context.pk
    else:
        workspace_id = explicit_workspace_id
        if context is not None and str(context.pk) != str(workspace_id):
            raise NotFound("Workspace not found.")
    membership = WorkspaceSelector.get_membership(workspace_id=workspace_id, user=request.user)
    if membership is None:
        raise NotFound("Workspace not found.")
    if membership.role not in {"admin", "manager"}:
        raise PermissionDenied("Only workspace admins and managers can access optimization.")
    return membership.workspace
