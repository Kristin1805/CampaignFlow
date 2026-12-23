from rest_framework.exceptions import APIException


class UTMConflict(APIException):
    status_code = 409
    default_detail = "The UTM resource has changed. Refresh and retry."
    default_code = "utm_conflict"
