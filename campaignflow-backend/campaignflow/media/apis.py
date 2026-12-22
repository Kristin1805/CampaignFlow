from rest_framework import status
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser
from rest_framework.response import Response
from django.db.models import F
from django.db import transaction
from django.utils.decorators import method_decorator

from campaignflow.core.apis import PrivateApi
from campaignflow.approvals.enums import ApprovalTargetType
from campaignflow.approvals.permissions import ApprovalRequestPermission
from campaignflow.approvals.snapshots import ContentApprovalSnapshotService
from campaignflow.content.models import ContentItem
from campaignflow.content.permissions import ContentPermission
from campaignflow.documents.models import Document
from campaignflow.documents.permissions import DocumentPermission
from campaignflow.tasks.models import Task

from . import serializers as ser
from .pagination import MediaPagination
from .permissions import MediaPermission
from .selectors import MediaSelector as S, one
from .services import (MediaService, ContentMediaService, DocumentMediaService,
                       TaskMediaService, PostingPlanMediaService, MediaDownloadService)


class MediaBaseApi(PrivateApi):
    def membership(self, request, workspace_id):
        return MediaPermission.internal(workspace_id=workspace_id, user=request.user)

    @staticmethod
    def validate(serializer, data):
        instance = serializer(data=data)
        instance.is_valid(raise_exception=True)
        return instance.validated_data

    def query(self, request, serializer=ser.PageQuerySerializer):
        values = {}
        for key, items in request.query_params.lists():
            if len(items) != 1:
                raise ValidationError({key: "Duplicate query parameter."})
            values[key] = items[0]
        data = dict(self.validate(serializer, values))
        data.pop("page", None)
        data.pop("page_size", None)
        return data

    def paginate(self, request, objects, serializer):
        paginator = MediaPagination()
        page = paginator.paginate_queryset(objects, request, view=self)
        return paginator.get_paginated_response(serializer(page, many=True).data)

    def upload_data(self, request, *, field, metadata):
        data = {}
        for key, values in request.data.lists():
            if key == field:
                continue
            if len(values) != 1:
                raise ValidationError({key: "Duplicate field."})
            data[key] = values[0]
        files = request.FILES.getlist(field)
        if len(request.data.getlist(field)) != len(files):
            raise ValidationError({field: "Only uploaded files are accepted."})
        return files, self.validate(metadata, data)

    @staticmethod
    def collection_response(collection, **metadata):
        return Response({
            **metadata,
            "collection_id": str(collection.pk) if collection else None,
            "entries": ser.MediaEntryOutputSerializer(S.entries(collection), many=True).data,
        })


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class AssetListCreateApi(MediaBaseApi):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, workspace_id):
        self.membership(request, workspace_id)
        filters = self.query(request, ser.AssetQuerySerializer)
        qs = S.assets_with_head(workspace_id, include_archived=filters["include_archived"])
        if filters.get("campaign_id"):
            qs = qs.filter(campaign_id=filters["campaign_id"])
        if filters.get("search"):
            qs = qs.filter(name__icontains=filters["search"])
        if filters.get("kind"):
            qs = qs.filter(versions__revision=F("latest_revision"), versions__blob__kind=filters["kind"])
        return self.paginate(request, qs, ser.MediaAssetOutputSerializer)

    def post(self, request, workspace_id):
        self.membership(request, workspace_id)
        files, data = self.upload_data(request, field="files", metadata=ser.UploadMetadataSerializer)
        versions, _ = MediaService.upload(workspace_id=workspace_id, user=request.user, files=files, **data)
        return Response(ser.MediaVersionOutputSerializer(versions, many=True).data, status=status.HTTP_201_CREATED)


