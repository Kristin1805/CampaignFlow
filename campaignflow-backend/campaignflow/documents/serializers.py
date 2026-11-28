import json
from datetime import date, datetime

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from campaignflow.documents.constants import (
    TEMPLATE_ORDERING_FIELDS,
    DOCUMENT_TEMPLATE_MAX_PAGE_SIZE,
    DOCUMENT_MAX_PAGE_SIZE,
    MAX_DOCUMENT_CONTENT_BYTES,
    MAX_TEMPLATE_SECTIONS,
    MAX_TABLE_MUTATION_BYTES,
    MAX_TABLE_BULK_ROWS,
    MAX_TABLE_BULK_CELLS,
    MAX_TABLE_COLUMNS,
    MAX_TABLE_FILTERS,
    MAX_TABLE_SORT_FIELDS,
    TABLE_MAX_PAGE_SIZE,
    TABLE_MIN_COLUMN_WIDTH,
    TABLE_MAX_COLUMN_WIDTH,
    MAX_DOCUMENT_TABLE_ROWS,
)
from campaignflow.documents.enums import (
    DocumentTemplateCategory,
    DocumentTemplateStatus,
    DocumentStatus,
    DocumentSectionType,
    TableFilterOperator,
    TableAggregationType,
    TableSortDirection,
)
from campaignflow.documents.models import (
    DocumentTemplate,
    DocumentTemplateVersion,
    Document,
    DocumentTable,
    DocumentTableRow,
    DocumentTablePreference,
)
from campaignflow.documents.permissions import (
    DocumentTemplatePermission,
    DocumentPermission,
)
from campaignflow.documents.selectors import (
    DocumentTemplateSelector,
    DocumentSelector,
)
from campaignflow.documents.validators import (
    DocumentTemplateValidator,
    DocumentTableValidator,
)


class StrictSerializer(serializers.Serializer):

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")

        if any(not isinstance(key, str) for key in data):
            raise serializers.ValidationError("Object keys must be strings.")

        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({
                field: "Unknown field."
                for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)


class PayloadLimitedSerializer(StrictSerializer):

    max_payload_bytes = MAX_DOCUMENT_CONTENT_BYTES

    def to_internal_value(self, data):
        try:
            encoded = json.dumps(
                data, ensure_ascii=False, allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")

        except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
            raise serializers.ValidationError("Invalid JSON payload.") from exc

        if len(encoded) > self.max_payload_bytes:
            raise serializers.ValidationError(
                "Payload exceeds the maximum allowed size."
            )

        return super().to_internal_value(data)


class AwareDateTimeField(serializers.DateTimeField):

    def to_internal_value(self, value):
        if isinstance(value, str):
            try:
                parsed = parse_datetime(value)

            except (ValueError, TypeError, OverflowError):
                parsed = None

            if parsed is None or parsed.utcoffset() is None:
                raise serializers.ValidationError(
                    "A timezone-aware ISO datetime is required."
                )

        elif not isinstance(value, datetime) or value.utcoffset() is None:
            raise serializers.ValidationError(
                "Timezone information is required."
            )

        return super().to_internal_value(value)


class IdentifierField(serializers.RegexField):

    def __init__(self, **kwargs):
        super().__init__(
            regex=r"^[a-z][a-z0-9_-]{0,99}$",
            **kwargs,
        )


class UniqueListField(serializers.ListField):

    def to_internal_value(self, data):
        values = super().to_internal_value(data)

        if len(values) != len(set(values)):
            raise serializers.ValidationError("Duplicate values are not allowed.")

        return values


class TemplateStructureField(serializers.JSONField):

    def to_internal_value(self, data):
        value = super().to_internal_value(data)

        try:
            DocumentTemplateValidator.validate(value)

        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc

        return value


# Document templates


class DocumentTemplateCreateSerializer(StrictSerializer):

    name = serializers.CharField(max_length=255)
    code = serializers.SlugField(max_length=100)
    description = serializers.CharField(max_length=10000, required=False, allow_blank=True)

    category = serializers.ChoiceField(
        choices=DocumentTemplateCategory.choices,
        required=False, default=DocumentTemplateCategory.CUSTOM,
    )

    draft_structure = TemplateStructureField(required=False)

    def validate_code(self, value):
        return value.lower()


class DocumentTemplateUpdateSerializer(StrictSerializer):

    name = serializers.CharField(max_length=255, required=False)
    code = serializers.SlugField(max_length=100, required=False)
    description = serializers.CharField(max_length=10000, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, required=False)

    def validate_code(self, value):
        return value.lower()

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one field is required.")

        return attrs


class DocumentTemplateDraftSerializer(StrictSerializer):

    structure = TemplateStructureField()
    expected_updated_at = AwareDateTimeField()


class DocumentTemplatePublishSerializer(StrictSerializer):

    expected_updated_at = AwareDateTimeField()
    change_summary = serializers.CharField(max_length=5000, allow_blank=True, required=False, default="")


class DocumentTemplateVersionRestoreSerializer(StrictSerializer):

    expected_updated_at = AwareDateTimeField()


class DocumentTemplateDuplicateSerializer(StrictSerializer):

    name = serializers.CharField(max_length=255, required=False)
    code = serializers.SlugField(max_length=100)
    version_id = serializers.UUIDField(required=False)

    def validate_code(self, value):
        return value.lower()


class DocumentTemplateFilterSerializer(StrictSerializer):

    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, required=False)
    status = serializers.ChoiceField(choices=DocumentTemplateStatus.choices, required=False)

    is_system = serializers.BooleanField(required=False)
    is_archived = serializers.BooleanField(required=False)

    search = serializers.CharField(max_length=255, required=False, allow_blank=True)
    ordering = serializers.ChoiceField(choices=sorted(TEMPLATE_ORDERING_FIELDS), required=False, default="name")

    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=DOCUMENT_TEMPLATE_MAX_PAGE_SIZE)

    def validate(self, attrs):
        status = attrs.get("status")
        is_archived = attrs.get("is_archived")

        if status == DocumentTemplateStatus.ARCHIVED:
            if is_archived is False:
                raise serializers.ValidationError({
                    "status": "Conflicting archive filters.",
                })

            attrs["is_archived"] = True

        elif status in {
            DocumentTemplateStatus.DRAFT,
            DocumentTemplateStatus.PUBLISHED,
        } and is_archived is True:
            raise serializers.ValidationError({
                "status": "Conflicting archive filters.",
            })

        return attrs


