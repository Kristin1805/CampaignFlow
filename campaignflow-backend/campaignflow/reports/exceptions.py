from rest_framework.exceptions import APIException


class Conflict(APIException):
    status_code = 409
    default_detail = "Conflicting report operation."
    default_code = "report_conflict"


class ReportLimitExceeded(APIException):
    status_code = 400
    default_detail = "Report exceeds a configured generation limit."
    default_code = "report_limit_exceeded"
