import hashlib
import json
import re
import unicodedata
from urllib.parse import unquote_plus, urlencode, urlsplit, urlunsplit

from .constants import UTM_FIELDS, UTM_REQUIRED_FIELDS, UTM_MAX_URL_LENGTH, UTM_MAX_VALUE_LENGTH, UTM_MAX_TEMPLATE_VALUE_LENGTH, UTM_TOKEN_NAMES

TOKEN = re.compile(r"\{([a-z_]+)\}")
BAD_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
NAMING = frozenset({"preserve", "lowercase", "slug"})


class UTMValueError(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def request_digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def normalize_parameter(value, naming):
    if naming not in NAMING:
        raise UTMValueError("naming_convention", "Unsupported naming convention.")
    if not isinstance(value, str) or CONTROL.search(value):
        raise UTMValueError("parameters", "Expected text without control characters.")
    value = unicodedata.normalize("NFC", value.strip())
    if naming in ("lowercase", "slug"):
        value = value.lower()
    if naming == "slug":
        value = re.sub(r"[^\w]+", "_", unicodedata.normalize("NFKC", value), flags=re.UNICODE)
        value = re.sub(r"_+", "_", value).strip("_")
    if len(value) > UTM_MAX_VALUE_LENGTH:
        raise UTMValueError("parameters", "A resolved UTM parameter exceeds 255 characters.")
    return value


def validate_parameter_mapping(values, *, template=False):
    if not isinstance(values, dict) or set(values) - set(UTM_FIELDS):
        raise UTMValueError("parameters", "Only the six supported UTM parameter names are allowed.")
    for key, value in values.items():
        limit = UTM_MAX_TEMPLATE_VALUE_LENGTH if template else UTM_MAX_VALUE_LENGTH
        if not isinstance(value, str) or len(value) > limit or CONTROL.search(value):
            raise UTMValueError(key, f"Expected text of at most {limit} characters without control characters.")
        if template:
            names = TOKEN.findall(value)
            if set(names) - UTM_TOKEN_NAMES or "{" in TOKEN.sub("", value) or "}" in TOKEN.sub("", value):
                raise UTMValueError(key, "Unknown or invalid template placeholder.")
    return dict(values)


def resolve_parameters(*, context, defaults, template_values=None, overrides=None, naming="slug"):
    values = validate_parameter_mapping(defaults, template=True)
    values.update(validate_parameter_mapping(template_values or {}, template=True))
    manual = validate_parameter_mapping(overrides or {})
    for key, raw in values.items():
        if key in manual:
            continue
        missing = [name for name in TOKEN.findall(raw) if not context.get(name)]
        if missing:
            raise UTMValueError(key, "The selected target does not supply a required template placeholder.")
        values[key] = TOKEN.sub(lambda match: str(context[match.group(1)]), raw)
    values.update(manual)
    resolved = {}
    for key in UTM_FIELDS:
        if key in values:
            try:
                value = normalize_parameter(values[key], naming)
            except UTMValueError as exc:
                raise UTMValueError(key, str(exc)) from exc
            if value:
                resolved[key] = value
    missing = UTM_REQUIRED_FIELDS - resolved.keys()
    if missing:
        raise UTMValueError("parameters", "Required UTM parameters: " + ", ".join(sorted(missing)) + ".")
    return resolved


def build_tracking_url(destination_url, parameters):
    """Replace supported UTM keys once; preserve all other raw query pairs and fragment."""
    if not isinstance(destination_url, str) or not destination_url or len(destination_url) > UTM_MAX_URL_LENGTH:
        raise UTMValueError("destination_url", "Provide a destination URL of at most 2048 characters.")
    if CONTROL.search(destination_url) or any(c.isspace() for c in destination_url) or "\\" in destination_url or BAD_PERCENT.search(destination_url):
        raise UTMValueError("destination_url", "Invalid characters or percent encoding in destination URL.")
    try:
        parts = urlsplit(destination_url)
        if parts.scheme.lower() not in ("http", "https") or not parts.hostname or parts.username is not None or parts.password is not None:
            raise ValueError
        _ = parts.port
    except (ValueError, UnicodeError) as exc:
        raise UTMValueError("destination_url", "Use an absolute HTTP or HTTPS URL without user credentials.") from exc
    validate_parameter_mapping(parameters)
    if not UTM_REQUIRED_FIELDS.issubset(parameters) or any(not v for v in parameters.values()):
        raise UTMValueError("parameters", "Required UTM parameters cannot be empty.")
    raw_parts, seen = [], set()
    for pair in parts.query.split("&") if parts.query else ():
        key = pair.partition("=")[0]
        try:
            key = unquote_plus(key, errors="strict").casefold()
        except UnicodeError as exc:
            raise UTMValueError("destination_url", "Invalid encoded query key.") from exc
        if CONTROL.search(key):
            raise UTMValueError("destination_url", "Invalid query key.")
        if key.startswith("utm_"):
            if key in seen:
                raise UTMValueError("destination_url", "Duplicate UTM parameter in destination URL.")
            seen.add(key)
            if key in UTM_FIELDS:
                continue
        raw_parts.append(pair)
    # Strip the six managed keys from the stored base URL, retain unrelated query bytes.
    base = urlunsplit((parts.scheme, parts.netloc, parts.path, "&".join(raw_parts), parts.fragment))
    managed = urlencode([(key, parameters[key]) for key in UTM_FIELDS if key in parameters], encoding="utf-8", errors="strict")
    tracking = urlunsplit((parts.scheme, parts.netloc, parts.path, "&".join([*raw_parts, managed]), parts.fragment))
    if len(tracking) > UTM_MAX_URL_LENGTH:
        raise UTMValueError("tracking_url", "Generated URL exceeds the content URL field limit of 2048 characters.")
    return base, tracking