class AssetDetailApi(MediaBaseApi):
    def get(self, request, workspace_id, asset_id):
        self.membership(request, workspace_id)
        asset = one(S.assets_with_head(workspace_id, include_archived=True).filter(pk=asset_id))
        return Response(ser.MediaAssetOutputSerializer(asset).data)

    def patch(self, request, workspace_id, asset_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.ArchiveSerializer, request.data)
        MediaService.set_archived(workspace_id=workspace_id, user=request.user, asset_id=asset_id, **data)
        return self.get(request, workspace_id, asset_id)


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class AssetVersionListCreateApi(MediaBaseApi):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request, workspace_id, asset_id):
        self.membership(request, workspace_id)
        self.query(request)
        one(S.assets(workspace_id, include_archived=True).filter(pk=asset_id))
        versions = S.versions(workspace_id).filter(asset_id=asset_id).order_by("-revision")
        return self.paginate(request, versions, ser.MediaVersionOutputSerializer)

    def post(self, request, workspace_id, asset_id):
        self.membership(request, workspace_id)
        files, data = self.upload_data(request, field="file", metadata=ser.ReplaceVersionSerializer)
        if len(files) != 1:
            raise ValidationError({"file": "Exactly one file is required."})
        version = MediaService.replace_asset(workspace_id=workspace_id, user=request.user,
                                             asset_id=asset_id, file=files[0], **data)
        return Response(ser.MediaVersionOutputSerializer(version).data, status=status.HTTP_201_CREATED)


class MediaVersionDownloadApi(MediaBaseApi):
    def get(self, request, workspace_id, version_id, mode):
        return MediaDownloadService.internal(workspace_id=workspace_id, user=request.user, version_id=version_id, mode=mode)


class SubmittedMediaDownloadApi(MediaBaseApi):
    def get(self, request, workspace_id, request_id, version_id, mode):
        return MediaDownloadService.submitted(workspace_id=workspace_id, user=request.user, request_id=request_id, version_id=version_id, mode=mode)


class SubmittedMediaListApi(MediaBaseApi):
    def get(self, request, workspace_id, request_id):
        member = MediaPermission.get_membership(workspace_id=workspace_id, user=request.user)
        approval = S.approval(workspace_id, request_id)
        ApprovalRequestPermission.require_view_submitted_material(membership=member, approval_request=approval, user=request.user)
        if approval.target_type == ApprovalTargetType.CONTENT:
            snapshot = ContentApprovalSnapshotService.validate_request_snapshot(approval_request=approval)
            return Response({"entries": snapshot.get("media", [])})
        if approval.target_type == ApprovalTargetType.DOCUMENT:
            MediaPermission.require_internal_member(membership=member, workspace_id=workspace_id, user=request.user)
            version = S.document_version(workspace_id, approval.document_id, approval.document_version_id)
            collection = S.document_collection(workspace_id, approval.document_id, version.document_revision)
            return self.collection_response(collection, document_version_id=str(version.pk))
        raise PermissionDenied("Unsupported approval target.")


class ContentMediaApi(MediaBaseApi):
    def get(self, request, workspace_id, content_id):
        member = self.membership(request, workspace_id)
        ContentPermission.require_view(membership=member)
        content = S.target(ContentItem, workspace_id=workspace_id, target_id=content_id, active=False)
        collection = S.content_collection(workspace_id, content_id, content.approval_revision)
        return self.collection_response(collection, approval_revision=content.approval_revision)

    def put(self, request, workspace_id, content_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.ReplaceContentMediaSerializer, request.data)
        content, collection = ContentMediaService.replace(workspace_id=workspace_id, user=request.user,
                                                           content_id=content_id, **data)
        return self.collection_response(collection, approval_revision=content.approval_revision, status=content.status)


class ContentMediaSummariesApi(MediaBaseApi):
    def get(self, request, workspace_id):
        member = self.membership(request, workspace_id)
        ContentPermission.require_view(membership=member)
        data = self.query(request, ser.CampaignQuerySerializer)
        return self.paginate(request, S.content_summaries(workspace_id, **data), ser.ContentMediaSummaryOutputSerializer)


class DocumentMediaApi(MediaBaseApi):
    def get(self, request, workspace_id, document_id, version_id):
        member = self.membership(request, workspace_id)
        document = S.target(Document, workspace_id=workspace_id, target_id=document_id, active=False)
        DocumentPermission.require_view(membership=member, document=document)
        version = S.document_version(workspace_id, document_id, version_id)
        collection = S.document_collection(workspace_id, document_id, version.document_revision)
        return self.collection_response(collection, document_version_id=str(version.pk), document_revision=version.document_revision)

    def put(self, request, workspace_id, document_id, version_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.MediaEntriesSerializer, request.data)
        document, version, collection = DocumentMediaService.attach(
            workspace_id=workspace_id, user=request.user, document_id=document_id,
            version_id=version_id, **data,
        )
        return self.collection_response(collection, document_version_id=str(version.pk),
                                        document_revision=version.document_revision,
                                        version_number=version.version_number)


