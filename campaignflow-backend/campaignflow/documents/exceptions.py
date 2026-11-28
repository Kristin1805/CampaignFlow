from rest_framework.exceptions import APIException


class DocumentTemplateConflict(APIException):
    status_code = 409
    default_detail = "A document template conflict occurred."
    default_code = "document_template_conflict"


class DocumentEditingConflict(APIException):
    status_code = 409
    default_code = "document_editing_conflict"

    def __init__(self, *, document):
        super().__init__(
            detail={
                "code": self.default_code,
                "message": "The document has been modified by another request.",
                "document_id": str(document.id),
                "updated_at": document.updated_at.isoformat(),
            },
            code=self.default_code,
        )


class DocumentStructureConflict(APIException):
    status_code = 409
    default_code = "document_structure_conflict"

    def __init__(self, *, section_id, message):
        super().__init__(
            detail={
                "code": self.default_code,
                "section_id": section_id,
                "message": message,
            },
            code=self.default_code,
        )