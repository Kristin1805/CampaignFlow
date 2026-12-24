from datetime import date, timedelta
from uuid import UUID, uuid5, NAMESPACE_URL
from zoneinfo import ZoneInfo
import structlog
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from campaignflow.organization.models import Workspace, WorkspaceMember
from campaignflow.content.models import ContentPlatform
from campaignflow.dashboard.selectors import DashboardSelector as DS
from .constants import *
from .enums import ReportAudience, ReportFrequency, ReportFormat, PeriodMode, AttemptStatus, ReportType
from .exceptions import Conflict
from .models import ReportTemplate, ReportSchedule, ReportScheduleRecipient, ReportRun, ReportRecipient, ReportAttempt, ReportSnapshot
from .selectors import ReportSelector as S
from .utils import fingerprint, json_safe, next_slot, report_period, color

logger = structlog.get_logger(__name__)


def one(queryset, **filters):
    result = queryset.filter(**filters).first()
    if result is None:
        raise NotFound("Report resource not found.")
    return result


def lock_workspace(workspace_id):
    return one(Workspace.objects.select_for_update(of=("self",)), pk=workspace_id)


def manager(workspace, user):
    member = S.manager(workspace.pk, user.pk)
    if member is None:
        raise PermissionDenied("Report management access required.")
    return member


def locked_template(workspace, template_id):
    return one(S.templates(workspace.pk).select_for_update(of=("self",)), pk=template_id)


def locked_run(workspace, run_id):
    return one(S.runs(workspace.pk).select_for_update(of=("self",)), pk=run_id)


def validate_scope(workspace, template):
    if not S.valid_scope(workspace, template.client_id, template.campaign_id):
        raise ValidationError("Report scope is archived or no longer available.")


def validate_config(workspace, report_type, audience, client_id, campaign_id, config):
    from .serializers import TemplateOptionsSerializer
    serializer = TemplateOptionsSerializer(data=config)
    serializer.is_valid(raise_exception=True)
    config = {"sections": list(DEFAULT_SECTIONS[report_type]), "grouping": "month", "performance_grain": "campaign", "platform_id": None, "member_id": None, "brand_name": workspace.name, "primary_color": "#243B53", "logo_version_id": None, **serializer.validated_data}
    sections = config["sections"]
    if len(set(sections)) != len(sections):
        raise ValidationError({"sections": "Duplicate report sections."})
    if audience == ReportAudience.CLIENT and (report_type not in CLIENT_TYPES or not client_id or set(sections) - CLIENT_SECTIONS or config["member_id"]):
        raise ValidationError("Client reports only support client-safe aggregate sections.")
    if config["platform_id"]:
        if not ({"content", "performance"} & set(sections)) or ("performance" in sections and config["performance_grain"] != "platform"):
            raise ValidationError({"platform_id": "Platform filtering requires content or platform-grain performance."})
        if not ContentPlatform.objects.filter(workspace_id=workspace.pk, pk=config["platform_id"]).exists():
            raise ValidationError({"platform_id": "Platform unavailable."})
    if config["member_id"]:
        if not {"team", "tasks", "content", "documents"} & set(sections) or not DS.members(workspace).filter(pk=config["member_id"]).exists():
            raise ValidationError({"member_id": "Member filter unavailable for these sections."})
    if config["logo_version_id"] and S.logo(workspace.pk, config["logo_version_id"], client_id, campaign_id) is None:
        raise ValidationError({"logo_version_id": "Logo is unavailable in this scope."})
    config["primary_color"] = color(config["primary_color"])
    return json_safe(config)


def recipients(workspace, source, ids):
    if len(ids) > MAX_RECIPIENTS or len(set(ids)) != len(ids):
        raise ValidationError({"recipient_ids": "Invalid recipient list."})
    members = list(S.eligible_recipients(workspace.pk, source.audience, source.client_id).filter(pk__in=ids))
    if len(members) != len(ids):
        raise ValidationError({"recipient_ids": "One or more recipients are not eligible."})
    return members


def validate_period(workspace, config, start, end):
    today = timezone.localdate(timezone=ZoneInfo(workspace.timezone))
    limit = MAX_TEAM_DAYS if "team" in config["sections"] else MAX_REPORT_DAYS
    if not isinstance(start, date) or not isinstance(end, date) or not date(1900,1,1) <= start <= end <= today or (end-start).days+1 > limit:
        raise ValidationError({"date_to": f"Use a past/current period of at most {limit} days."})


