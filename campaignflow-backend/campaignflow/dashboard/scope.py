from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from .constants import DEFAULT_REPORT_DAYS, DEFAULT_WORKLOAD_DAYS, DEFAULT_UPCOMING_DAYS, MAX_REPORT_DAYS, MAX_WORKLOAD_DAYS, MAX_UPCOMING_DAYS
from .permissions import DashboardPermission
from .selectors import DashboardSelector


@dataclass(frozen=True)
class DashboardScope:
    membership: object
    campaign_id: object
    client_id: object
    date_from: object
    date_to: object
    grouping: str
    upcoming_days: int
    as_of: datetime
    personal: bool = False

    @property
    def workspace(self):
        return self.membership.workspace

    @property
    def tz(self):
        return ZoneInfo(self.workspace.timezone)

    @property
    def today(self):
        return self.as_of.astimezone(self.tz).date()

    @property
    def period_start(self):
        return datetime.combine(self.date_from, time.min, tzinfo=self.tz)

    @property
    def period_end(self):
        return datetime.combine(self.date_to + timedelta(days=1), time.min, tzinfo=self.tz)

    @property
    def upcoming_end(self):
        return datetime.combine(self.today + timedelta(days=self.upcoming_days), time.min, tzinfo=self.tz)

    @property
    def own_member_id(self):
        return self.membership.pk if self.personal else None

    @classmethod
    def resolve(cls, *, workspace_id, user, filters, campaign_id=None, client_id=None, personal=False, workload=False):
        membership = DashboardPermission.membership(workspace_id=workspace_id, user=user)
        if personal:
            DashboardPermission.require_personal(membership, user)
            if filters.get("member_id") not in (None, membership.pk):
                raise PermissionDenied("Personal dashboards cannot view another member.")
        else:
            DashboardPermission.require_management(membership)
        for key, path_value in (("campaign_id", campaign_id), ("client_id", client_id)):
            if path_value is not None and filters.get(key) not in (None, path_value):
                raise ValidationError({key: "Query parameter conflicts with URL scope."})
        campaign_id = campaign_id or filters.get("campaign_id")
        client_id = client_id or filters.get("client_id")
        workspace = membership.workspace
        # A guest may narrow their own queue, but must never probe the
        # existence of campaigns or clients outside their permitted assignments.
        if not (personal and DashboardPermission.is_guest(membership)):
            if client_id is not None and not DashboardSelector.clients(workspace).filter(pk=client_id).exists():
                raise NotFound("Client not found.")
            if campaign_id is not None:
                if not DashboardSelector.campaigns(workspace, client_id=client_id).filter(pk=campaign_id).exists():
                    raise NotFound("Campaign not found.")
            if filters.get("member_id") is not None and not DashboardSelector.members(workspace).filter(pk=filters["member_id"]).exists():
                raise NotFound("Member not found.")
        now = timezone.now()
        today = now.astimezone(ZoneInfo(workspace.timezone)).date()
        start, end = filters.get("date_from"), filters.get("date_to")
        if (start is None) != (end is None):
            raise ValidationError("Provide both date_from and date_to or omit both.")
        if start is None:
            start = today if workload else today - timedelta(days=DEFAULT_REPORT_DAYS - 1)
            end = today + timedelta(days=DEFAULT_WORKLOAD_DAYS - 1) if workload else today
        max_days = MAX_WORKLOAD_DAYS if workload else MAX_REPORT_DAYS
        if type(start) is not date or type(end) is not date or start < date(1900, 1, 1) or end > date(9998, 12, 31) or end < start or (end - start).days + 1 > max_days:
            raise ValidationError({"date_to": f"Select a valid date range of up to {max_days} days."})
        if filters.get("grouping", "day") not in ("day", "week", "month"):
            raise ValidationError({"grouping": "Unsupported grouping."})
        upcoming_days = filters.get("upcoming_days", DEFAULT_UPCOMING_DAYS)
        if type(upcoming_days) is not int or not 1 <= upcoming_days <= MAX_UPCOMING_DAYS:
            raise ValidationError({"upcoming_days": "Invalid upcoming range."})
        return cls(membership=membership, campaign_id=campaign_id, client_id=client_id, date_from=start, date_to=end, grouping=filters.get("grouping", "day"), upcoming_days=upcoming_days, as_of=now, personal=personal)
