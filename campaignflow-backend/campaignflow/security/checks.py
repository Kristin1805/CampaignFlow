from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.checks import Error, Warning, register
from django.urls import URLPattern, URLResolver, get_resolver
from rest_framework.permissions import IsAuthenticated

from .deployment import is_explicit_host, is_https_origin
from .policies import PUBLIC_ENDPOINTS, unscoped_private_allowed

TAG = "campaignflow_security"
SESSION = "django.contrib.sessions.middleware.SessionMiddleware"
AUTH = "django.contrib.auth.middleware.AuthenticationMiddleware"
CSRF = "django.middleware.csrf.CsrfViewMiddleware"
HEADERS = "campaignflow.security.middleware.ApiSecurityHeadersMiddleware"
AUDIT = "campaignflow.audit.middleware.AuditContextMiddleware"
SECURE = "django.middleware.security.SecurityMiddleware"
SESSION_AUTH = "campaignflow.core.authentication.CampaignFlowSessionAuthentication"
DEFAULT_PERMISSION = "rest_framework.permissions.IsAuthenticated"
REQUIRED_MODULES = frozenset({
    "authentication", "organization", "clients", "campaigns", "tasks",
    "content", "documents", "approvals", "optimizer", "comments", "media",
    "imports", "exports", "utm", "analytics", "dashboard", "notifications",
    "reports", "audit",
})


def routes(patterns=None, prefix=""):
    if patterns is None:
        patterns = get_resolver().url_patterns
    for pattern in patterns:
        route = prefix + str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from routes(pattern.url_patterns, route)
        elif isinstance(pattern, URLPattern):
            yield route, pattern


def error(message, number, hint=None):
    return Error(message, hint=hint, id=f"campaignflow_security.E{number:03d}")


def warning(message, number, hint=None):
    return Warning(message, hint=hint, id=f"campaignflow_security.W{number:03d}")


