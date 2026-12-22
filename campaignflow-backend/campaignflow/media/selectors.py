from django.db.models import F, Q, Prefetch, OuterRef, Subquery, Count
from rest_framework.exceptions import NotFound

from campaignflow.approvals.selectors import ApprovalRequestSelector
from campaignflow.campaigns.models import Campaign
from campaignflow.clients.models import Client
from campaignflow.content.models import ContentItem
from campaignflow.documents.models import Document, DocumentVersion
from campaignflow.organization.models import Workspace
from campaignflow.tasks.models import Task

from .models import (
    MediaAsset, MediaAssetVersion, MediaBlob, MediaCollection,
    MediaCollectionEntry, MediaPostingPlan, MediaPostingPlanSlot,
    CreativeTaskMapping, TaskMediaAttachment,
)


def one(queryset, *, lock=False, message="Resource not found."):
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    obj = queryset.first()
    if obj is None:
        raise NotFound(message)
    return obj


class MediaSelector:
    @staticmethod
    def lock_workspace(workspace_id):
        return one(Workspace.objects.filter(pk=workspace_id), lock=True)

    @staticmethod
    def lock_campaign(workspace_id, campaign_id):
        reference = one(Campaign.objects.filter(pk=campaign_id, workspace_id=workspace_id))
        if reference.client_id:
            one(Client.objects.filter(pk=reference.client_id, workspace_id=workspace_id, is_archived=False), lock=True)
        return one(Campaign.objects.select_related("client").filter(
            pk=campaign_id, workspace_id=workspace_id, client_id=reference.client_id, is_archived=False,
        ), lock=True)

    @staticmethod
    def target(model, *, workspace_id, target_id, lock=False, active=True):
        qs = model.objects.filter(pk=target_id, campaign__workspace_id=workspace_id).filter(
            Q(campaign__client__isnull=True) | Q(campaign__client__workspace_id=workspace_id)
        ).select_related("campaign__client")
        if active:
            qs = qs.filter(campaign__is_archived=False).filter(
                Q(campaign__client__isnull=True) | Q(campaign__client__is_archived=False))
            if any(f.name == "is_archived" for f in model._meta.fields):
                qs = qs.filter(is_archived=False)
        return one(qs, lock=lock)

    @classmethod
    def lock_target(cls, model, *, workspace_id, target_id):
        ref = cls.target(model, workspace_id=workspace_id, target_id=target_id)
        cls.lock_campaign(workspace_id, ref.campaign_id)
        obj = cls.target(model, workspace_id=workspace_id, target_id=target_id, lock=True)
        if obj.campaign_id != ref.campaign_id:
            raise NotFound("Target scope has changed.")
        return obj

    @staticmethod
    def assets(workspace_id, *, include_archived=False):
        qs = MediaAsset.objects.filter(workspace_id=workspace_id).filter(
            Q(campaign__isnull=True, client__isnull=True)
            | Q(campaign__workspace_id=workspace_id, campaign__client__isnull=True, client__isnull=True)
            | Q(campaign__workspace_id=workspace_id, campaign__client_id=F("client_id"), client__workspace_id=workspace_id)
        )
        if not include_archived:
            qs = qs.filter(is_archived=False).filter(Q(campaign__isnull=True) | Q(campaign__is_archived=False)).filter(
                Q(client__isnull=True) | Q(client__is_archived=False))
        return qs.order_by("-created_at", "-id")

    @classmethod
    def assets_with_head(cls, workspace_id, *, include_archived=False):
        return cls.assets(workspace_id, include_archived=include_archived).prefetch_related(Prefetch(
            "versions", queryset=MediaAssetVersion.objects.filter(
                revision=F("asset__latest_revision"), blob__workspace_id=workspace_id,
            ).select_related("blob"), to_attr="head_versions",
        ))

    @classmethod
    def versions(cls, workspace_id, *, include_archived=True):
        return MediaAssetVersion.objects.filter(
            asset__in=cls.assets(workspace_id, include_archived=include_archived).order_by(),
            blob__workspace_id=workspace_id,
        ).select_related("asset", "blob")

    @classmethod
    def version(cls, workspace_id, version_id):
        return one(cls.versions(workspace_id).filter(pk=version_id))

    @classmethod
    def attachable_versions(cls, workspace_id, campaign_id, ids):
        return cls.versions(workspace_id, include_archived=False).filter(pk__in=ids).filter(
            Q(asset__campaign_id=campaign_id) | Q(asset__campaign__isnull=True)
        )

    @staticmethod
    def blob(workspace_id, sha256):
        return MediaBlob.objects.filter(workspace_id=workspace_id, sha256=sha256).first()

    @staticmethod
    def content_collection(workspace_id, content_id, revision):
        return MediaCollection.objects.filter(
            content_item_id=content_id, content_item__campaign__workspace_id=workspace_id,
            target_revision__lte=revision,
        ).order_by("-target_revision").first()

    @staticmethod
    def document_collection(workspace_id, document_id, revision):
        return MediaCollection.objects.filter(
            document_id=document_id, document__campaign__workspace_id=workspace_id,
            document_version__document_id=document_id, target_revision=revision,
        ).first()

    @staticmethod
    def entries(collection):
        if collection is None:
            return MediaCollectionEntry.objects.none()
        return MediaCollectionEntry.objects.filter(collection=collection).select_related(
            "version__blob", "version__asset",
        ).order_by("position", "id")

    @staticmethod
    def document_version(workspace_id, document_id, version_id):
        return one(DocumentVersion.objects.filter(
            document_id=document_id, document__campaign__workspace_id=workspace_id, pk=version_id,
        ))

    @staticmethod
    def document_approval_exists(workspace_id, document_id, revision):
        return ApprovalRequestSelector.get_scoped_queryset(
            workspace_id=workspace_id, include_archived=True,
        ).filter(document_id=document_id, document_version__document_revision=revision).exists()

    @staticmethod
    def approval(workspace_id, request_id):
        return one(ApprovalRequestSelector.get_base_queryset(
            workspace_id=workspace_id, include_archived=True, include_snapshot=True,
        ).filter(pk=request_id))

    @staticmethod
    def task_attachments(workspace_id, task_id, *, include_archived=False):
        qs = TaskMediaAttachment.objects.filter(
            task_id=task_id, task__campaign__workspace_id=workspace_id,
            version__asset__workspace_id=workspace_id, version__blob__workspace_id=workspace_id,
        ).select_related("version__blob", "version__asset")
        if not include_archived:
            qs = qs.filter(is_archived=False)
        return qs.order_by("-created_at", "-id")

    @staticmethod
    def plan_queryset(workspace_id):
        return MediaPostingPlan.objects.filter(campaign__workspace_id=workspace_id).filter(
            Q(client__isnull=True, campaign__client__isnull=True)
            | Q(client_id=F("campaign__client_id"), client__workspace_id=workspace_id),
        ).order_by("name", "id")

    @classmethod
    def plan(cls, workspace_id, plan_id):
        return one(cls.plan_queryset(workspace_id).filter(pk=plan_id))

    @staticmethod
    def slots(plan):
        return MediaPostingPlanSlot.objects.filter(plan=plan).order_by("number", "id")

    @classmethod
    def mapping(cls, workspace_id, task_id):
        return CreativeTaskMapping.objects.filter(
            task_id=task_id, task__campaign__workspace_id=workspace_id,
            plan__in=cls.plan_queryset(workspace_id).order_by(),
            plan__campaign_id=F("task__campaign_id"),
        ).select_related("plan").first()

    @staticmethod
    def content_summaries(workspace_id, campaign_id=None):
        latest = MediaCollection.objects.filter(
            content_item_id=OuterRef("pk"), target_revision__lte=OuterRef("approval_revision"),
        ).order_by("-target_revision")
        qs = ContentItem.objects.filter(campaign__workspace_id=workspace_id, campaign__is_archived=False, is_archived=False).filter(
            Q(campaign__client__isnull=True) | Q(campaign__client__workspace_id=workspace_id, campaign__client__is_archived=False),
        )
        if campaign_id:
            qs = qs.filter(campaign_id=campaign_id)
        qs = qs.annotate(media_collection_id=Subquery(latest.values("pk")[:1]))
        entries = MediaCollectionEntry.objects.filter(collection_id=OuterRef("media_collection_id")).order_by("position")
        counts = MediaCollectionEntry.objects.filter(collection_id=OuterRef("media_collection_id")).order_by().values("collection").annotate(n=Count("pk"))
        return qs.annotate(
            media_count=Subquery(counts.values("n")[:1]),
            primary_version_id=Subquery(entries.values("version_id")[:1]),
            primary_kind=Subquery(entries.values("version__blob__kind")[:1]),
            primary_preview_status=Subquery(entries.values("version__blob__preview_status")[:1]),
        ).values("id", "campaign_id", "title", "publication_at", "approval_revision",
                 "media_count", "primary_version_id", "primary_kind", "primary_preview_status").order_by("publication_at", "id")

    @staticmethod
    def campaign_has_media_history(workspace_id, campaign_id):
        return (
            MediaAsset.objects.filter(workspace_id=workspace_id, campaign_id=campaign_id).exists()
            or MediaPostingPlan.objects.filter(campaign_id=campaign_id, campaign__workspace_id=workspace_id).exists()
            or MediaCollection.objects.filter(Q(content_item__campaign_id=campaign_id, content_item__campaign__workspace_id=workspace_id)
                                              | Q(document__campaign_id=campaign_id, document__campaign__workspace_id=workspace_id)).exists()
            or TaskMediaAttachment.objects.filter(task__campaign_id=campaign_id, task__campaign__workspace_id=workspace_id).exists()
        )
