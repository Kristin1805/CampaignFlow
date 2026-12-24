from uuid import uuid4

import structlog
from django.conf import settings
from django.utils.cache import patch_vary_headers


logger = structlog.get_logger(__name__)


class ApiSecurityHeadersMiddleware:
    """Apply to success, errors, redirects and streaming API responses alike."""
    sync_capable = True
    async_capable = False

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        prefixes = getattr(settings, "CAMPAIGNFLOW_API_PREFIXES", ("/api/",))
        if request.path_info.startswith(tuple(prefixes)):
            response["Cache-Control"] = "private, no-store"
            patch_vary_headers(response, ("Cookie",))
            response["X-Content-Type-Options"] = "nosniff"
            response.setdefault("Referrer-Policy", "no-referrer")
            response.setdefault("X-Frame-Options", "DENY")
            response.setdefault("X-Request-ID", str(uuid4()))
            if response.status_code in {401, 403, 429}:
                logger.info("api_access_rejected", status_code=response.status_code,
                            method=request.method,
                            request_id=response["X-Request-ID"],
                            endpoint=getattr(getattr(request, "resolver_match", None), "url_name", None))
        return response