def emit_report_events(run, member_ids=None):
    from campaignflow.notifications.models import NotificationEvent
    from campaignflow.notifications.enums import EventType, ResourceType, Audience
    ready = run.status == ReportStatus.READY
    event_type = EventType.REPORT_READY if ready else EventType.REPORT_FAILED
    members = S.delivery_members(run)
    if member_ids is not None:
        members = members.filter(pk__in=member_ids)
    NotificationEvent.objects.bulk_create([
        NotificationEvent(workspace_id=run.workspace_id, event_type=event_type, resource_type=ResourceType.REPORT, resource_id=run.pk, audience=Audience.CLIENT_ALLOWED if member.role == "guest" else Audience.INTERNAL, recipient_hint=member.pk, dedupe_key=fingerprint(["cf075", run.pk, member.pk, event_type, 0 if ready else run.manual_retries]))
        for member in members
    ], ignore_conflicts=True)


class ReportTemplateService:
    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        from .serializers import TemplateCreateSerializer
        serializer = TemplateCreateSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        if S.templates(workspace.pk).count() >= MAX_TEMPLATES:
            raise Conflict("Template limit reached.")
        campaign_id, client_id = data.get("campaign_id"), data.get("client_id")
        if campaign_id:
            campaign = one(DS.campaigns(workspace), pk=campaign_id)
            if "client_id" in data and client_id != campaign.client_id:
                raise ValidationError({"client_id": "Campaign belongs to another client."})
            client_id = campaign.client_id
        typ, audience = data["report_type"], data["audience"]
        if typ == ReportType.CAMPAIGN and not campaign_id or typ == ReportType.CLIENT and not client_id or typ == ReportType.WORKSPACE and (campaign_id or client_id):
            raise ValidationError("Invalid scope for report type.")
        if not S.valid_scope(workspace, client_id, campaign_id):
            raise NotFound("Report scope not found.")
        config = validate_config(workspace, typ, audience, client_id, campaign_id, data.get("config", {}))
        return ReportTemplate.objects.create(workspace=workspace, created_by=user, name=data["name"], report_type=typ, audience=audience, client_id=client_id, campaign_id=campaign_id, config=config)

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, template_id, data):
        from .serializers import TemplateUpdateSerializer
        serializer = TemplateUpdateSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        template = locked_template(workspace, template_id)
        if data.get("is_active", template.is_active):
            validate_scope(workspace, template)
        if "config" in data:
            data["config"] = validate_config(workspace, template.report_type, template.audience, template.client_id, template.campaign_id, {**template.config, **data["config"]})
        changed = []
        for field, value in data.items():
            if getattr(template, field) != value:
                setattr(template, field, value)
                changed.append(field)
        if changed:
            template.revision += 1
            template.save(update_fields=[*changed, "revision", "updated_at"])
        if not template.is_active:
            ReportSchedule.objects.filter(template=template, is_active=True).update(is_active=False, next_run_at=None, last_error="template_inactive", updated_at=timezone.now())
        return template


