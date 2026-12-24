import csv
import io
import json
from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from django.db import connection, transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied

from .constants import AUDIT_DEFAULT_DAYS, AUDIT_MAX_QUERY_DAYS, AUDIT_MAX_EXPORT_DAYS, AUDIT_MAX_EXPORT_ROWS, AUDIT_DEFAULT_PAGE_SIZE
from .context import audit_context
from .enums import AuditSource
from .pagination import paginate
from .permissions import AuditPermission
from .selectors import AuditSelector
from campaignflow.organization.models import WorkspaceMember
from campaignflow.exports.utils import normalize_export_value

MAX_EXPORT_BYTES = 20 * 1024 * 1024
CSV_FIELDS = ("id", "occurred_at", "workspace_id", "campaign_id", "client_id", "actor_id", "actor_member_id", "actor_role", "source", "request_id", "resource_type", "resource_id", "action", "changed_fields", "before", "after", "schema_version")
FILTER_FIELDS = frozenset({"resource_type", "resource_id", "action", "source", "actor_id", "campaign_id", "client_id", "request_id", "changed_field", "date_from", "date_to"})


def period(*, membership, filters, max_days=AUDIT_MAX_QUERY_DAYS, require_dates=False):
    tz = ZoneInfo(membership.workspace.timezone)
    today = timezone.localdate(timezone=tz)
    start, end = filters.get("date_from"), filters.get("date_to")
    if start is None and end is None and not require_dates:
        end = today
        start = today-timedelta(days=min(AUDIT_DEFAULT_DAYS, max_days)-1)
    if not isinstance(start, date) or isinstance(start, datetime) or not isinstance(end, date) or isinstance(end, datetime):
        raise ValidationError({"date_from": "Provide both calendar dates."})
    if not date(1900,1,1) <= start <= end <= min(today,date(9998,12,31)) or (end-start).days+1 > max_days:
        raise ValidationError({"date_to": f"Choose a valid period of at most {max_days} days, ending today or earlier."})
    return start,end,datetime.combine(start,time.min,tzinfo=tz),datetime.combine(end+timedelta(days=1),time.min,tzinfo=tz)


def filters_and_queryset(*, membership, filters, max_days=AUDIT_MAX_QUERY_DAYS, require_dates=False):
    if set(filters)-FILTER_FIELDS:
        raise ValidationError("Unsupported audit filters.")
    from .serializers import AuditFilterSerializer
    serializer = AuditFilterSerializer(data=filters)
    serializer.is_valid(raise_exception=True)
    filters = dict(serializer.validated_data)
    start,end,period_start,period_end = period(membership=membership, filters=filters, max_days=max_days, require_dates=require_dates)
    effective = {**filters,"date_from":start,"date_to":end}
    queryset = AuditSelector.get_events(workspace_id=membership.workspace_id, filters=filters, period_start=period_start, period_end=period_end)
    return effective,queryset


def csv_value(value, timezone_name):
    if isinstance(value, (dict,list,tuple)):
        value = json.dumps(value,ensure_ascii=False,separators=(",",":"),default=str)
    return normalize_export_value(value, timezone_name=timezone_name)


class AuditService:
    @staticmethod
    def list(*, workspace_id, user, filters, page_size=AUDIT_DEFAULT_PAGE_SIZE, cursor=None):
        from .constants import AUDIT_MAX_PAGE_SIZE
        if not isinstance(page_size,int) or isinstance(page_size,bool) or not 1<=page_size<=AUDIT_MAX_PAGE_SIZE:
            raise ValidationError({"page_size":"Invalid page size."})
        membership = AuditPermission.require_admin(workspace_id=workspace_id,user=user)
        effective,queryset = filters_and_queryset(membership=membership,filters=filters)
        rows,next_cursor = paginate(queryset=queryset,membership=membership,filters=effective,page_size=page_size,cursor=cursor)
        return rows,next_cursor,effective

    @staticmethod
    def detail(*, workspace_id,user,event_id):
        AuditPermission.require_admin(workspace_id=workspace_id,user=user)
        event = AuditSelector.get_event(workspace_id=workspace_id,event_id=event_id)
        if event is None:
            raise NotFound("Audit event not found.")
        return event

    @staticmethod
    def summary(*, workspace_id,user,filters):
        membership = AuditPermission.require_admin(workspace_id=workspace_id,user=user)
        effective,queryset = filters_and_queryset(membership=membership,filters=filters,max_days=AUDIT_MAX_EXPORT_DAYS)
        queryset = queryset.order_by()
        by_action,by_resource,by_source={},{},{}
        for action,resource,source,count in queryset.values_list("action","resource_type","source").annotate(total=Count("pk")).order_by():
            for mapping,key in ((by_action,action),(by_resource,resource),(by_source,source)):
                mapping[key]=mapping.get(key,0)+count
        return {"date_from":effective["date_from"],"date_to":effective["date_to"],"total":sum(by_action.values()),"by_action":by_action,"by_resource_type":by_resource,"by_source":by_source}

    @staticmethod
    @transaction.atomic
    def export(*, workspace_id,user,filters,request_id=None):
        membership = AuditPermission.require_admin(workspace_id=workspace_id,user=user)
        # Recheck the membership while locked, preventing a concurrent role
        # change/removal from racing the bounded export transaction.
        locked = WorkspaceMember.objects.select_for_update(of=("self",)).filter(pk=membership.pk,workspace_id=workspace_id,user_id=user.pk,user__is_active=True,role=WorkspaceMember.Role.ADMIN).first()
        if locked is None:
            raise PermissionDenied("Audit access has been revoked.")
        effective,queryset = filters_and_queryset(membership=membership,filters=filters,max_days=AUDIT_MAX_EXPORT_DAYS,require_dates=True)
        buffer=io.StringIO(newline="")
        writer=csv.writer(buffer)
        writer.writerow(CSV_FIELDS)
        count=0
        for row in queryset.values_list(*CSV_FIELDS)[:AUDIT_MAX_EXPORT_ROWS+1].iterator(chunk_size=500):
            count+=1
            if count>AUDIT_MAX_EXPORT_ROWS:
                raise ValidationError("Export exceeds 10,000 events. Narrow the date range or filters.")
            writer.writerow([csv_value(value,membership.workspace.timezone) for value in row])
            if buffer.tell()>MAX_EXPORT_BYTES:
                raise ValidationError("Audit export exceeds its size limit.")
        content=buffer.getvalue().encode("utf-8-sig")
        if len(content)>MAX_EXPORT_BYTES:
            raise ValidationError("Audit export exceeds its size limit.")
        export_id=uuid4()
        data={"row_count":count,"date_from":effective["date_from"].isoformat(),"date_to":effective["date_to"].isoformat()}
        with audit_context(actor_id=user.pk,request_id=request_id,source=AuditSource.API):
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT cf076_emit(%s::uuid,%s::uuid,%s::uuid,%s,%s,%s,%s::text[],%s::jsonb,%s::jsonb)",
                    [str(workspace_id),None,None,"audit_log",str(export_id),"exported",[], "{}",json.dumps(data)],
                )
        return content,export_id,count
