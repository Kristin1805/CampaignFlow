from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from campaignflow.core.apis import PrivateApi
from campaignflow.content.enums import PostingPlanGrouping
from campaignflow.content.pagination import ContentPagination, PostingPlanPagination
from campaignflow.content.posting_plan import PostingPlanGroupingCalculator
from campaignflow.content.services import (
    ContentService, ContentDefinitionService,
    ContentCalendarService, PostingPlanService,
)
from campaignflow.content.serializers import (
    ContentCreateSerializer, ContentUpdateSerializer, ContentOutputSerializer,
    ContentListFilterSerializer, ContentStatusInputSerializer,
    ContentStatusHistoryOutputSerializer, ContentDuplicateInputSerializer,
    ContentDefinitionInputSerializer, ContentPlatformOutputSerializer,
    ContentFormatOutputSerializer, BulkRescheduleOutputSerializer,
    BulkRescheduleInputSerializer, CalendarEventSerializer,
    CalendarConflictsOutputSerializer, ContentRescheduleInputSerializer,
    CalendarFilterSerializer, ContentCalendarOutputSerializer,
    CalendarSummaryOutputSerializer, CalendarUnscheduledFilterSerializer,
    PostingPlanDuplicateSerializer, PostingPlanRowSerializer,
    PostingPlanFilterSerializer, PostingPlanPreferenceSerializer,
    PostingPlanUpdateSerializer, PostingPlanBulkCreateSerializer,
    PostingPlanBulkUpdateSerializer, CalendarUUIDListField,
    CalendarStatusListField,
)


def validate_query_params(*, request, serializer_class):
    serializer = serializer_class()
    data = {}
    errors = {}

    for field_name, values in request.query_params.lists():
        field = serializer.fields.get(field_name)

        if isinstance(field, (CalendarUUIDListField, CalendarStatusListField)):
            data[field_name] = values

        elif len(values) > 1:
            errors[field_name] = "Multiple values are not allowed for this parameter."

        elif values:
            data[field_name] = values[0]

    if errors:
        raise ValidationError(errors)

    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)

    return serializer.validated_data


def get_content_context(*, membership, grouping=PostingPlanGrouping.NONE):
    return {
        "membership": membership,
        "now": timezone.now(),
        "grouping": grouping,
    }


class ContentListApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=ContentListFilterSerializer,
        )

        queryset = ContentService.get_list(
            workspace_id=workspace_id, user=request.user, filters=filters,
        )

        paginator = ContentPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        output = ContentOutputSerializer(page, many=True)

        return paginator.get_paginated_response(output.data)


class CampaignContentApi(PrivateApi):

    def get(self, request, workspace_id, campaign_id, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=ContentListFilterSerializer,
        )

        queryset = ContentService.get_list(
            workspace_id=workspace_id, campaign_id=campaign_id,
            user=request.user, filters=filters,
        )

        paginator = ContentPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        output = ContentOutputSerializer(page, many=True)

        return paginator.get_paginated_response(output.data)

    def post(self, request, workspace_id, campaign_id, *args, **kwargs):
        serializer = ContentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item = ContentService.create(
            workspace_id=workspace_id, campaign_id=campaign_id,
            user=request.user, data=serializer.validated_data,
        )

        return Response(
            ContentOutputSerializer(content_item).data,
            status=status.HTTP_201_CREATED,
        )