class DocumentTemplateListSerializer(serializers.ModelSerializer):

    workspace_id = serializers.ReadOnlyField()
    status = serializers.CharField(read_only=True)
    created_by_id = serializers.ReadOnlyField()
    updated_by_id = serializers.ReadOnlyField()
    actions = serializers.SerializerMethodField()

    class Meta:
        model = DocumentTemplate

        fields = (
            "id", "workspace_id", "name", "code", "description",
            "category", "status", "is_system", "is_archived",
            "latest_version", "created_by_id", "updated_by_id",
            "archived_at", "created_at", "updated_at", "actions",
        )

        read_only_fields = fields

    def get_actions(self, obj):
        return DocumentTemplatePermission.get_actions(
            membership=self.context["membership"], template=obj,
        )


class DocumentTemplateVersionListSerializer(serializers.ModelSerializer):

    template_id = serializers.ReadOnlyField()
    published_by_id = serializers.ReadOnlyField()
    published_by_email = serializers.EmailField(source="published_by.email", read_only=True)

    class Meta:
        model = DocumentTemplateVersion

        fields = (
            "id", "template_id", "version", "name", "description",
            "category", "change_summary", "published_by_id",
            "published_by_email", "published_at",
        )

        read_only_fields = fields


class DocumentTemplateVersionSerializer(DocumentTemplateVersionListSerializer):

    class Meta(DocumentTemplateVersionListSerializer.Meta):
        fields = DocumentTemplateVersionListSerializer.Meta.fields + ("structure",)
        read_only_fields = fields


class DocumentTemplateDetailsSerializer(DocumentTemplateListSerializer):

    draft_structure = serializers.SerializerMethodField()
    published_version = serializers.SerializerMethodField()
    has_unpublished_changes = serializers.SerializerMethodField()

    class Meta(DocumentTemplateListSerializer.Meta):
        fields = DocumentTemplateListSerializer.Meta.fields + (
            "draft_structure",
            "published_version",
            "has_unpublished_changes",
        )

        read_only_fields = fields

    def get_latest_version(self, obj):
        if not hasattr(self, "_latest_versions"):
            self._latest_versions = {}

        if obj.id not in self._latest_versions:
            self._latest_versions[obj.id] = (
                DocumentTemplateSelector.get_latest_version(template=obj)
            )

        return self._latest_versions[obj.id]

    def get_draft_structure(self, obj):
        membership = self.context["membership"]

        if not DocumentTemplatePermission.is_management(membership=membership):
            return None

        return obj.draft_structure

    def get_published_version(self, obj):
        version = self.get_latest_version(obj)

        if version is None:
            return None

        return DocumentTemplateVersionSerializer(version).data

    def get_has_unpublished_changes(self, obj):
        membership = self.context["membership"]

        if not DocumentTemplatePermission.is_management(membership=membership):
            return None

        version = self.get_latest_version(obj)

        if version is None:
            return True

        return any([
            version.structure != obj.draft_structure,
            version.name != obj.name,
            version.description != obj.description,
            version.category != obj.category,
        ])


