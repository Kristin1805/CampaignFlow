from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from campaignflow.campaigns.selectors import CampaignSelector
from campaignflow.campaigns.services import CampaignService
from campaignflow.campaigns.permissions import CampaignPermission
from campaignflow.campaigns.pagination import CampaignPagination
from campaignflow.campaigns.serializers import (
    CampaignOutputSerializer, CampaignCreateInputSerializer,
    CampaignUpdateInputSerializer, CampaignListQuerySerializer,
    CampaignStatusInputSerializer,
)


class CampaignBaseApi(PrivateApi):
    @staticmethod
    def get_membership(*, request, workspace_id):
        return CampaignPermission.get_membership(workspace_id=workspace_id, user=request.user)

    @classmethod
    def get_management_membership(cls, *, request, workspace_id):
        membership = cls.get_membership(request=request, workspace_id=workspace_id)
        CampaignPermission.require_management(membership=membership)
        return membership

    @classmethod
    def get_admin_membership(cls, *, request, workspace_id):
        membership = cls.get_membership(request=request, workspace_id=workspace_id)
        CampaignPermission.require_admin(membership=membership)
        return membership

    @staticmethod
    def get_campaign(*, workspace, campaign_id):
        campaign = CampaignSelector.get_by_id(workspace=workspace, campaign_id=campaign_id)

        if campaign is None:
            raise NotFound("Campaign not found.")

        return campaign

    @staticmethod
    def validate_input(*, request, serializer_class, partial=False):
        serializer = serializer_class(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def validate_query(*, request, serializer_class):
        data = {}

        for key, values in request.query_params.lists():
            if len(values) != 1:
                raise ValidationError({key: "Duplicate query parameter."})

            data[key] = values[0]

        serializer = serializer_class(data=data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    @staticmethod
    def serialize_campaign(campaign, *, response_status=status.HTTP_200_OK):
        serializer = CampaignOutputSerializer(instance=campaign)
        return Response(serializer.data, status=response_status)

    def paginate_campaigns(self, *, request, queryset):
        paginator = CampaignPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = CampaignOutputSerializer(instance=page, many=True)
        return paginator.get_paginated_response(serializer.data)


class CampaignListCreateApi(CampaignBaseApi):
    def get(self, request, workspace_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)

        filters = dict(self.validate_query(request=request, serializer_class=CampaignListQuerySerializer))
        filters.pop("page", None)
        filters.pop("page_size", None)

        queryset = CampaignSelector.get_workspace_campaigns(workspace=membership.workspace, **filters)

        return self.paginate_campaigns(request=request, queryset=queryset)

    def post(self, request, workspace_id, *args, **kwargs):
        membership = self.get_management_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CampaignCreateInputSerializer)

        campaign = CampaignService.create_campaign(workspace=membership.workspace, user=request.user, data=data)

        return self.serialize_campaign(campaign, response_status=status.HTTP_201_CREATED)


class CampaignDetailApi(CampaignBaseApi):
    def get(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = self.get_membership(request=request, workspace_id=workspace_id)
        campaign = self.get_campaign(workspace=membership.workspace, campaign_id=campaign_id)

        return self.serialize_campaign(campaign)

    def patch(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = self.get_management_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CampaignUpdateInputSerializer, partial=True)
        campaign = CampaignService.update_campaign(workspace=membership.workspace, campaign_id=campaign_id, user=request.user, data=data)
        return self.serialize_campaign(campaign)

    def delete(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = self.get_admin_membership(request=request, workspace_id=workspace_id)
        CampaignService.archive_campaign(workspace=membership.workspace, campaign_id=campaign_id, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CampaignStatusApi(CampaignBaseApi):
    def patch(self, request, workspace_id, campaign_id, *args, **kwargs):
        membership = self.get_management_membership(request=request, workspace_id=workspace_id)
        data = self.validate_input(request=request, serializer_class=CampaignStatusInputSerializer)
        campaign = CampaignService.change_status(workspace=membership.workspace, campaign_id=campaign_id, user=request.user, new_status=data["status"])
        return self.serialize_campaign(campaign)