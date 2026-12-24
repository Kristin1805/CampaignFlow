from urllib.parse import urlencode

from django.http import HttpResponse
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from campaignflow.core.apis import PrivateApi
from .constants import AUDIT_DEFAULT_PAGE_SIZE
from .enums import AuditAction, AuditSource
from .permissions import AuditPermission
from .resources import RESOURCE_TYPES
from .serializers import AuditListQuerySerializer, AuditFilterSerializer, AuditExportQuerySerializer, AuditEventOutputSerializer
from .services import AuditService


class AuditBaseApi(PrivateApi):
    @staticmethod
    def query(request, serializer_class):
        values={}
        for key,items in request.query_params.lists():
            if len(items)!=1:
                raise ValidationError({key:"Duplicate query parameter."})
            values[key]=items[0]
        serializer=serializer_class(data=values)
        serializer.is_valid(raise_exception=True)
        return dict(serializer.validated_data)

    def finalize_response(self, request,response,*args,**kwargs):
        response=super().finalize_response(request,response,*args,**kwargs)
        response["Cache-Control"]="private, no-store"
        response["X-Content-Type-Options"]="nosniff"
        return response


class AuditEventListApi(AuditBaseApi):
    def get(self, request,workspace_id):
        # Deny unauthorized users before exposing query validation details.
        AuditPermission.require_admin(workspace_id=workspace_id,user=request.user)
        filters=self.query(request,AuditListQuerySerializer)
        cursor=filters.pop("cursor",None)
        page_size=filters.pop("page_size",AUDIT_DEFAULT_PAGE_SIZE)
        rows,next_cursor,effective=AuditService.list(workspace_id=workspace_id,user=request.user,filters=filters,page_size=page_size,cursor=cursor)
        next_url=None
        if next_cursor:
            query={**{key:str(value) for key,value in effective.items()},"page_size":page_size,"cursor":next_cursor}
            next_url=request.build_absolute_uri(request.path+"?"+urlencode(query))
        return Response({"date_from":effective["date_from"],"date_to":effective["date_to"],"next":next_url,"next_cursor":next_cursor,"results":AuditEventOutputSerializer(rows,many=True).data})


class AuditEventDetailApi(AuditBaseApi):
    def get(self,request,workspace_id,event_id):
        event=AuditService.detail(workspace_id=workspace_id,user=request.user,event_id=event_id)
        return Response(AuditEventOutputSerializer(event).data)


class AuditSummaryApi(AuditBaseApi):
    def get(self,request,workspace_id):
        AuditPermission.require_admin(workspace_id=workspace_id,user=request.user)
        return Response(AuditService.summary(workspace_id=workspace_id,user=request.user,filters=self.query(request,AuditFilterSerializer)))


class AuditMetadataApi(AuditBaseApi):
    def get(self,request,workspace_id):
        AuditPermission.require_admin(workspace_id=workspace_id,user=request.user)
        return Response({"resource_types":RESOURCE_TYPES,"actions":[{"value":v,"label":label} for v,label in AuditAction.choices],"sources":[{"value":v,"label":label} for v,label in AuditSource.choices]})


class AuditExportApi(AuditBaseApi):
    def post(self,request,workspace_id):
        AuditPermission.require_admin(workspace_id=workspace_id,user=request.user)
        serializer=AuditExportQuerySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        content,export_id,count=AuditService.export(workspace_id=workspace_id,user=request.user,filters=serializer.validated_data,request_id=getattr(request._request,"audit_request_id",None))
        response=HttpResponse(content,content_type="text/csv; charset=utf-8")
        response["Content-Disposition"]=f'attachment; filename="audit-{export_id}.csv"'
        response["X-Audit-Export-ID"]=str(export_id)
        response["X-Audit-Row-Count"]=str(count)
        return response