# Documents


class DocumentStrictSerializer(StrictSerializer):
    pass


class DocumentPeriodSerializer(DocumentStrictSerializer):

    period_start = serializers.DateField(required=False, allow_null=True)
    period_end = serializers.DateField(required=False, allow_null=True)

    def validate(self, attrs):
        start = attrs.get("period_start")
        end = attrs.get("period_end")

        if not self.partial and (start is None) != (end is None):
            raise serializers.ValidationError({
                "period_end": "Both reporting period dates are required.",
            })

        if end == date.max:
            raise serializers.ValidationError({
                "period_end": "End date is outside the supported range.",
            })

        if start is not None and end is not None and start > end:
            raise serializers.ValidationError({
                "period_end": "End date cannot be before start date.",
            })

        return attrs


class DocumentGenerateSerializer(DocumentPeriodSerializer):

    campaign_id = serializers.UUIDField()
    template_id = serializers.UUIDField()
    template_version_id = serializers.UUIDField(required=False, allow_null=True)

    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(max_length=20000, required=False, allow_blank=True)
    owner_id = serializers.UUIDField(required=False, allow_null=True)

    populate_placeholders = serializers.BooleanField(default=True)


class DocumentBlankSerializer(DocumentPeriodSerializer):

    campaign_id = serializers.UUIDField()
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(max_length=20000, required=False, allow_blank=True)

    category = serializers.ChoiceField(
        choices=DocumentTemplateCategory.choices,
        default=DocumentTemplateCategory.CUSTOM,
    )

    owner_id = serializers.UUIDField(required=False, allow_null=True)


class DocumentMetadataSerializer(DocumentPeriodSerializer):

    title = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(max_length=20000, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, required=False)
    owner_id = serializers.UUIDField(required=False)

    expected_revision = serializers.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        if not set(attrs) - {"expected_revision"}:
            raise serializers.ValidationError("At least one field is required.")

        return super().validate(attrs)


class DocumentDuplicateSerializer(DocumentStrictSerializer):

    title = serializers.CharField(max_length=255, required=False)


class DocumentStatusSerializer(DocumentStrictSerializer):

    status = serializers.ChoiceField(choices=DocumentStatus.choices)
    expected_revision = serializers.IntegerField(min_value=1, required=False)


class DocumentEmptySerializer(DocumentStrictSerializer):
    pass


class DocumentListFilterSerializer(DocumentStrictSerializer):

    campaign_id = serializers.UUIDField(required=False)
    template_id = serializers.UUIDField(required=False)
    owner_id = serializers.UUIDField(required=False)

    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, required=False)
    status = serializers.ChoiceField(choices=DocumentStatus.choices, required=False)

    period_start = serializers.DateField(required=False)
    period_end = serializers.DateField(required=False)

    created_from = serializers.DateField(required=False)
    created_to = serializers.DateField(required=False)

    search = serializers.CharField(max_length=255, required=False, allow_blank=True)
    is_archived = serializers.BooleanField(default=False)

    ordering = serializers.ChoiceField(
        choices=sorted(DocumentSelector.ORDERING_FIELDS),
        default="-created_at",
    )

    page = serializers.IntegerField(min_value=1, required=False)
    page_size = serializers.IntegerField(min_value=1, max_value=DOCUMENT_MAX_PAGE_SIZE, required=False)

    def validate(self, attrs):
        periods = (
            ("period_start", "period_end"),
            ("created_from", "created_to"),
        )

        for start_field, end_field in periods:
            start = attrs.get(start_field)
            end = attrs.get(end_field)

            if start is not None and end is not None and start > end:
                raise serializers.ValidationError({
                    end_field: "End date cannot be before start date.",
                })

        if attrs.get("created_to") == date.max:
            raise serializers.ValidationError({
                "created_to": "End date is outside the supported range.",
            })

        return attrs


class DocumentUserSerializer(serializers.Serializer):

    id = serializers.ReadOnlyField()
    email = serializers.EmailField(read_only=True)


class DocumentOwnerSerializer(serializers.Serializer):

    id = serializers.UUIDField(read_only=True)
    role = serializers.CharField(read_only=True)
    user = DocumentUserSerializer(read_only=True)


class DocumentTemplateReferenceSerializer(serializers.Serializer):

    id = serializers.UUIDField(read_only=True)
    template_id = serializers.UUIDField(read_only=True)
    version = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    category = serializers.CharField(read_only=True)
    published_at = serializers.DateTimeField(read_only=True)


