from uuid import uuid4

from django.conf import settings
from django.db import transaction
from .constants import AUDIT_MUTATION_METHODS, AUDIT_DB_ALIAS
from .context import audit_context
from .enums import AuditSource


class AuditContextMiddleware:
    """Place after AuthenticationMiddleware; session auth is the existing API auth."""
    sync_capable = True
    async_capable = False

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        prefixes = getattr(settings, "AUDIT_MUTATION_PATH_PREFIXES", ("/api/", "/admin/"))
        if request.method not in AUDIT_MUTATION_METHODS or not request.path_info.startswith(tuple(prefixes)):
            return self.get_response(request)
        request_id = uuid4()
        user = getattr(request, "user", None)
        actor_id = user.pk if user is not None and user.is_authenticated and user.is_active else None
        source = AuditSource.ADMIN if request.path_info.startswith("/admin/") else AuditSource.API
        request.audit_request_id = request_id
        with transaction.atomic(using=AUDIT_DB_ALIAS):
            with audit_context(actor_id=actor_id, request_id=request_id, source=source):
                response = self.get_response(request)
                # DRF may intentionally persist a validation/result state on 4xx;
                # log committed mutations, not merely successful status codes.
                if response.status_code >= 500:
                    transaction.set_rollback(True, using=AUDIT_DB_ALIAS)
        response["X-Request-ID"] = str(request_id)
        return response
