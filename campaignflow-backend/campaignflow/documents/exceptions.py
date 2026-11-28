from rest_framework.exceptions import APIException


class DocumentTemplateConflict(APIException):
    status_code = 409
    default_detail = "A document template conflict occurred."
    default_code = "document_template_conflict"


class DocumentEditingConflict(APIException):
    status_code = 409
    default_detail = "The document has been modified by another request."
    default_code = "document_editing_conflict"

    def __init__(self, *, document):
        super().__init__(
            detail={
                "code": self.default_code,
                "message": self.default_detail,
                "document_id": str(document.id),
                "updated_at": document.updated_at.isoformat(),
            },
            code=self.default_code,
        )

        self.detail["revision"] = document.revision


class DocumentStructureConflict(APIException):
    status_code = 409
    default_detail = "A document structure conflict occurred."
    default_code = "document_structure_conflict"

    def __init__(self, *, section_id, message=None):
        super().__init__(
            detail={
                "code": self.default_code,
                "section_id": str(section_id),
                "message": message or self.default_detail,
            },
            code=self.default_code,
        )


class DocumentTableConflict(APIException):
    status_code = 409
    default_detail = "The table or row has been modified."
    default_code = "document_table_conflict"

    def __init__(self, *, table, row=None, message=None):
        detail = {
            "code": self.default_code,
            "message": message or self.default_detail,
            "table_id": str(table.id),
        }

        if row is not None:
            detail["row_id"] = str(row.id)

        super().__init__(detail=detail, code=self.default_code)

        self.detail["schema_revision"] = table.schema_revision

        if row is not None:
            self.detail["revision"] = row.revision


class DocumentTableBulkConflict(APIException):
    status_code = 409
    default_detail = "One or more table rows have been modified."
    default_code = "document_table_bulk_conflict"

    def __init__(self, *, table, conflicts):
        super().__init__(
            detail={
                "code": self.default_code,
                "message": self.default_detail,
                "table_id": str(table.id),
            },
            code=self.default_code,
        )

        self.detail["schema_revision"] = table.schema_revision
        self.detail["conflicts"] = conflicts


class DocumentTableStructureConflict(APIException):
    status_code = 409
    default_detail = "Table structure modification requires confirmation."
    default_code = "document_table_structure_conflict"

    def __init__(self, *, table, message=None, affected_columns=None):
        super().__init__(
            detail={
                "code": self.default_code,
                "message": message or self.default_detail,
                "table_id": str(table.id),
                "section_id": table.section_id,
                "affected_columns": affected_columns or [],
            },
            code=self.default_code,
        )

        self.detail["schema_revision"] = table.schema_revision