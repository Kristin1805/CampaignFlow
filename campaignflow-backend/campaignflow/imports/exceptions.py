from rest_framework.exceptions import APIException


class ImportConflict(APIException):
    status_code = 409
    default_detail = "Import preview is stale. Validate again before executing."
    default_code = "import_conflict"