class DocumentListOutputSerializer(serializers.ModelSerializer):

    workspace_id = serializers.UUIDField(source="campaign.workspace_id", read_only=True)
    campaign_id = serializers.UUIDField(read_only=True)
    campaign_name = serializers.CharField(source="campaign.name", read_only=True)

    template_version = DocumentTemplateReferenceSerializer(read_only=True, allow_null=True)

    owner = DocumentOwnerSerializer(read_only=True)
    created_by = DocumentUserSerializer(read_only=True)
    updated_by = DocumentUserSerializer(read_only=True)

    actions = serializers.SerializerMethodField()

    class Meta:
        model = Document

        fields = (
            "id", "workspace_id", "campaign_id", "campaign_name",
            "template_version", "title", "description", "category",
            "owner", "status", "period_start", "period_end",
            "created_by", "updated_by", "is_archived", "archived_at",
            "created_at", "updated_at", "revision", "actions",
        )

        read_only_fields = fields

    def get_actions(self, obj):
        return DocumentPermission.get_actions(
            membership=self.context["membership"], document=obj,
        )


class DocumentOutputSerializer(DocumentListOutputSerializer):

    class Meta(DocumentListOutputSerializer.Meta):
        fields = DocumentListOutputSerializer.Meta.fields + (
            "structure_snapshot",
            "content",
        )

        read_only_fields = fields


# Document generation


class DocumentGeneratedTableRowSerializer(serializers.Serializer):

    id = serializers.UUIDField()
    position = serializers.IntegerField(min_value=0)
    values = serializers.JSONField()


class DocumentGeneratedTableSerializer(serializers.Serializer):

    columns = serializers.ListField(child=serializers.DictField())
    settings = serializers.DictField()
    rows = DocumentGeneratedTableRowSerializer(many=True)


class DocumentGenerationPreviewSerializer(serializers.Serializer):

    workspace_id = serializers.UUIDField()
    campaign_id = serializers.UUIDField()
    template_id = serializers.UUIDField()
    template_version_id = serializers.UUIDField()
    template_version = serializers.IntegerField()

    title = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    category = serializers.CharField()
    owner_id = serializers.UUIDField()

    period_start = serializers.DateField(allow_null=True)
    period_end = serializers.DateField(allow_null=True)

    status = serializers.CharField()

    structure_snapshot = serializers.JSONField()
    content = serializers.JSONField()

    tables = serializers.DictField(
        child=DocumentGeneratedTableSerializer(),
    )

    resolved_placeholders = serializers.ListField(child=serializers.CharField())
    unresolved_placeholders = serializers.ListField(child=serializers.CharField())

    empty_fields = serializers.ListField(child=serializers.DictField())
    warnings = serializers.ListField(child=serializers.DictField())


# Document editing


class DocumentAwareDateTimeField(AwareDateTimeField):
    pass


class DocumentEditingInputSerializer(PayloadLimitedSerializer):

    max_payload_bytes = MAX_DOCUMENT_CONTENT_BYTES

    expected_updated_at = DocumentAwareDateTimeField()
    expected_revision = serializers.IntegerField(min_value=1, required=False)


class DocumentContentUpdateSerializer(DocumentEditingInputSerializer):

    sections = serializers.DictField(
        child=serializers.JSONField(allow_null=True),
        allow_empty=False,
    )

    def validate_sections(self, value):
        if len(value) > MAX_TEMPLATE_SECTIONS:
            raise serializers.ValidationError("Too many document sections.")

        return value


class DocumentSectionUpdateSerializer(DocumentEditingInputSerializer):

    value = serializers.JSONField(allow_null=True)


class DocumentSectionCreateSerializer(DocumentEditingInputSerializer):

    definition = serializers.DictField(allow_empty=False)
    position = serializers.IntegerField(min_value=0, max_value=MAX_TEMPLATE_SECTIONS, required=False, allow_null=True)


class DocumentSectionDefinitionSerializer(DocumentEditingInputSerializer):

    definition = serializers.DictField(allow_empty=False)
    confirm = serializers.BooleanField(default=False)


class DocumentSectionDeleteSerializer(DocumentEditingInputSerializer):

    confirm = serializers.BooleanField(default=False)


class DocumentSectionReorderSerializer(DocumentEditingInputSerializer):

    section_ids = UniqueListField(
        child=IdentifierField(),
        allow_empty=True,
        max_length=MAX_TEMPLATE_SECTIONS,
    )


class DocumentEditingOutputSerializer(serializers.Serializer):

    document_id = serializers.UUIDField()
    structure_snapshot = serializers.JSONField()
    content = serializers.JSONField()
    updated_at = serializers.DateTimeField()
    revision = serializers.IntegerField(required=False)
    changed = serializers.BooleanField()
    actions = serializers.DictField()


class DocumentValidationOutputSerializer(serializers.Serializer):

    document_id = serializers.UUIDField()
    updated_at = serializers.DateTimeField()
    revision = serializers.IntegerField(required=False)

    is_valid = serializers.BooleanField()
    is_complete = serializers.BooleanField()

    missing_sections = serializers.ListField(child=serializers.DictField())
    missing_fields = serializers.ListField(child=serializers.DictField())
    errors = serializers.ListField(child=serializers.CharField())