class ContentDetailsApi(PrivateApi):

    def get(self, request, workspace_id, content_id, *args, **kwargs):
        content_item = ContentService.get_details(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user,
        )

        return Response(ContentOutputSerializer(content_item).data)

    def patch(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = ContentUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        content_item = ContentService.update(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user, data=serializer.validated_data,
        )

        return Response(ContentOutputSerializer(content_item).data)

    def delete(self, request, workspace_id, content_id, *args, **kwargs):
        ContentService.archive(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user,
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


class ContentStatusApi(PrivateApi):

    def post(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = ContentStatusInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item = ContentService.change_status(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user, new_status=serializer.validated_data["status"],
            comment=serializer.validated_data.get("comment", ""),
        )

        return Response(ContentOutputSerializer(content_item).data)


class ContentStatusHistoryApi(PrivateApi):

    def get(self, request, workspace_id, content_id, *args, **kwargs):
        queryset = ContentService.get_history(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user,
        )

        paginator = ContentPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        output = ContentStatusHistoryOutputSerializer(page, many=True)

        return paginator.get_paginated_response(output.data)


class ContentDuplicateApi(PrivateApi):

    def post(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = ContentDuplicateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item = ContentService.duplicate(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user, title=serializer.validated_data.get("title"),
        )

        return Response(
            ContentOutputSerializer(content_item).data,
            status=status.HTTP_201_CREATED,
        )


class ContentDefinitionListApi(PrivateApi):
    definition_type = None
    output_serializer_class = None

    def get(self, request, workspace_id, *args, **kwargs):
        queryset = ContentDefinitionService.get_list(
            workspace_id=workspace_id, user=request.user,
            definition_type=self.definition_type,
        )

        output = self.output_serializer_class(queryset, many=True)

        return Response(output.data)

    def post(self, request, workspace_id, *args, **kwargs):
        serializer = ContentDefinitionInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        definition = ContentDefinitionService.create(
            workspace_id=workspace_id, user=request.user,
            definition_type=self.definition_type,
            data=serializer.validated_data,
        )

        return Response(
            self.output_serializer_class(definition).data,
            status=status.HTTP_201_CREATED,
        )


class ContentDefinitionDetailsApi(PrivateApi):
    definition_type = None
    output_serializer_class = None

    def patch(self, request, workspace_id, definition_id, *args, **kwargs):
        serializer = ContentDefinitionInputSerializer(
            data=request.data, partial=True,
        )
        serializer.is_valid(raise_exception=True)

        definition = ContentDefinitionService.update(
            workspace_id=workspace_id, user=request.user,
            definition_type=self.definition_type, definition_id=definition_id,
            data=serializer.validated_data,
        )

        return Response(self.output_serializer_class(definition).data)

    def delete(self, request, workspace_id, definition_id, *args, **kwargs):
        ContentDefinitionService.delete(
            workspace_id=workspace_id, user=request.user,
            definition_type=self.definition_type, definition_id=definition_id,
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


class ContentPlatformListApi(ContentDefinitionListApi):
    definition_type = "platform"
    output_serializer_class = ContentPlatformOutputSerializer


class ContentPlatformDetailsApi(ContentDefinitionDetailsApi):
    definition_type = "platform"
    output_serializer_class = ContentPlatformOutputSerializer


class ContentFormatListApi(ContentDefinitionListApi):
    definition_type = "format"
    output_serializer_class = ContentFormatOutputSerializer


class ContentFormatDetailsApi(ContentDefinitionDetailsApi):
    definition_type = "format"
    output_serializer_class = ContentFormatOutputSerializer


class ContentCalendarApi(PrivateApi):

    def get(self, request, workspace_id, campaign_id=None, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=CalendarFilterSerializer,
        )

        result = ContentCalendarService.get_calendar(
            workspace_id=workspace_id, campaign_id=campaign_id,
            user=request.user, filters=filters,
        )

        output = ContentCalendarOutputSerializer(
            result,
            context=get_content_context(membership=result["membership"]),
        )

        return Response(output.data)


class ContentCalendarSummaryApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=CalendarFilterSerializer,
        )

        result = ContentCalendarService.get_summary(
            workspace_id=workspace_id, user=request.user, filters=filters,
        )

        return Response(CalendarSummaryOutputSerializer(result).data)


class ContentCalendarUnscheduledApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = validate_query_params(
            request=request,
            serializer_class=CalendarUnscheduledFilterSerializer,
        )

        queryset, membership = ContentCalendarService.get_unscheduled(
            workspace_id=workspace_id, user=request.user, filters=filters,
        )

        paginator = ContentPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        output = CalendarEventSerializer(
            page, many=True,
            context=get_content_context(membership=membership),
        )

        return paginator.get_paginated_response(output.data)


class ContentCalendarConflictsApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=CalendarFilterSerializer,
        )

        result = ContentCalendarService.get_conflicts(
            workspace_id=workspace_id, user=request.user, filters=filters,
        )

        return Response(CalendarConflictsOutputSerializer(result).data)


class ContentRescheduleApi(PrivateApi):

    def patch(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = ContentRescheduleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item, membership = ContentCalendarService.reschedule(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user,
            publication_at=serializer.validated_data["publication_at"],
        )

        output = CalendarEventSerializer(
            content_item,
            context=get_content_context(membership=membership),
        )

        return Response(output.data, status=status.HTTP_200_OK)


class ContentBulkRescheduleApi(PrivateApi):

    def post(self, request, workspace_id, *args, **kwargs):
        serializer = BulkRescheduleInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = ContentCalendarService.bulk_reschedule(
            workspace_id=workspace_id, user=request.user,
            items=serializer.validated_data["items"],
        )

        output = BulkRescheduleOutputSerializer(
            result,
            context=get_content_context(membership=result["membership"]),
        )

        return Response(output.data, status=status.HTTP_200_OK)


class PostingPlanListApi(PrivateApi):

    def get(self, request, workspace_id, campaign_id=None, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=PostingPlanFilterSerializer,
        )

        queryset, membership = PostingPlanService.get_list(
            workspace_id=workspace_id, campaign_id=campaign_id,
            user=request.user, filters=filters,
        )

        paginator = PostingPlanPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)

        grouping = filters.get("grouping", PostingPlanGrouping.NONE)

        rows = PostingPlanRowSerializer(
            page, many=True,
            context=get_content_context(
                membership=membership, grouping=grouping,
            ),
        ).data

        response = paginator.get_paginated_response(rows)

        response.data.update({
            "workspace_id": str(membership.workspace_id),
            "campaign_id": str(campaign_id) if campaign_id else None,
            "timezone": membership.workspace.timezone,
            "grouping": grouping,
            "groups": PostingPlanGroupingCalculator.group_rows(rows=rows),
        })

        return response


class PostingPlanSummaryApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        filters = validate_query_params(
            request=request, serializer_class=PostingPlanFilterSerializer,
        )

        result = PostingPlanService.get_summary(
            workspace_id=workspace_id, user=request.user, filters=filters,
        )

        return Response(result)


class PostingPlanColumnsApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        result = PostingPlanService.get_columns(
            workspace_id=workspace_id, user=request.user,
        )

        return Response(result)


class PostingPlanPreferencesApi(PrivateApi):

    def get(self, request, workspace_id, *args, **kwargs):
        result = PostingPlanService.get_preferences(
            workspace_id=workspace_id, user=request.user,
        )

        return Response(result)

    def patch(self, request, workspace_id, *args, **kwargs):
        serializer = PostingPlanPreferenceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = PostingPlanService.update_preferences(
            workspace_id=workspace_id, user=request.user,
            data=serializer.validated_data,
        )

        return Response(result)

    def delete(self, request, workspace_id, *args, **kwargs):
        PostingPlanService.reset_preferences(
            workspace_id=workspace_id, user=request.user,
        )

        return Response(status=status.HTTP_204_NO_CONTENT)


class PostingPlanDetailsApi(PrivateApi):

    def patch(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = PostingPlanUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item, membership = PostingPlanService.update(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user, data=serializer.validated_data,
        )

        output = PostingPlanRowSerializer(
            content_item,
            context=get_content_context(membership=membership),
        )

        return Response(output.data)


class PostingPlanBulkCreateApi(PrivateApi):

    def post(self, request, workspace_id, *args, **kwargs):
        serializer = PostingPlanBulkCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = PostingPlanService.bulk_create(
            workspace_id=workspace_id, user=request.user,
            items=serializer.validated_data["items"],
        )

        output = PostingPlanRowSerializer(
            result["items"], many=True,
            context=get_content_context(membership=result["membership"]),
        )

        return Response({
            "workspace_id": result["workspace_id"],
            "created_count": result["created_count"],
            "items": output.data,
        }, status=status.HTTP_201_CREATED)


class PostingPlanBulkUpdateApi(PrivateApi):

    def patch(self, request, workspace_id, *args, **kwargs):
        serializer = PostingPlanBulkUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = PostingPlanService.bulk_update(
            workspace_id=workspace_id, user=request.user,
            items=serializer.validated_data["items"],
        )

        output = PostingPlanRowSerializer(
            result["items"], many=True,
            context=get_content_context(membership=result["membership"]),
        )

        return Response({
            "workspace_id": result["workspace_id"],
            "requested_count": result["requested_count"],
            "processed_count": result["processed_count"],
            "items": output.data,
        })


class PostingPlanDuplicateApi(PrivateApi):

    def post(self, request, workspace_id, content_id, *args, **kwargs):
        serializer = PostingPlanDuplicateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        content_item, membership = PostingPlanService.duplicate(
            workspace_id=workspace_id, content_id=content_id,
            user=request.user, data=serializer.validated_data,
        )

        output = PostingPlanRowSerializer(
            content_item,
            context=get_content_context(membership=membership),
        )

        return Response(output.data, status=status.HTTP_201_CREATED)