class TaskMediaListCreateApi(MediaBaseApi):
    def get(self, request, workspace_id, task_id):
        self.membership(request, workspace_id)
        self.query(request)
        S.target(Task, workspace_id=workspace_id, target_id=task_id, active=False)
        return self.paginate(request, S.task_attachments(workspace_id, task_id), ser.TaskMediaOutputSerializer)

    def post(self, request, workspace_id, task_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.AttachTaskMediaSerializer, request.data)
        attachment = TaskMediaService.attach(workspace_id=workspace_id, user=request.user, task_id=task_id, **data)
        return Response(ser.TaskMediaOutputSerializer(attachment).data, status=status.HTTP_201_CREATED)


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class TaskMediaUploadApi(MediaBaseApi):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, workspace_id, task_id):
        self.membership(request, workspace_id)
        files, data = self.upload_data(request, field="files", metadata=ser.UploadMetadataSerializer)
        _, attachments = MediaService.upload(workspace_id=workspace_id, user=request.user, files=files, task_id=task_id, **data)
        return Response(ser.TaskMediaOutputSerializer(attachments, many=True).data, status=status.HTTP_201_CREATED)


class TaskMediaDetailApi(MediaBaseApi):
    def delete(self, request, workspace_id, task_id, attachment_id):
        TaskMediaService.archive(workspace_id=workspace_id, user=request.user, task_id=task_id, attachment_id=attachment_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TaskMediaRetryApi(MediaBaseApi):
    def post(self, request, workspace_id, task_id, attachment_id):
        attachment = TaskMediaService.retry_mapping(workspace_id=workspace_id, user=request.user, task_id=task_id, attachment_id=attachment_id)
        return Response(ser.TaskMediaOutputSerializer(attachment).data)


class PlanListCreateApi(MediaBaseApi):
    def get(self, request, workspace_id):
        self.membership(request, workspace_id)
        data = self.query(request, ser.CampaignQuerySerializer)
        qs = S.plan_queryset(workspace_id)
        if data.get("campaign_id"):
            qs = qs.filter(campaign_id=data["campaign_id"])
        return self.paginate(request, qs, ser.PlanOutputSerializer)

    def post(self, request, workspace_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.PlanCreateSerializer, request.data)
        plan = PostingPlanMediaService.create(workspace_id=workspace_id, user=request.user, **data)
        return Response(ser.PlanOutputSerializer(plan).data, status=status.HTTP_201_CREATED)


class PlanSlotsApi(MediaBaseApi):
    def get(self, request, workspace_id, plan_id):
        self.membership(request, workspace_id)
        self.query(request)
        return self.paginate(request, S.slots(S.plan(workspace_id, plan_id)), ser.SlotOutputSerializer)

    def post(self, request, workspace_id, plan_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.SlotCreateSerializer, request.data)
        slot = PostingPlanMediaService.set_slot(workspace_id=workspace_id, user=request.user, plan_id=plan_id, **data)
        return Response(ser.SlotOutputSerializer(slot).data, status=status.HTTP_201_CREATED)


class TaskMappingApi(MediaBaseApi):
    def get(self, request, workspace_id, task_id):
        self.membership(request, workspace_id)
        S.target(Task, workspace_id=workspace_id, target_id=task_id)
        mapping = S.mapping(workspace_id, task_id)
        return Response(ser.MappingOutputSerializer(mapping).data if mapping else None)

    def put(self, request, workspace_id, task_id):
        self.membership(request, workspace_id)
        data = self.validate(ser.TaskMappingSerializer, request.data)
        mapping = PostingPlanMediaService.bind_task(workspace_id=workspace_id, user=request.user, task_id=task_id, **data)
        return Response(ser.MappingOutputSerializer(mapping).data)