# Dynamic table outputs


class DocumentTableOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = DocumentTable

        fields = (
            "id", "section_id", "columns", "settings",
            "schema_revision", "created_at", "updated_at",
        )

        read_only_fields = fields


class DocumentTableRowOutputSerializer(serializers.ModelSerializer):

    class Meta:
        model = DocumentTableRow

        fields = (
            "id", "position", "values", "revision",
            "created_at", "updated_at",
        )

        read_only_fields = fields


# Dynamic table structure


class DocumentTableCreateSerializer(DocumentEditingInputSerializer):

    definition = serializers.DictField(allow_empty=False)

    position = serializers.IntegerField(
        min_value=0, max_value=MAX_TEMPLATE_SECTIONS,
        required=False, allow_null=True,
    )

    def validate_definition(self, value):
        if value.get("type") != DocumentSectionType.TABLE:
            raise serializers.ValidationError("A table section definition is required.")

        try:
            DocumentTemplateValidator.validate_section(
                value, "definition",
            )

        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc

        return value


class DocumentTableMutationSerializer(PayloadLimitedSerializer):

    max_payload_bytes = MAX_TABLE_MUTATION_BYTES

    expected_schema_revision = serializers.IntegerField(min_value=1)


class DocumentTableDeleteSerializer(DocumentTableMutationSerializer):

    expected_updated_at = DocumentAwareDateTimeField()
    expected_revision = serializers.IntegerField(min_value=1, required=False)
    confirm = serializers.BooleanField(default=False)


class DocumentTableColumnsUpdateSerializer(DocumentTableMutationSerializer):

    columns = serializers.ListField(
        child=serializers.DictField(allow_empty=False),
        allow_empty=False,
        max_length=MAX_TABLE_COLUMNS,
    )

    settings = serializers.DictField(required=False)
    confirm = serializers.BooleanField(default=False)

    def validate(self, attrs):
        columns = attrs["columns"]
        settings = attrs.get("settings")

        try:
            DocumentTableValidator.validate_columns(
                columns=columns,
                settings=settings,
                require_formulas=settings is not None,
            )

        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "columns": exc.messages,
            }) from exc

        return attrs


# Dynamic table rows


class DocumentTableRowsCreateSerializer(DocumentTableMutationSerializer):

    rows = serializers.ListField(
        child=serializers.DictField(
            child=serializers.JSONField(allow_null=True),
        ),
        allow_empty=False,
        max_length=MAX_TABLE_BULK_ROWS,
    )

    def validate_rows(self, rows):
        if sum(len(row) for row in rows) > MAX_TABLE_BULK_CELLS:
            raise serializers.ValidationError("Too many cells.")

        if any(len(row) > MAX_TABLE_COLUMNS for row in rows):
            raise serializers.ValidationError("Too many cells in a row.")

        return rows


class DocumentTableRowDeleteSerializer(DocumentTableMutationSerializer):

    expected_revision = serializers.IntegerField(min_value=1)


class DocumentTableRowUpdateSerializer(DocumentTableRowDeleteSerializer):

    values = serializers.DictField(
        child=serializers.JSONField(allow_null=True),
        allow_empty=False,
    )

    def validate_values(self, value):
        if len(value) > MAX_TABLE_COLUMNS:
            raise serializers.ValidationError("Too many cells in a row.")

        return value


class DocumentTableRowDuplicateSerializer(DocumentTableRowDeleteSerializer):

    position = serializers.IntegerField(
        min_value=0,
        max_value=MAX_DOCUMENT_TABLE_ROWS,
        required=False,
    )


class DocumentTableRowReferenceSerializer(StrictSerializer):

    row_id = serializers.UUIDField()
    expected_revision = serializers.IntegerField(min_value=1)


class DocumentTableBulkRowUpdateSerializer(DocumentTableRowReferenceSerializer):

    values = serializers.DictField(
        child=serializers.JSONField(allow_null=True),
        allow_empty=False,
    )

    def validate_values(self, value):
        if len(value) > MAX_TABLE_COLUMNS:
            raise serializers.ValidationError("Too many cells in a row.")

        return value


class DocumentTableBulkMutationSerializer(DocumentTableMutationSerializer):

    @staticmethod
    def validate_unique_rows(rows):
        row_ids = [row["row_id"] for row in rows]

        if len(row_ids) != len(set(row_ids)):
            raise serializers.ValidationError("Duplicate row identifiers.")

        return rows