class ReportRunService:
    @classmethod
    def create_locked(cls, *, workspace, user, template, start, end, format, request_id, recipient_ids, schedule=None, slot=None):
        request_hash = fingerprint({"template": template.pk, "requester": user.pk, "start": start, "end": end, "format": format, "recipients": sorted(str(v) for v in recipient_ids), "schedule": schedule.pk if schedule else None, "slot": slot})
        old = S.runs(workspace.pk).filter(request_id=request_id).first()
        if old is not None:
            if old.request_hash != request_hash:
                raise Conflict("Request ID was already used with different parameters.")
            return old, False
        if not template.is_active:
            raise Conflict("Report template is inactive.")
        validate_scope(workspace, template)
        validate_period(workspace, template.config, start, end)
        if format not in ReportFormat.values:
            raise ValidationError({"format": "Invalid report format."})
        if S.runs(workspace.pk).filter(status__in=ACTIVE).count() >= MAX_ACTIVE_RUNS:
            raise Conflict("Workspace report queue is full.")
        members = recipients(workspace, template, recipient_ids)
        run = ReportRun.objects.create(workspace=workspace, requested_by=user, template=template, template_revision=template.revision, schedule=schedule, scheduled_for=slot, client_id=template.client_id, campaign_id=template.campaign_id, report_type=template.report_type, audience=template.audience, name=template.name, config=template.config, date_from=start, date_to=end, format=format, request_id=request_id, request_hash=request_hash)
        ReportRecipient.objects.bulk_create([ReportRecipient(run=run, member=m, granted_as_guest=m.role=="guest") for m in members])
        return run, True

    @classmethod
    @transaction.atomic
    def enqueue(cls, *, workspace_id, user, data):
        from .serializers import GenerateInputSerializer
        serializer = GenerateInputSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        template = locked_template(workspace, data["template_id"])
        return cls.create_locked(workspace=workspace, user=user, template=template, start=data["date_from"], end=data["date_to"], format=data["format"], request_id=data["request_id"], recipient_ids=data["recipient_ids"])

    @classmethod
    @transaction.atomic
    def cancel(cls, *, workspace_id, user, run_id):
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        run = locked_run(workspace, run_id)
        if run.status == ReportStatus.CANCELLED:
            return run
        if run.status not in ACTIVE:
            raise Conflict("Only pending reports can be cancelled.")
        now = timezone.now()
        if run.claim_id:
            ReportAttempt.objects.filter(run=run, claim_id=run.claim_id, status=AttemptStatus.RUNNING).update(status=AttemptStatus.CANCELLED, finished_at=now)
        run.status, run.finished_at, run.claim_id, run.lease_until = ReportStatus.CANCELLED, now, None, None
        run.save(update_fields=["status", "finished_at", "claim_id", "lease_until", "updated_at"])
        return run

    @classmethod
    @transaction.atomic
    def retry(cls, *, workspace_id, user, run_id):
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        run = locked_run(workspace, run_id)
        if run.status == ReportStatus.QUEUED:
            return run
        if run.status != ReportStatus.FAILED or run.manual_retries >= MAX_MANUAL_RETRIES:
            raise Conflict("Report cannot be retried.")
        if S.manager(workspace.pk, run.requested_by_id) is None:
            raise PermissionDenied("Original requester no longer has report access. Create a new request.")
        validate_scope(workspace, run)
        if S.runs(workspace.pk).filter(status__in=ACTIVE).count() >= MAX_ACTIVE_RUNS:
            raise Conflict("Workspace report queue is full.")
        run.status, run.finished_at, run.available_at, run.error_code = ReportStatus.QUEUED, None, timezone.now(), ""
        run.manual_retries += 1
        run.cycle_attempts = 0
        run.progress = 45 if ReportSnapshot.objects.filter(run=run).exists() else 0
        run.save(update_fields=["status", "finished_at", "available_at", "error_code", "manual_retries", "cycle_attempts", "progress", "updated_at"])
        return run

    @classmethod
    @transaction.atomic
    def replace_recipients(cls, *, workspace_id, user, run_id, recipient_ids):
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        run = locked_run(workspace, run_id)
        if run.status not in (ReportStatus.QUEUED, ReportStatus.READY, ReportStatus.EXPIRED):
            raise Conflict("Recipients cannot be changed in this state.")
        validate_scope(workspace, run)
        members = recipients(workspace, run, recipient_ids)
        if any(m.role == "guest" for m in members) and run.status != ReportStatus.QUEUED and not S.client_safe_runs(workspace.pk).filter(pk=run.pk).exists():
            raise ValidationError("Historical report is no longer safe to share with clients.")
        old = set(run.recipients.values_list("member_id", flat=True))
        run.recipients.all().delete()
        ReportRecipient.objects.bulk_create([ReportRecipient(run=run, member=m, granted_as_guest=m.role=="guest") for m in members])
        if run.status == ReportStatus.READY:
            emit_report_events(run, set(recipient_ids)-old)
        return run


