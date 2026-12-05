from rest_framework.exceptions import APIException, ErrorDetail


class DocumentTemplateConflict(APIException):
    status_code = 409
    default_detail = "A document template conflict occurred."
    default_code = "document_template_conflict"


class DocumentEditingConflict(APIException):
    status_code = 409
    default_detail = "The document has been modified by another request."
    default_code = "document_editing_conflict"

    def __init__(self, *, document, expected_revision=None):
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

        if expected_revision is not None:
            self.detail["expected_revision"] = expected_revision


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

    def __init__(self, *, table, row=None, message=None, expected_schema_revision=None, expected_revision=None):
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

        if expected_schema_revision is not None:
            self.detail["expected_schema_revision"] = expected_schema_revision

        if expected_revision is not None:
            self.detail["expected_revision"] = expected_revision


class DocumentTableBulkConflict(APIException):
    status_code = 409
    default_detail = "One or more table rows have been modified."
    default_code = "document_table_bulk_conflict"

    def __init__(self, *, table, conflicts, expected_schema_revision=None):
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

        if expected_schema_revision is not None:
            self.detail["expected_schema_revision"] = expected_schema_revision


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


class DocumentVersionError(APIException):
    status_code = 400
    default_detail = "A document version history error occurred."
    default_code = "document_version_error"

    def __init__(self, *, message=None, document_id=None, version_id=None, metadata=None):
        detail = {
            "code": self.default_code,
            "message": message or self.default_detail,
        }

        if document_id is not None:
            detail["document_id"] = str(document_id)

        if version_id is not None:
            detail["version_id"] = str(version_id)

        super().__init__(detail=detail, code=self.default_code)

        if metadata:
            for key, value in metadata.items():
                if key not in self.detail:
                    self.detail[key] = value

    @classmethod
    def _extract_codes(cls, value, default_code):
        if isinstance(value, dict):
            return {key: cls._extract_codes(item, default_code) for key, item in value.items()}

        if isinstance(value, (list, tuple)):
            return [cls._extract_codes(item, default_code) for item in value]

        if isinstance(value, ErrorDetail):
            return value.code

        return default_code

    @classmethod
    def _extract_full_details(cls, value, default_code):
        if isinstance(value, dict):
            return {key: cls._extract_full_details(item, default_code) for key, item in value.items()}

        if isinstance(value, (list, tuple)):
            return [cls._extract_full_details(item, default_code) for item in value]

        if isinstance(value, ErrorDetail):
            return {"message": str(value), "code": value.code}

        return {"message": value, "code": default_code}

    def get_codes(self):
        return self._extract_codes(self.detail, self.default_code)

    def get_full_details(self):
        return self._extract_full_details(self.detail, self.default_code)


class DocumentVersionNotFound(DocumentVersionError):
    status_code = 404
    default_detail = "The requested document version does not exist."
    default_code = "document_version_not_found"


class DocumentVersionConflict(DocumentVersionError):
    status_code = 409
    default_detail = "The document version has changed since the request was prepared."
    default_code = "document_version_conflict"

    def __init__(self, *, document, expected_revision=None, expected_version=None, message=None):
        metadata = {
            "revision": document.revision,
            "latest_version": document.latest_version,
            "updated_at": document.updated_at.isoformat(),
        }

        if expected_revision is not None:
            metadata["expected_revision"] = expected_revision

        if expected_version is not None:
            metadata["expected_version"] = expected_version

        super().__init__(message=message, document_id=document.id, metadata=metadata)


class DocumentVersionInitializationError(DocumentVersionError):
    status_code = 500
    default_detail = "Document version history could not be initialized."
    default_code = "document_version_initialization_error"


class DocumentVersionPersistenceError(DocumentVersionError):
    status_code = 500
    default_detail = "The document version could not be saved."
    default_code = "document_version_persistence_error"


class DocumentVersionIntegrityError(DocumentVersionError):
    status_code = 500
    default_detail = "The document version history is incomplete or inconsistent."
    default_code = "document_version_integrity_error"


class DocumentVersionSnapshotError(DocumentVersionError):
    status_code = 500
    default_detail = "The document version snapshot could not be created or loaded."
    default_code = "document_version_snapshot_error"


class DocumentVersionReconstructionError(DocumentVersionError):
    status_code = 500
    default_detail = "The requested historical document state could not be reconstructed."
    default_code = "document_version_reconstruction_error"


