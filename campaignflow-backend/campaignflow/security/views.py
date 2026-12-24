from django.conf import settings
from django.http import JsonResponse
from django.views.csrf import csrf_failure as django_csrf_failure


def csrf_failure(request, reason=""):
    if request.path_info.startswith(tuple(getattr(settings, "CAMPAIGNFLOW_API_PREFIXES", ("/api/",)))):
        return JsonResponse({"detail": "CSRF verification failed."}, status=403)
    return django_csrf_failure(request, reason=reason)