class ReportScheduleService:
    @staticmethod
    def timing(schedule, template, now):
        if schedule.local_time.tzinfo is not None:
            raise ValidationError({"local_time": "Use a local clock time without offset."})
        if schedule.period_mode == PeriodMode.PREVIOUS_PERIOD:
            schedule.rolling_days = None
        elif schedule.rolling_days is None:
            raise ValidationError({"rolling_days": "Required for rolling periods."})
        if "team" in template.config["sections"] and schedule.rolling_days and schedule.rolling_days > MAX_TEAM_DAYS:
            raise ValidationError({"rolling_days": "Team reports support at most 90 days."})
        schedule.next_run_at = next_slot(after=now, timezone_name=schedule.timezone_name, frequency=schedule.frequency, local_time=schedule.local_time, weekday=schedule.weekday, month_day=schedule.month_day) if schedule.is_active else None
        schedule.last_error = ""

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        from .serializers import ScheduleCreateSerializer
        serializer = ScheduleCreateSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        template = locked_template(workspace, data.pop("template_id"))
        validate_scope(workspace, template)
        if not template.is_active or S.schedules(workspace.pk).count() >= MAX_SCHEDULES:
            raise Conflict("Template inactive or schedule limit reached.")
        members = recipients(workspace, template, data.pop("recipient_ids"))
        schedule = ReportSchedule(template=template, created_by=user, timezone_name=workspace.timezone, **data)
        cls.timing(schedule, template, timezone.now())
        schedule.save(force_insert=True)
        ReportScheduleRecipient.objects.bulk_create([ReportScheduleRecipient(schedule=schedule, member=m, granted_as_guest=m.role=="guest") for m in members])
        return schedule

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, schedule_id, data):
        from .serializers import ScheduleFieldsSerializer
        serializer = ScheduleFieldsSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        workspace = lock_workspace(workspace_id)
        manager(workspace, user)
        reference = one(S.schedules(workspace.pk), pk=schedule_id)
        template = locked_template(workspace, reference.template_id)
        schedule = one(S.schedules(workspace.pk).select_for_update(of=("self",)), pk=schedule_id)
        ids = data.pop("recipient_ids", None)
        for key, value in data.items():
            setattr(schedule, key, value)
        if schedule.is_active:
            validate_scope(workspace, template)
            if not template.is_active or S.manager(workspace.pk, schedule.created_by_id) is None:
                raise Conflict("Inactive template or schedule owner. Create a new schedule.")
        cls.timing(schedule, template, timezone.now())
        schedule.save()
        if ids is not None:
            members = recipients(workspace, template, ids)
            schedule.recipients.all().delete()
            ReportScheduleRecipient.objects.bulk_create([ReportScheduleRecipient(schedule=schedule, member=m, granted_as_guest=m.role=="guest") for m in members])
        return schedule

    @classmethod
    @transaction.atomic
    def process_slot(cls, workspace_id, schedule_id):
        workspace = lock_workspace(workspace_id)
        reference = one(S.schedules(workspace.pk), pk=schedule_id)
        template = locked_template(workspace, reference.template_id)
        schedule = one(S.schedules(workspace.pk).select_for_update(of=("self",)), pk=schedule_id)
        now = timezone.now()
        if not schedule.is_active or schedule.next_run_at > now:
            return False
        owner = S.manager(workspace.pk, schedule.created_by_id)
        if not owner or not template.is_active or not S.valid_scope(workspace, template.client_id, template.campaign_id):
            schedule.is_active, schedule.next_run_at, schedule.last_error = False, None, "scope_or_owner_inactive"
        else:
            slot = schedule.next_run_at
            if slot < now - timedelta(days=MAX_SCHEDULE_CATCHUP_DAYS):
                schedule.last_error = "old_slots_skipped"
                slot = now
            else:
                start, end = report_period(slot=slot, timezone_name=schedule.timezone_name, frequency=schedule.frequency, period_mode=schedule.period_mode, rolling_days=schedule.rolling_days)
                eligible = S.eligible_recipients(workspace.pk, template.audience, template.client_id)
                ids = list(eligible.filter(pk__in=schedule.recipients.filter(granted_as_guest=False).values("member_id")).exclude(role="guest").values_list("pk", flat=True))
                ids += list(eligible.filter(pk__in=schedule.recipients.filter(granted_as_guest=True).values("member_id"), role="guest").values_list("pk", flat=True))
                try:
                    cls_result = ReportRunService.create_locked(workspace=workspace, user=owner.user, template=template, start=start, end=end, format=schedule.format, request_id=uuid5(NAMESPACE_URL, f"cf075:{schedule.pk}:{slot.isoformat()}"), recipient_ids=ids, schedule=schedule, slot=slot)
                except ValidationError:
                    schedule.is_active, schedule.next_run_at, schedule.last_error = False, None, "invalid_configuration"
                    schedule.save(update_fields=["is_active", "next_run_at", "last_error", "updated_at"])
                    return False
                schedule.last_run_at = slot
                schedule.last_error = ""
            schedule.next_run_at = next_slot(after=slot, timezone_name=schedule.timezone_name, frequency=schedule.frequency, local_time=schedule.local_time, weekday=schedule.weekday, month_day=schedule.month_day)
        schedule.save(update_fields=["is_active", "next_run_at", "last_run_at", "last_error", "updated_at"])
        return True

    @classmethod
    def process_due(cls):
        candidates = list(ReportSchedule.objects.filter(is_active=True, next_run_at__lte=timezone.now()).order_by("next_run_at", "id").values_list("template__workspace_id", "pk")[:SCHEDULE_BATCH])
        count = 0
        for ws, pk in candidates:
            try:
                count += int(cls.process_slot(ws, pk))
            except Conflict:
                continue
            except Exception:
                logger.exception("report_schedule_processing_failed", schedule_id=str(pk))
        return count
