from django.db.models import Q, F, Exists, OuterRef
from django.utils import timezone
from campaignflow.organization.models import WorkspaceMember
from campaignflow.approvals.models import ClientReviewerAccess
from campaignflow.dashboard.selectors import DashboardSelector as DS
from campaignflow.media.selectors import MediaSelector
from .enums import ReportAudience, ReportStatus, ReportType
from .models import ReportTemplate, ReportSchedule, ReportRun, ReportRecipient, ReportRunCampaign, ReportSnapshot
from .permissions import ReportPermission as P


class ReportSelector:
    @staticmethod
    def management_members(workspace_id):
        return WorkspaceMember.objects.filter(workspace_id=workspace_id, user__is_active=True, role__in=P.MANAGEMENT)

    @classmethod
    def manager(cls, workspace_id, user_id):
        return cls.management_members(workspace_id).filter(user_id=user_id).select_related("workspace", "user").first()

    @staticmethod
    def valid_scope(workspace, client_id=None, campaign_id=None):
        if client_id and not DS.clients(workspace).filter(pk=client_id).exists():
            return False
        if campaign_id:
            campaign = DS.campaigns(workspace, campaign_id=campaign_id).values("client_id").first()
            if campaign is None or campaign["client_id"] != client_id:
                return False
        return True

    @staticmethod
    def templates(workspace_id):
        return ReportTemplate.objects.filter(workspace_id=workspace_id).filter(Q(client_id__isnull=True) | Q(client__workspace_id=workspace_id)).filter(Q(campaign_id__isnull=True) | Q(campaign__workspace_id=workspace_id))

    @classmethod
    def schedules(cls, workspace_id):
        return ReportSchedule.objects.filter(template_id__in=cls.templates(workspace_id).order_by().values("pk")).select_related("template")

    @classmethod
    def runs(cls, workspace_id):
        # Internal historical reports remain after archive; cross-workspace
        # records and inconsistent template scopes never enter the result.
        return ReportRun.objects.filter(workspace_id=workspace_id, template__workspace_id=workspace_id).filter(Q(client_id__isnull=True) | Q(client__workspace_id=workspace_id)).filter(Q(campaign_id__isnull=True) | Q(campaign__workspace_id=workspace_id)).filter(Q(schedule_id__isnull=True) | Q(schedule__template_id=F("template_id")))

    @staticmethod
    def guest_grants(workspace_id, client_id=None):
        query = ClientReviewerAccess.objects.filter(client__workspace_id=workspace_id, client__is_archived=False, member__workspace_id=workspace_id, member__role="guest", member__user__is_active=True, is_active=True, revoked_at__isnull=True)
        return query.filter(client_id=client_id) if client_id is not None else query

    @classmethod
    def eligible_recipients(cls, workspace_id, audience, client_id):
        members = WorkspaceMember.objects.filter(workspace_id=workspace_id, user__is_active=True)
        condition = Q(role__in=P.MANAGEMENT)
        if audience == ReportAudience.CLIENT and client_id:
            condition |= Q(role="guest", pk__in=cls.guest_grants(workspace_id, client_id).order_by().values("member_id"))
        return members.filter(condition)

    @classmethod
    def client_safe_runs(cls, workspace_id):
        invalid = ReportRunCampaign.objects.filter(run_id=OuterRef("pk")).exclude(campaign__workspace_id=workspace_id, campaign__client_id=OuterRef("client_id"), campaign__is_archived=False)
        return cls.runs(workspace_id).filter(audience=ReportAudience.CLIENT, client__workspace_id=workspace_id, client__is_archived=False, status__in=(ReportStatus.READY, ReportStatus.EXPIRED), snapshot__isnull=False).filter(Q(campaign_id__isnull=True) | Q(campaign__client_id=F("client_id"), campaign__is_archived=False)).filter(~Exists(invalid))

    @classmethod
    def visible_runs(cls, membership):
        ws = membership.workspace_id
        if membership.role in P.MANAGEMENT and membership.user.is_active:
            return cls.runs(ws)
        if membership.role != "guest" or not membership.user.is_active:
            return cls.runs(ws).none()
        grants = cls.guest_grants(ws).filter(member_id=membership.pk).order_by().values("client_id")
        recipients = ReportRecipient.objects.filter(member_id=membership.pk, granted_as_guest=True, member__workspace_id=ws, member__role="guest", member__user__is_active=True).order_by().values("run_id")
        return cls.client_safe_runs(ws).filter(client_id__in=grants, pk__in=recipients)

    @classmethod
    def notification_run_ids(cls, membership):
        return cls.visible_runs(membership).filter(status__in=(ReportStatus.READY, ReportStatus.FAILED, ReportStatus.EXPIRED)).order_by().values("pk")

    @classmethod
    def notification_recipients(cls, event):
        run = cls.runs(event.workspace_id).filter(pk=event.resource_id).first()
        if run is None or (event.event_type == "report_failed" and run.status != ReportStatus.FAILED) or (event.event_type == "report_ready" and run.status not in (ReportStatus.READY, ReportStatus.EXPIRED)) or event.event_type not in ("report_ready", "report_failed"):
            return WorkspaceMember.objects.none()
        return cls.delivery_members(run).filter(pk=event.recipient_hint)

    @classmethod
    def delivery_members(cls, run):
        """Management recipients or explicitly granted client recipients."""
        ws = run.workspace_id
        internal = ReportRecipient.objects.filter(run=run, granted_as_guest=False).values("member_id")
        managers = Q(role__in=P.MANAGEMENT) & (Q(pk__in=internal) | Q(user_id=run.requested_by_id))
        condition = managers
        if run.audience == ReportAudience.CLIENT and run.status in (ReportStatus.READY, ReportStatus.EXPIRED) and cls.client_safe_runs(ws).filter(pk=run.pk).exists():
            guests = ReportRecipient.objects.filter(run=run, granted_as_guest=True).order_by().values("member_id")
            condition |= Q(role="guest", pk__in=guests) & Q(pk__in=cls.guest_grants(ws, run.client_id).order_by().values("member_id"))
        return WorkspaceMember.objects.filter(workspace_id=ws, user__is_active=True).filter(condition).order_by("pk")

    @staticmethod
    def logo(workspace_id, version_id, client_id=None, campaign_id=None):
        if not version_id:
            return None
        # Workspace-level branding is shareable; client assets only for the
        # same client; campaign assets only for that exact campaign.
        query = MediaSelector.versions(workspace_id, include_archived=False).filter(pk=version_id, blob__kind="image")
        allowed = Q(asset__campaign_id__isnull=True, asset__client_id__isnull=True)
        if campaign_id:
            allowed |= Q(asset__campaign_id=campaign_id, asset__client_id=client_id)
        return query.filter(allowed).first()

    @staticmethod
    def next_run():
        return ReportRun.objects.filter(status=ReportStatus.QUEUED, available_at__lte=timezone.now()).order_by("available_at", "id").select_for_update(skip_locked=True, of=("self",)).first()

    @staticmethod
    def next_schedule():
        return ReportSchedule.objects.filter(is_active=True, next_run_at__lte=timezone.now()).order_by("next_run_at", "id").select_for_update(skip_locked=True, of=("self",)).first()