class DocumentTableBulkUpdateSerializer(DocumentTableBulkMutationSerializer):

    rows = DocumentTableBulkRowUpdateSerializer(
        many=True,
        allow_empty=False,
        max_length=MAX_TABLE_BULK_ROWS,
    )

    def validate_rows(self, rows):
        self.validate_unique_rows(rows)

        if sum(len(row["values"]) for row in rows) > MAX_TABLE_BULK_CELLS:
            raise serializers.ValidationError("Too many cells.")

        return rows


class DocumentTableBulkDeleteSerializer(DocumentTableBulkMutationSerializer):

    rows = DocumentTableRowReferenceSerializer(
        many=True,
        allow_empty=False,
        max_length=MAX_TABLE_BULK_ROWS,
    )

    def validate_rows(self, rows):
        return self.validate_unique_rows(rows)


class DocumentTableRowsReorderSerializer(DocumentTableBulkMutationSerializer):

    rows = DocumentTableRowReferenceSerializer(
        many=True,
        allow_empty=False,
        max_length=MAX_DOCUMENT_TABLE_ROWS,
    )

    def validate_rows(self, rows):
        return self.validate_unique_rows(rows)


class DocumentTablePasteSerializer(DocumentTableBulkUpdateSerializer):
    pass


# Dynamic table filters and sorting


class DocumentTableFilterSerializer(StrictSerializer):

    column_id = IdentifierField()
    operator = serializers.ChoiceField(choices=TableFilterOperator.choices)
    value = serializers.JSONField(required=False, allow_null=True)

    def validate(self, attrs):
        operator = attrs["operator"]
        value = attrs.get("value")

        if operator in {
            TableFilterOperator.IS_EMPTY,
            TableFilterOperator.IS_NOT_EMPTY,
        }:
            if value is not None:
                raise serializers.ValidationError({
                    "value": "This operator does not accept a value.",
                })

            attrs.pop("value", None)
            return attrs

        if "value" not in attrs or value is None:
            raise serializers.ValidationError({
                "value": "This field is required for the selected operator.",
            })

        if operator == TableFilterOperator.BETWEEN:
            if not isinstance(value, list) or len(value) != 2:
                raise serializers.ValidationError({
                    "value": "Between requires exactly two values.",
                })

            if any(item is None for item in value):
                raise serializers.ValidationError({
                    "value": "Between values cannot be null.",
                })

        elif operator == TableFilterOperator.IN:
            if not isinstance(value, list) or not 1 <= len(value) <= 100:
                raise serializers.ValidationError({
                    "value": "In requires between 1 and 100 values.",
                })

            if any(item is None for item in value):
                raise serializers.ValidationError({
                    "value": "In values cannot be null.",
                })

        elif operator in {
            TableFilterOperator.CONTAINS,
            TableFilterOperator.STARTS_WITH,
            TableFilterOperator.ENDS_WITH,
        }:
            if not isinstance(value, str) or not value.strip():
                raise serializers.ValidationError({
                    "value": "A non-empty string is required.",
                })

            if len(value) > 255:
                raise serializers.ValidationError({
                    "value": "Search value is too long.",
                })

        return attrs


class DocumentTableSortSerializer(StrictSerializer):

    column_id = IdentifierField()

    direction = serializers.ChoiceField(
        choices=TableSortDirection.choices,
        default=TableSortDirection.ASC,
    )


class DocumentTableQuerySerializer(PayloadLimitedSerializer):

    max_payload_bytes = MAX_TABLE_MUTATION_BYTES

    filters = DocumentTableFilterSerializer(
        many=True, required=False,
        max_length=MAX_TABLE_FILTERS,
    )

    sorting = DocumentTableSortSerializer(
        many=True, required=False,
        max_length=MAX_TABLE_SORT_FIELDS,
    )

    search = serializers.CharField(
        max_length=255, required=False, allow_blank=True,
    )

    page = serializers.IntegerField(min_value=1, required=False)

    page_size = serializers.IntegerField(
        min_value=1, max_value=TABLE_MAX_PAGE_SIZE,
        required=False,
    )

    def validate_sorting(self, sorting):
        column_ids = [item["column_id"] for item in sorting]

        if len(column_ids) != len(set(column_ids)):
            raise serializers.ValidationError("Duplicate sorting columns.")

        return sorting


class DocumentTableRowListFilterSerializer(DocumentTableQuerySerializer):
    pass


# Dynamic table aggregations


class DocumentTableAggregationItemSerializer(StrictSerializer):

    column_id = IdentifierField()
    operation = serializers.ChoiceField(choices=TableAggregationType.choices)


