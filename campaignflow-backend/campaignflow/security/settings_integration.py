"""Merge into existing settings without replacing other applications/options."""
from django.core.exceptions import ImproperlyConfigured


def integrate(namespace):
    app = "campaignflow.security.apps.SecurityConfig"
    headers = "campaignflow.security.middleware.ApiSecurityHeadersMiddleware"
    secure = "django.middleware.security.SecurityMiddleware"
    apps = list(namespace["INSTALLED_APPS"])
    if "campaignflow.security" not in apps and app not in apps:
        apps.append(app)
    middleware = list(namespace["MIDDLEWARE"])
    if secure not in middleware:
        raise ImproperlyConfigured("Install SecurityMiddleware before integrating CF-077.")
    if headers not in middleware:
        middleware.insert(middleware.index(secure) + 1, headers)
    rest = dict(namespace.get("REST_FRAMEWORK", {}))
    rest["DEFAULT_AUTHENTICATION_CLASSES"] = (
        "campaignflow.core.authentication.CampaignFlowSessionAuthentication",
    )
    rest["DEFAULT_PERMISSION_CLASSES"] = (
        "rest_framework.permissions.IsAuthenticated",
    )
    namespace.update(
        INSTALLED_APPS=apps,
        MIDDLEWARE=middleware,
        REST_FRAMEWORK=rest,
        CSRF_FAILURE_VIEW="campaignflow.security.views.csrf_failure",
    )
    namespace.setdefault("CAMPAIGNFLOW_API_PREFIXES", ("/api/",))