class DocumentVersionUnsupportedSchema(DocumentVersionError):
    status_code = 409
    default_detail = "The historical document schema is not supported."
    default_code = "document_version_unsupported_schema"

    def __init__(self, *, schema_version, supported_versions, document_id=None, version_id=None):
        super().__init__(
            document_id=document_id,
            version_id=version_id,
            metadata={
                "schema_version": schema_version,
                "supported_schema_versions": sorted(supported_versions),
            },
        )


class DocumentVersionPayloadTooLarge(DocumentVersionError):
    status_code = 413
    default_detail = "The version history request exceeds the supported payload size."
    default_code = "document_version_payload_too_large"

    def __init__(self, *, limit, actual=None, resource=None, document_id=None, version_id=None):
        metadata = {"limit_bytes": limit}

        if actual is not None:
            metadata["actual_bytes"] = actual

        if resource is not None:
            metadata["resource"] = resource

        super().__init__(document_id=document_id, version_id=version_id, metadata=metadata)


class DocumentVersionLimitExceeded(DocumentVersionError):
    status_code = 400
    default_detail = "The version history request exceeds a supported processing limit."
    default_code = "document_version_limit_exceeded"

    def __init__(self, *, limit, actual=None, resource=None, document_id=None, version_id=None):
        metadata = {"limit": limit}

        if actual is not None:
            metadata["actual"] = actual

        if resource is not None:
            metadata["resource"] = resource

        super().__init__(document_id=document_id, version_id=version_id, metadata=metadata)


class DocumentVersionComparisonError(DocumentVersionError):
    status_code = 400
    default_detail = "The requested document versions cannot be compared."
    default_code = "document_version_comparison_error"

    def __init__(self, *, document_id=None, source_version_id=None, target_version_id=None, message=None):
        metadata = {}

        if source_version_id is not None:
            metadata["source_version_id"] = str(source_version_id)

        if target_version_id is not None:
            metadata["target_version_id"] = str(target_version_id)

        super().__init__(message=message, document_id=document_id, metadata=metadata)


class DocumentVersionRestoreValidationError(DocumentVersionError):
    status_code = 400
    default_detail = "The historical document state cannot be restored."
    default_code = "document_version_restore_validation_error"

    def __init__(self, *, document_id=None, version_id=None, errors=None, invalid_references=None, message=None):
        super().__init__(
            message=message,
            document_id=document_id,
            version_id=version_id,
            metadata={
                "errors": errors if errors is not None else [],
                "invalid_references": invalid_references if invalid_references is not None else [],
            },
        )


class DocumentVersionRestoreConfirmationRequired(DocumentVersionError):
    status_code = 409
    default_detail = "Explicit confirmation is required to restore a document version."
    default_code = "document_version_restore_confirmation_required"

    def __init__(self, *, document_id=None, version_id=None):
        super().__init__(
            document_id=document_id,
            version_id=version_id,
            metadata={"confirmation_required": True},
        )


class DocumentVersionRestoreConflict(DocumentVersionConflict):
    default_detail = "The document has changed since the restoration preview was generated."
    default_code = "document_version_restore_conflict"

    def __init__(self, *, document, version_id=None, expected_revision=None, expected_version=None, message=None):
        super().__init__(
            document=document,
            expected_revision=expected_revision,
            expected_version=expected_version,
            message=message,
        )

        if version_id is not None:
            self.detail["version_id"] = str(version_id)

        self.detail["preview_required"] = True


class DocumentVersionRestorePreviewRequired(DocumentVersionError):
    status_code = 409
    default_detail = "A valid restoration preview is required."
    default_code = "document_version_restore_preview_required"

    def __init__(self, *, document_id=None, version_id=None):
        super().__init__(
            document_id=document_id,
            version_id=version_id,
            metadata={"preview_required": True},
        )


class DocumentVersionRestorePreviewInvalid(DocumentVersionRestorePreviewRequired):
    default_detail = "The restoration preview token is invalid."
    default_code = "document_version_restore_preview_invalid"


class DocumentVersionRestorePreviewExpired(DocumentVersionRestorePreviewRequired):
    default_detail = "The restoration preview has expired. Generate a new preview."
    default_code = "document_version_restore_preview_expired"


class DocumentVersionRestorationError(DocumentVersionError):
    status_code = 500
    default_detail = "The document version could not be restored."
    default_code = "document_version_restoration_error"