class DocumentTableAggregationSerializer(PayloadLimitedSerializer):

    max_payload_bytes = MAX_TABLE_MUTATION_BYTES

    aggregations = DocumentTableAggregationItemSerializer(
        many=True,
        allow_empty=False,
        max_length=MAX_TABLE_COLUMNS,
    )

    filters = DocumentTableFilterSerializer(
        many=True,
        required=False,
        max_length=MAX_TABLE_FILTERS,
    )

    search = serializers.CharField(
        max_length=255, required=False, allow_blank=True,
    )

    def validate_aggregations(self, aggregations):
        keys = [
            (item["column_id"], item["operation"])
            for item in aggregations
        ]

        if len(keys) != len(set(keys)):
            raise serializers.ValidationError("Duplicate aggregation definitions.")

        return aggregations


class DocumentTableAggregationOutputSerializer(serializers.Serializer):

    column_id = serializers.CharField()
    operation = serializers.ChoiceField(choices=TableAggregationType.choices)
    value = serializers.JSONField(allow_null=True)


# Dynamic table preferences


class DocumentTablePreferenceSerializer(PayloadLimitedSerializer):

    max_payload_bytes = MAX_TABLE_MUTATION_BYTES

    visible_columns = UniqueListField(
        child=IdentifierField(),
        required=False,
        allow_empty=True,
        max_length=MAX_TABLE_COLUMNS,
    )

    column_order = UniqueListField(
        child=IdentifierField(),
        required=False,
        allow_empty=True,
        max_length=MAX_TABLE_COLUMNS,
    )

    column_widths = serializers.DictField(
        child=serializers.IntegerField(
            min_value=TABLE_MIN_COLUMN_WIDTH,
            max_value=TABLE_MAX_COLUMN_WIDTH,
        ),
        required=False,
    )

    sorting = DocumentTableSortSerializer(
        many=True,
        required=False,
        max_length=MAX_TABLE_SORT_FIELDS,
    )

    filters = DocumentTableFilterSerializer(
        many=True,
        required=False,
        max_length=MAX_TABLE_FILTERS,
    )

    page_size = serializers.IntegerField(
        min_value=1,
        max_value=TABLE_MAX_PAGE_SIZE,
        required=False,
    )

    def validate_column_widths(self, widths):
        if len(widths) > MAX_TABLE_COLUMNS:
            raise serializers.ValidationError("Too many column widths.")

        identifier = IdentifierField()

        for column_id in widths:
            identifier.run_validation(column_id)

        return widths

    def validate_sorting(self, sorting):
        column_ids = [item["column_id"] for item in sorting]

        if len(column_ids) != len(set(column_ids)):
            raise serializers.ValidationError("Duplicate sorting columns.")

        return sorting

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one preference is required.")

        return attrs


class DocumentTablePreferenceOutputSerializer(serializers.ModelSerializer):

    table_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = DocumentTablePreference

        fields = (
            "table_id",
            "visible_columns",
            "column_order",
            "column_widths",
            "sorting",
            "filters",
            "page_size",
        )

        read_only_fields = fields


class TableColumnIdentifierField(serializers.RegexField):
    def __init__(self, **kwargs):
        super().__init__(regex=r"^[a-z][a-z0-9_-]{0,99}$", **kwargs)


class DocumentTableBulkRowDeleteItemSerializer(StrictSerializer):
    row_id = serializers.UUIDField()
    expected_revision = serializers.IntegerField(min_value=1)


class DocumentTableBulkRowUpdateItemSerializer(DocumentTableBulkRowDeleteItemSerializer):
    values = serializers.DictField(child=serializers.JSONField(allow_null=True), allow_empty=False)


class DocumentTableBulkDeleteSerializer(DocumentTableMutationSerializer):
    rows = DocumentTableBulkRowDeleteItemSerializer(many=True, allow_empty=False, max_length=MAX_TABLE_BULK_ROWS)

    def validate_rows(self, rows):
        ids = [row["row_id"] for row in rows]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Duplicate row identifiers.")
        return rows


class DocumentTableBulkUpdateSerializer(DocumentTableBulkDeleteSerializer):
    rows = DocumentTableBulkRowUpdateItemSerializer(many=True, allow_empty=False, max_length=MAX_TABLE_BULK_ROWS)

    def validate_rows(self, rows):
        rows = super().validate_rows(rows)
        if sum(len(row["values"]) for row in rows) > MAX_TABLE_BULK_CELLS:
            raise serializers.ValidationError("Too many cells.")
        return rows


