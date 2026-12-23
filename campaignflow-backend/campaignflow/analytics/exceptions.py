from rest_framework.exceptions import APIException


class FinanceConflict(APIException):
    status_code = 409
    default_detail = "Finance state changed. Refresh and retry."
    default_code = "finance_conflict"