def integration_issues():
    from campaignflow.core.apis import PrivateApi, PublicApi
    from campaignflow.core.authentication import CampaignFlowSessionAuthentication

    issues = []
    middleware = list(settings.MIDDLEWARE)
    for name in (SECURE, SESSION, AUTH, CSRF, HEADERS, AUDIT):
        if middleware.count(name) != 1:
            issues.append(error(f"Expected exactly one {name} in MIDDLEWARE.", 1))
    for before, after in ((SECURE, HEADERS), (HEADERS, SESSION), (SESSION, AUTH),
                          (AUTH, AUDIT), (CSRF, AUDIT)):
        if before in middleware and after in middleware and middleware.index(before) > middleware.index(after):
            issues.append(error(f"{before} must precede {after}.", 2))
    if any(n in middleware for n in ("django.middleware.cache.UpdateCacheMiddleware", "django.middleware.cache.FetchFromCacheMiddleware")):
        issues.append(error("Whole-site cache middleware is not supported on private API responses.", 3))
    if getattr(settings, "CSRF_FAILURE_VIEW", "") != "campaignflow.security.views.csrf_failure":
        issues.append(error("Configure the API-safe CSRF_FAILURE_VIEW.", 4))
    drf = getattr(settings, "REST_FRAMEWORK", {})
    if tuple(drf.get("DEFAULT_AUTHENTICATION_CLASSES", ())) != (SESSION_AUTH,):
        issues.append(error("Set DRF default authentication to CampaignFlowSessionAuthentication.", 5))
    if tuple(drf.get("DEFAULT_PERMISSION_CLASSES", ())) != (DEFAULT_PERMISSION,):
        issues.append(error("Set DRF default permission to IsAuthenticated.", 6))

    prefixes = getattr(settings, "CAMPAIGNFLOW_API_PREFIXES", ("/api/",))
    audit_prefixes = getattr(settings, "AUDIT_MUTATION_PATH_PREFIXES", ("/api/", "/admin/"))
    valid_prefixes = isinstance(prefixes, (list, tuple)) and bool(prefixes) and all(
        isinstance(p, str) and p.startswith("/") and p.endswith("/") and p != "/" for p in prefixes
    )
    if not valid_prefixes:
        issues.append(error("Configure explicit non-root CAMPAIGNFLOW_API_PREFIXES.", 17))
        prefixes = ("/api/",)
    if not isinstance(audit_prefixes, (tuple, list)) or not all(
        isinstance(p, str) and p.startswith("/") and p.endswith("/") for p in audit_prefixes
    ) or not all(any(p.startswith(a) for a in audit_prefixes) for p in prefixes):
        issues.append(error("Audit mutation prefixes must cover every API prefix.", 18))
    modules = set()
    for route, pattern in routes():
        callback = pattern.callback
        view = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
        module = getattr(view or callback, "__module__", "")
        if not module.startswith("campaignflow."):
            continue
        identity = (module, getattr(view or callback, "__name__", ""))
        path = "/" + route.replace("^", "").lstrip("/")
        if not path.startswith(tuple(prefixes)):
            issues.append(error(f"Domain route outside API security prefixes: {identity[1]}.", 19))
        if view and identity in PUBLIC_ENDPOINTS and issubclass(view, PublicApi):
            if "workspace_id" in route:
                issues.append(error(f"Public authentication endpoint is workspace-scoped: {identity[1]}.", 7))
            if view.initial is not PublicApi.initial:
                issues.append(error(f"Public endpoint overrides the shared security initial hook: {identity[1]}.", 33))
        elif not view or not issubclass(view, PrivateApi):
            issues.append(error(f"Domain route does not use PrivateApi: {identity[0]}.{identity[1]}.", 8))
        else:
            if view.initial is not PrivateApi.initial:
                issues.append(error(f"Private endpoint overrides the shared security initial hook: {identity[1]}.", 34))
            initkwargs = getattr(callback, "initkwargs", {}) or {}
            authentication = initkwargs.get("authentication_classes", view.authentication_classes)
            permissions = initkwargs.get("permission_classes", view.permission_classes)
            if tuple(authentication) != (CampaignFlowSessionAuthentication,) or IsAuthenticated not in permissions:
                issues.append(error(f"Unexpected authentication/permission override: {identity[1]}.", 9))
            if "workspace_id" not in route and not unscoped_private_allowed(view):
                issues.append(error(f"Unscoped domain endpoint: {identity[1]}.", 10))
        modules.add(module.split(".")[1])
    for module in sorted(REQUIRED_MODULES - modules):
        issues.append(error(f"Missing URL integration for campaignflow.{module}.", 11))
    for module in sorted(REQUIRED_MODULES):
        if not apps.is_installed("campaignflow." + module):
            issues.append(error(f"Missing installed app campaignflow.{module}.", 12))
    return issues


def overlaps_private(public, private):
    if not public or not private:
        return False
    public, private = Path(public).resolve(), Path(private).resolve()
    return public == private or public in private.parents or private in public.parents


def storage_issues():
    issues = []
    backend = getattr(settings, "STORAGES", {}).get("media_assets", {})
    if backend.get("BACKEND") != "campaignflow.media.storage.PrivateMediaStorage":
        issues.append(error("STORAGES['media_assets'] must use PrivateMediaStorage.", 13))
    media_root = backend.get("OPTIONS", {}).get("location")
    if not media_root:
        issues.append(error("Set an explicit private media_assets storage location.", 14))
    attachment_root = getattr(settings, "PRIVATE_MEDIA_ROOT", None)
    if attachment_root is None and hasattr(settings, "BASE_DIR"):
        attachment_root = Path(settings.BASE_DIR) / "private_media"
    private_roots = [root for root in (media_root, attachment_root) if root]
    public_roots = [getattr(settings, "MEDIA_ROOT", None), getattr(settings, "STATIC_ROOT", None)]
    public_roots.extend(entry[1] if isinstance(entry, (tuple, list)) else entry
                        for entry in getattr(settings, "STATICFILES_DIRS", ()))
    for public in public_roots:
        if any(overlaps_private(public, root) for root in private_roots):
            issues.append(error("Public media/static directory overlaps private storage.", 15))
    for _, pattern in routes():
        callback = pattern.callback
        if getattr(callback, "__module__", "") == "django.views.static" and getattr(callback, "__name__", "") == "serve":
            root = pattern.default_args.get("document_root")
            if root is None or any(overlaps_private(root, private) for private in private_roots):
                issues.append(error("Django static serving can expose a private storage directory.", 16))
    return issues