class DocumentTableFilterSerializer(StrictSerializer):
    column_id = TableColumnIdentifierField()
    operator = serializers.ChoiceField(choices=TableFilterOperator.choices)
    value = serializers.JSONField(required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["operator"] in {"is_empty", "is_not_empty"}:
            if "value" in attrs:
                raise serializers.ValidationError({"value": "This operator does not accept a value."})
        elif "value" not in attrs:
            raise serializers.ValidationError({"value": "This operator requires a value."})
        elif attrs["operator"] in {"between", "in"}:
            value = attrs["value"]
            if not isinstance(value, list) or not value or len(value) > MAX_TABLE_BULK_ROWS or (attrs["operator"] == "between" and len(value) != 2):
                raise serializers.ValidationError({"value": "Invalid operand list."})
        return attrs


class DocumentTableSortSerializer(StrictSerializer):
    column_id = TableColumnIdentifierField()
    direction = serializers.ChoiceField(choices=("asc", "desc"), default="asc")


class DocumentTableQuerySerializer(StrictSerializer):
    filters = DocumentTableFilterSerializer(many=True, required=False, max_length=MAX_TABLE_FILTERS)
    sorting = DocumentTableSortSerializer(many=True, required=False, max_length=MAX_TABLE_SORT_FIELDS)
    search = serializers.CharField(required=False, allow_blank=True, max_length=255)
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=TABLE_MAX_PAGE_SIZE)

    def validate_sorting(self, sorting):
        ids = [item["column_id"] for item in sorting]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Duplicate sort columns.")
        return sorting


class DocumentTableAggregationItemSerializer(StrictSerializer):
    column_id = TableColumnIdentifierField()
    operation = serializers.ChoiceField(choices=TableAggregationType.choices)


class DocumentTableAggregationSerializer(StrictSerializer):
    aggregations = DocumentTableAggregationItemSerializer(many=True, allow_empty=False, max_length=MAX_TABLE_COLUMNS)
    filters = DocumentTableFilterSerializer(many=True, required=False, max_length=MAX_TABLE_FILTERS)
    search = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate_aggregations(self, items):
        keys = [(item["column_id"], item["operation"]) for item in items]
        if len(keys) != len(set(keys)):
            raise serializers.ValidationError("Duplicate aggregations.")
        return items


class DocumentTableCreateSerializer(DocumentEditingInputSerializer):
    definition = serializers.DictField(allow_empty=False)
    position = serializers.IntegerField(required=False, min_value=0, allow_null=True)

    def validate_definition(self, definition):
        try:
            DocumentTemplateValidator.validate_section(definition, "section")
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        if definition.get("type") != "table":
            raise serializers.ValidationError("Expected a table section.")
        return definition


class DocumentTableDeleteSerializer(DocumentTableMutationSerializer):
    confirm = serializers.BooleanField(default=False)


class DocumentTableColumnsUpdateSerializer(DocumentTableMutationSerializer):
    columns = serializers.ListField(child=serializers.DictField(allow_empty=False), allow_empty=False, max_length=MAX_TABLE_COLUMNS)
    confirm = serializers.BooleanField(default=False)


class DocumentTableRowDuplicateSerializer(DocumentTableRowDeleteSerializer):
    pass


class DocumentTableRowsReorderSerializer(DocumentTableMutationSerializer):
    rows = DocumentTableBulkRowDeleteItemSerializer(many=True, allow_empty=False, max_length=MAX_DOCUMENT_TABLE_ROWS)

    def validate_rows(self, rows):
        ids = [row["row_id"] for row in rows]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Duplicate row identifiers.")
        return rows


class DocumentTablePasteSerializer(DocumentTableBulkUpdateSerializer):
    pass


class DocumentTablePreferenceSerializer(StrictSerializer):
    visible_columns = serializers.ListField(child=TableColumnIdentifierField(), required=False, max_length=MAX_TABLE_COLUMNS)
    column_order = serializers.ListField(child=TableColumnIdentifierField(), required=False, max_length=MAX_TABLE_COLUMNS)
    column_widths = serializers.DictField(child=serializers.IntegerField(min_value=TABLE_MIN_COLUMN_WIDTH, max_value=TABLE_MAX_COLUMN_WIDTH), required=False)
    sorting = DocumentTableSortSerializer(many=True, required=False, max_length=MAX_TABLE_SORT_FIELDS)
    filters = DocumentTableFilterSerializer(many=True, required=False, max_length=MAX_TABLE_FILTERS)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=TABLE_MAX_PAGE_SIZE)

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one preference is required.")
        for key in ("visible_columns", "column_order"):
            values = attrs.get(key, [])
            if len(values) != len(set(values)):
                raise serializers.ValidationError({key: "Duplicate column identifiers."})
        widths = attrs.get("column_widths", {})
        if len(widths) > MAX_TABLE_COLUMNS:
            raise serializers.ValidationError({"column_widths": "Too many columns."})
        for key in widths:
            TableColumnIdentifierField().run_validation(key)
        if "sorting" in attrs:
            DocumentTableQuerySerializer().validate_sorting(attrs["sorting"])
        return attrs


class DocumentTablePreferenceOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentTablePreference
        fields = ("visible_columns", "column_order", "column_widths", "sorting", "filters", "page_size")
        read_only_fields = fields