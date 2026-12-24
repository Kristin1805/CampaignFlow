from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from .authentication import CampaignFlowSessionAuthentication
from campaignflow.security.policies import (
    PUBLIC_ENDPOINTS, require_active_user, require_workspace_member,
    unscoped_private_allowed, view_identity,
)


class PublicApi(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if view_identity(type(self)) not in PUBLIC_ENDPOINTS:
            raise PermissionDenied("Public endpoint is not enabled.")
        # Session-based login/register also need CSRF when the caller has no session.
        if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            CampaignFlowSessionAuthentication().enforce_csrf(request)


class PrivateApi(APIView):
    authentication_classes = [CampaignFlowSessionAuthentication]
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        require_active_user(request.user)
        if "workspace_id" in kwargs:
            # Do not replace domain-level object access checks or service validations.
            require_workspace_member(workspace_id=kwargs["workspace_id"], user=request.user,
                                     view_class=type(self), method=request.method)
        elif not unscoped_private_allowed(type(self)):
            raise PermissionDenied("Workspace scope is required.")