def production_issues():
    issues = []
    if settings.DEBUG:
        issues.append(error("DEBUG must be False in production.", 20))
    if not settings.ALLOWED_HOSTS or not all(is_explicit_host(h) for h in settings.ALLOWED_HOSTS):
        issues.append(error("Use explicit ALLOWED_HOSTS in production.", 21))
    for name in ("SESSION_COOKIE_SECURE", "SESSION_COOKIE_HTTPONLY", "CSRF_COOKIE_SECURE",
                 "SECURE_SSL_REDIRECT", "SECURE_CONTENT_TYPE_NOSNIFF"):
        if not getattr(settings, name, False):
            issues.append(error(f"{name} must be enabled in production.", 22))
    if settings.SESSION_COOKIE_SAMESITE not in ("Lax", "Strict") or settings.CSRF_COOKIE_SAMESITE not in ("Lax", "Strict"):
        issues.append(error("Use Lax/Strict cookies for the same-site deployment profile.", 23))
    if settings.X_FRAME_OPTIONS != "DENY":
        issues.append(error("Set X_FRAME_OPTIONS='DENY'.", 24))
    csrf_origins = getattr(settings, "CSRF_TRUSTED_ORIGINS", [])
    cors_origins = getattr(settings, "CORS_ALLOWED_ORIGINS", [])
    if not all(is_https_origin(o) for o in [*csrf_origins, *cors_origins]):
        issues.append(error("CSRF/CORS origins must be explicit HTTPS origins.", 25))
    if getattr(settings, "CORS_ALLOW_ALL_ORIGINS", False) or getattr(settings, "CORS_ORIGIN_ALLOW_ALL", False) or getattr(settings, "CORS_ALLOWED_ORIGIN_REGEXES", ()):
        issues.append(error("Wildcard or regex CORS access is not supported.", 26))
    if cors_origins and (not set(cors_origins).issubset(csrf_origins) or not getattr(settings, "CORS_ALLOW_CREDENTIALS", False)):
        issues.append(error("Credentialed CORS origins require corresponding CSRF trust.", 27))
    if cors_origins:
        middleware = list(settings.MIDDLEWARE)
        cors = "corsheaders.middleware.CorsMiddleware"
        if cors not in middleware or HEADERS not in middleware or middleware.index(cors) > middleware.index(HEADERS):
            issues.append(error("Configure CorsMiddleware before API security middleware if using CORS.", 28))
    if settings.SECURE_PROXY_SSL_HEADER and settings.SECURE_PROXY_SSL_HEADER != ("HTTP_X_FORWARDED_PROTO", "https"):
        issues.append(error("Unexpected TLS proxy header setting.", 29))
    if getattr(settings, "USE_X_FORWARDED_HOST", False):
        issues.append(error("Do not trust forwarded host headers in this deployment profile.", 30))
    cache_name = getattr(settings, "RATELIMIT_USE_CACHE", "default")
    cache_backend = settings.CACHES.get(cache_name, {}).get("BACKEND", "").lower()
    if not cache_backend or any(x in cache_backend for x in ("locmem", "dummy", "filebased", "db.database")):
        issues.append(error("Authentication rate limits need a shared cache with atomic increments.", 31))
    if not getattr(settings, "RATELIMIT_ENABLE", True):
        issues.append(error("Authentication rate limiting is disabled.", 32))
    if not settings.SECURE_HSTS_SECONDS:
        issues.append(warning("HSTS is disabled. Enable it after verifying HTTPS for every relevant host.", 1))
    if settings.SECURE_PROXY_SSL_HEADER:
        issues.append(warning("Verify trusted ingress strips client-supplied forwarding headers.", 2))
    return issues


@register(TAG)
def integration_checks(app_configs=None, **kwargs):
    return integration_issues() + storage_issues()


@register(TAG, deploy=True)
def production_checks(app_configs=None, **kwargs):
    return production_issues()
