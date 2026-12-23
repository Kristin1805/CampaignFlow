from django.db.models import Q, F, Case, When, Value, BooleanField
from rest_framework.exceptions import NotFound

from campaignflow.campaigns.models import Campaign
from campaignflow.content.models import ContentItem

from .models import UTMTemplate, UTMLink, UTMLinkVersion, UTMBatchReceipt


def one(queryset, *, lock=False, message="UTM resource not found."):
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    value = queryset.first()
    if value is None:
        raise NotFound(message)
    return value


class UTMSelector:
    @staticmethod
    def campaigns(workspace, *, active=True):
        qs = Campaign.objects.filter(workspace_id=workspace.pk).filter(Q(client__isnull=True) | Q(client__workspace_id=workspace.pk))
        if active:
            qs = qs.filter(is_archived=False).filter(Q(client__isnull=True) | Q(client__is_archived=False))
        return qs.select_related("client")

    @classmethod
    def targets(cls, workspace, *, active=True):
        qs = ContentItem.objects.filter(campaign__in=cls.campaigns(workspace, active=active).order_by(), platform__workspace_id=workspace.pk, content_format__workspace_id=workspace.pk)
        if active:
            qs = qs.filter(is_archived=False)
        return qs.select_related("campaign__client", "platform", "content_format")

    @staticmethod
    def templates(workspace):
        return UTMTemplate.objects.filter(workspace_id=workspace.pk)

    @classmethod
    def template(cls, workspace, template_id, *, active=False, lock=False):
        qs = cls.templates(workspace).filter(pk=template_id)
        if active:
            qs = qs.filter(is_archived=False)
        return one(qs, lock=lock, message="UTM template not found.")

    @classmethod
    def links(cls, workspace):
        return UTMLink.objects.filter(workspace_id=workspace.pk, campaign__workspace_id=workspace.pk).filter(
            Q(client__isnull=True, campaign__client__isnull=True) | Q(client__workspace_id=workspace.pk, campaign__client_id=F("client_id")),
        ).filter(Q(content_item__isnull=True) | Q(content_item__campaign_id=F("campaign_id"), content_item__platform__workspace_id=workspace.pk, content_item__content_format__workspace_id=workspace.pk)).filter(
            Q(template__isnull=True) | Q(template__workspace_id=workspace.pk)
        )

    @classmethod
    def annotated_links(cls, workspace):
        return cls.links(workspace).annotate(
            matches_content=Case(When(is_archived=False, content_item__isnull=False, content_item__destination_url=F("destination_url"), content_item__utm_url=F("tracking_url"), then=Value(True)), default=Value(False), output_field=BooleanField()),
            source_archived=Case(When(Q(campaign__is_archived=True) | Q(client__is_archived=True) | Q(content_item__is_archived=True), then=Value(True)), default=Value(False), output_field=BooleanField()),
        )

    @classmethod
    def link(cls, workspace, link_id, *, lock=False):
        return one(cls.links(workspace).filter(pk=link_id), lock=lock, message="UTM link not found.")

    @classmethod
    def link_for_output(cls, workspace, link_id):
        return one(cls.annotated_links(workspace).filter(pk=link_id), message="UTM link not found.")

    @classmethod
    def versions(cls, workspace, *, link_id=None):
        qs = UTMLinkVersion.objects.filter(link_id__in=cls.links(workspace).order_by().values("pk"))
        if link_id is not None:
            qs = qs.filter(link_id=link_id)
        return qs

    @staticmethod
    def receipt(workspace, user, request_key):
        return UTMBatchReceipt.objects.filter(workspace_id=workspace.pk, requested_by=user, request_key=request_key).first()

    @staticmethod
    def campaign_has_history(workspace_id, campaign_id):
        return UTMLink.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()

    @classmethod
    def list_links(cls, workspace, filters):
        qs = cls.annotated_links(workspace).filter(is_archived=filters.get("is_archived", False))
        for key in ("campaign_id", "client_id", "content_item_id", "template_id"):
            if key in filters:
                qs = qs.filter(**{key: filters[key]})
        if "matches_content" in filters:
            qs = qs.filter(matches_content=filters["matches_content"])
        if "target_type" in filters:
            qs = qs.filter(content_item__isnull=filters["target_type"] == "campaign")
        if filters.get("search"):
            value = filters["search"]
            qs = qs.filter(Q(name__icontains=value) | Q(destination_url__icontains=value) | Q(campaign__name__icontains=value) | Q(parameters__utm_source__icontains=value))
        return qs.order_by(filters.get("ordering", "-updated_at"), "id")

    @classmethod
    def list_templates(cls, workspace, filters):
        qs = cls.templates(workspace).filter(is_archived=filters.get("is_archived", False))
        if filters.get("search"):
            qs = qs.filter(Q(name__icontains=filters["search"]) | Q(description__icontains=filters["search"]))
        return qs.order_by(filters.get("ordering", "name"), "id")
