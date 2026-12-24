"""Explicit production settings. Do not import this from development settings."""
import os
import re
from ipaddress import ip_address
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def csv_env(name):
    return [value.strip() for value in os.environ.get(name, "").split(",") if value.strip()]


def is_explicit_host(host):
    if not isinstance(host, str) or not host or host.startswith("."):
        return False
    if host.startswith("[") and host.endswith("]"):
        try:
            return ip_address(host[1:-1]).version == 6
        except ValueError:
            return False
    if len(host) > 253:
        return False
    return all(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label)
               for label in host.split("."))


def is_https_origin(value):
    try:
        parts = urlsplit(value)
        # Accessing port also validates it.
        _ = parts.port
        return bool(parts.scheme == "https" and parts.hostname and parts.username is None
                    and parts.password is None and not parts.path and not parts.query
                    and not parts.fragment and "*" not in value and not any(c.isspace() for c in value)
                    and is_explicit_host(f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname))
    except ValueError:
        return False


def production_settings():
    hosts = csv_env("CAMPAIGNFLOW_ALLOWED_HOSTS")
    origins = csv_env("CAMPAIGNFLOW_CSRF_TRUSTED_ORIGINS")
    cors_origins = csv_env("CAMPAIGNFLOW_CORS_ALLOWED_ORIGINS")
    if not hosts or not all(is_explicit_host(host) for host in hosts):
        raise ImproperlyConfigured("Set explicit CAMPAIGNFLOW_ALLOWED_HOSTS.")
    if not all(is_https_origin(origin) for origin in origins + cors_origins):
        raise ImproperlyConfigured("Trusted and CORS origins must be explicit HTTPS origins.")
    if not set(cors_origins).issubset(origins):
        raise ImproperlyConfigured("Credentialed CORS origins must also be CSRF-trusted.")
    proxy = os.environ.get("CAMPAIGNFLOW_TRUST_PROXY", "0")
    if proxy not in {"0", "1"}:
        raise ImproperlyConfigured("CAMPAIGNFLOW_TRUST_PROXY must be 0 or 1.")
    try:
        hsts = int(os.environ.get("CAMPAIGNFLOW_HSTS_SECONDS", "0"))
        if hsts < 0:
            raise ValueError
    except ValueError as exc:
        raise ImproperlyConfigured("CAMPAIGNFLOW_HSTS_SECONDS must be a nonnegative integer.") from exc
    return {
        "DEBUG": False,
        "ALLOWED_HOSTS": hosts,
        "CSRF_TRUSTED_ORIGINS": origins,
        "CORS_ALLOWED_ORIGINS": cors_origins,
        "CORS_ALLOW_ALL_ORIGINS": False,
        "CORS_ALLOW_CREDENTIALS": bool(cors_origins),
        "SESSION_COOKIE_SECURE": True,
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "CSRF_COOKIE_SECURE": True,
        "CSRF_COOKIE_SAMESITE": "Lax",
        "SECURE_SSL_REDIRECT": True,
        "SECURE_HSTS_SECONDS": hsts,
        "SECURE_HSTS_INCLUDE_SUBDOMAINS": False,
        "SECURE_HSTS_PRELOAD": False,
        "SECURE_CONTENT_TYPE_NOSNIFF": True,
        "SECURE_REFERRER_POLICY": "no-referrer",
        "X_FRAME_OPTIONS": "DENY",
        "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https") if proxy == "1" else None,
        "USE_X_FORWARDED_HOST": False,
    }
