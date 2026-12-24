from django.db.models import Q
from .models import AuditEvent


class AuditSelector:
    @staticmethod
    def scoped(*, workspace_id):
        return AuditEvent.objects.filter(workspace_id=workspace_id)

    @classmethod
    def get_event(cls, *, workspace_id, event_id):
        return cls.scoped(workspace_id=workspace_id).filter(pk=event_id).first()

    @classmethod
    def get_events(cls, *, workspace_id, filters, period_start, period_end):
        queryset = cls.scoped(workspace_id=workspace_id).filter(occurred_at__gte=period_start, occurred_at__lt=period_end)
        for key in ("resource_type", "resource_id", "action", "source", "actor_id", "campaign_id", "client_id", "request_id"):
            if key in filters:
                queryset = queryset.filter(**{key: filters[key]})
        if "changed_field" in filters:
            queryset = queryset.filter(changed_fields__contains=[filters["changed_field"]])
        return queryset.order_by("-occurred_at", "-id")

    @staticmethod
    def after_cursor(queryset, *, occurred_at, event_id):
        return queryset.filter(Q(occurred_at__lt=occurred_at) | Q(occurred_at=occurred_at, pk__lt=event_id))
