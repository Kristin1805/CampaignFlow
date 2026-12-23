from rest_framework.exceptions import APIException


class ExportLimitExceeded(APIException):
    status_code = 400
    default_detail = "The configured export limit has been exceeded."
    default_code = "export_limit_exceeded"


class ExportNotReady(APIException):
    status_code = 409
    default_detail = "The export is not ready for download."
    default_code = "export_not_ready"


class ExportExpired(APIException):
    status_code = 410
    default_detail = "The export file has expired."
    default_code = "export_expired"


class ExportStateConflict(APIException):
    status_code = 409
    default_detail = "The operation is not allowed in the current export state."
    default_code = "export_state_conflict"


class LeaseLost(Exception):
    """The worker was cancelled or replaced; it must never publish."""
