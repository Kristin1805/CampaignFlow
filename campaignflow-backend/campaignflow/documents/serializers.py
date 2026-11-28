import json
from datetime import date, datetime
from campaignflow.documents.constants import (MAX_DOCUMENT_CONTENT_BYTES, MAX_TEMPLATE_SECTIONS, MAX_TABLE_MUTATION_BYTES, MAX_TABLE_BULK_ROWS, MAX_TABLE_BULK_CELLS, MAX_TABLE_COLUMNS, MAX_TABLE_FILTERS, MAX_TABLE_SORT_FIELDS, TABLE_MAX_PAGE_SIZE, DOCUMENT_MAX_PAGE_SIZE, TABLE_MIN_COLUMN_WIDTH, TABLE_MAX_COLUMN_WIDTH, MAX_DOCUMENT_TABLE_ROWS)
from campaignflow.documents.models import DocumentTable, DocumentTableRow, DocumentTablePreference
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.dateparse import parse_datetime

from rest_framework import serializers

from campaignflow.documents.constants import (
    TEMPLATE_ORDERING_FIELDS,
    DOCUMENT_TEMPLATE_MAX_PAGE_SIZE,
)
from campaignflow.documents.enums import (
    DocumentTemplateCategory,
    DocumentTemplateStatus, TableFilterOperator, TableAggregationType,
)
from campaignflow.documents.models import DocumentTemplate, DocumentTemplateVersion
from campaignflow.documents.permissions import DocumentTemplatePermission
from campaignflow.documents.selectors import DocumentTemplateSelector
from campaignflow.documents.validators import DocumentTemplateValidator


class StrictSerializer(serializers.Serializer):

    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError("Expected an object.")
        if isinstance(data, dict):
            unknown_fields = set(data) - set(self.fields)

            if unknown_fields:
                raise serializers.ValidationError({ field: "Unknown field." for field in sorted(unknown_fields) })

        return super().to_internal_value(data)


class AwareDateTimeField(serializers.DateTimeField):

    def to_internal_value(self, value):
        if isinstance(value, str):
            try:
                parsed = parse_datetime(value)
            except (ValueError, TypeError, OverflowError):
                parsed = None

            if parsed is None or parsed.utcoffset() is None:
                raise serializers.ValidationError("A timezone-aware ISO datetime is required.")

        elif not isinstance(value, datetime) or value.utcoffset() is None:
            raise serializers.ValidationError("Timezone information is required.")

        return super().to_internal_value(value)


class TemplateStructureField(serializers.JSONField):

    def to_internal_value(self, data):
        value = super().to_internal_value(data)

        try:
            DocumentTemplateValidator.validate(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        return value


class DocumentTemplateCreateSerializer(StrictSerializer):
    name = serializers.CharField(max_length=255)
    code = serializers.SlugField(max_length=100)
    description = serializers.CharField(max_length=10000, required=False, allow_blank=True)
    category = serializers.ChoiceField(
        choices=DocumentTemplateCategory.choices,
        required=False,
        default=DocumentTemplateCategory.CUSTOM,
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

    search = serializers.CharField(max_length=255, required=False)
    ordering = serializers.ChoiceField(choices=TEMPLATE_ORDERING_FIELDS, required=False, default="name")

    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=DOCUMENT_TEMPLATE_MAX_PAGE_SIZE)

    def validate(self, attrs):
        status = attrs.get("status")
        is_archived = attrs.get("is_archived")

        if status == DocumentTemplateStatus.ARCHIVED:
            if is_archived is False:
                raise serializers.ValidationError({ "status": "Conflicting archive filters.", })

            attrs["is_archived"] = True

        elif status in {
            DocumentTemplateStatus.DRAFT,
            DocumentTemplateStatus.PUBLISHED,
        } and is_archived is True:
            raise serializers.ValidationError({ "status": "Conflicting archive filters.", })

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

    def get_actions(self, obj):
        return DocumentTemplatePermission.get_actions(membership=self.context["membership"], template=obj)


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


class DocumentTemplateVersionSerializer(DocumentTemplateVersionListSerializer):

    class Meta(DocumentTemplateVersionListSerializer.Meta):
        fields = DocumentTemplateVersionListSerializer.Meta.fields + ("structure",)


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

    def get_latest_version(self, obj):
        if not hasattr(self, "_latest_versions"):
            self._latest_versions = {}

        if obj.id not in self._latest_versions:
            self._latest_versions[obj.id] = DocumentTemplateSelector.get_latest_version(template=obj)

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
        if not DocumentTemplatePermission.is_management(membership=self.context["membership"]):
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

from campaignflow.documents.enums import DocumentStatus
from campaignflow.documents.models import Document
from campaignflow.documents.permissions import DocumentPermission
from campaignflow.documents.selectors import DocumentSelector


class DocumentStrictSerializer(StrictSerializer):
    pass


class DocumentPeriodSerializer(DocumentStrictSerializer):

    period_start = serializers.DateField(required=False, allow_null=True)

    period_end = serializers.DateField(required=False, allow_null=True)

    def validate(self, attrs):
        start = attrs.get("period_start")
        end = attrs.get("period_end")

        if not self.partial and bool(start) != bool(end):
            raise serializers.ValidationError({ "period_end": "Both reporting period dates are required.", })

        if end == date.max:
            raise serializers.ValidationError({"period_end": "End date is outside the supported range."})

        if start and end and start > end:
            raise serializers.ValidationError({ "period_end": "End date cannot be before start date.", })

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

    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, default=DocumentTemplateCategory.CUSTOM)

    owner_id = serializers.UUIDField(required=False, allow_null=True)


class DocumentMetadataSerializer(DocumentPeriodSerializer):

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError("At least one field is required.")
        return super().validate(attrs)

    title = serializers.CharField(max_length=255, required=False)

    description = serializers.CharField(max_length=20000, required=False, allow_blank=True)

    category = serializers.ChoiceField(choices=DocumentTemplateCategory.choices, required=False)

    owner_id = serializers.UUIDField(required=False)


class DocumentDuplicateSerializer(DocumentStrictSerializer):

    title = serializers.CharField(max_length=255, required=False)


class DocumentStatusSerializer(DocumentStrictSerializer):

    status = serializers.ChoiceField(choices=DocumentStatus.choices)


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

    ordering = serializers.ChoiceField(choices=sorted(DocumentSelector.ORDERING_FIELDS), default="-created_at")

    page = serializers.IntegerField(min_value=1, required=False)

    page_size = serializers.IntegerField(min_value=1, max_value=DOCUMENT_MAX_PAGE_SIZE, required=False)

    def validate(self, attrs):
        periods = [
            ("period_start", "period_end"),
            ("created_from", "created_to"),
        ]

        for start_field, end_field in periods:
            start = attrs.get(start_field)
            end = attrs.get(end_field)

            if start and end and start > end:
                raise serializers.ValidationError({ end_field: "End date cannot be before start date.", })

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

    template_version = DocumentTemplateReferenceSerializer(read_only=True)

    owner = DocumentOwnerSerializer(read_only=True)
    created_by = DocumentUserSerializer(read_only=True)
    updated_by = DocumentUserSerializer(read_only=True)

    actions = serializers.SerializerMethodField()

    class Meta:
        model = Document

        fields = [
            "id",
            "workspace_id",
            "campaign_id",
            "campaign_name",
            "template_version",
            "title",
            "description",
            "category",
            "owner",
            "status",
            "period_start",
            "period_end",
            "created_by",
            "updated_by",
            "is_archived",
            "archived_at",
            "created_at",
            "updated_at",
            "revision",
            "actions",
        ]

    def get_actions(self, obj):
        return DocumentPermission.get_actions(membership=self.context["membership"], document=obj)


class DocumentOutputSerializer(DocumentListOutputSerializer):

    class Meta(DocumentListOutputSerializer.Meta):

        fields = [
            *DocumentListOutputSerializer.Meta.fields,
            "structure_snapshot",
            "content",
        ]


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

    tables = serializers.JSONField()

    resolved_placeholders = serializers.ListField(child=serializers.CharField())

    unresolved_placeholders = serializers.ListField(child=serializers.CharField())

    empty_fields = serializers.ListField(child=serializers.DictField())

    warnings = serializers.ListField(child=serializers.DictField())

class DocumentAwareDateTimeField(AwareDateTimeField):
    pass


class DocumentEditingInputSerializer(DocumentStrictSerializer):

    expected_updated_at = DocumentAwareDateTimeField()

    def to_internal_value(self, data):
        try:
            encoded = json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError, UnicodeError, RecursionError):
            raise serializers.ValidationError("Invalid JSON payload.")

        if len(encoded) > MAX_DOCUMENT_CONTENT_BYTES:
            raise serializers.ValidationError("Document payload exceeds the maximum allowed size.")

        return super().to_internal_value(data)


class DocumentContentUpdateSerializer(DocumentEditingInputSerializer):

    sections = serializers.DictField(child=serializers.JSONField(allow_null=True), allow_empty=False)

    def validate_sections(self, value):
        if len(value) > MAX_TEMPLATE_SECTIONS:
            raise serializers.ValidationError("Too many document sections.")

        return value


class DocumentSectionUpdateSerializer(DocumentEditingInputSerializer):

    value = serializers.JSONField(allow_null=True)


class DocumentSectionCreateSerializer(DocumentEditingInputSerializer):

    definition = serializers.DictField(allow_empty=False)

    position = serializers.IntegerField(min_value=0, required=False, allow_null=True)


class DocumentSectionDefinitionSerializer(DocumentEditingInputSerializer):

    definition = serializers.DictField(allow_empty=False)

    confirm = serializers.BooleanField(default=False)


class DocumentSectionDeleteSerializer(DocumentEditingInputSerializer):

    confirm = serializers.BooleanField(default=False)


class DocumentSectionReorderSerializer(DocumentEditingInputSerializer):

    section_ids = serializers.ListField(
        child=serializers.RegexField(regex=r"^[a-z][a-z0-9_-]{0,99}$"),
        allow_empty=True,
        max_length=MAX_TEMPLATE_SECTIONS,
    )

    def validate_section_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Duplicate section identifiers.")

        return value


class DocumentEditingOutputSerializer(serializers.Serializer):

    document_id = serializers.UUIDField()
    structure_snapshot = serializers.JSONField()
    content = serializers.JSONField()
    updated_at = serializers.DateTimeField()
    changed = serializers.BooleanField()
    actions = serializers.DictField()


class DocumentValidationOutputSerializer(serializers.Serializer):

    document_id = serializers.UUIDField()
    updated_at = serializers.DateTimeField()

    is_valid = serializers.BooleanField()
    is_complete = serializers.BooleanField()

    missing_sections = serializers.ListField(child=serializers.DictField())

    missing_fields = serializers.ListField(child=serializers.DictField())

    errors = serializers.ListField(child=serializers.CharField())

class DocumentTableOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentTable
        fields = ("id", "section_id", "columns", "settings", "schema_revision", "created_at", "updated_at")


class DocumentTableRowOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentTableRow
        fields = ("id", "position", "values", "revision", "created_at", "updated_at")


class DocumentTableMutationSerializer(DocumentStrictSerializer):
    expected_schema_revision = serializers.IntegerField(min_value=1)

    def to_internal_value(self, data):
        try:
            size = len(json.dumps(data, allow_nan=False, ensure_ascii=False).encode("utf-8"))
        except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
            raise serializers.ValidationError("Invalid JSON payload.") from exc
        if size > MAX_TABLE_MUTATION_BYTES:
            raise serializers.ValidationError("Payload exceeds the maximum allowed size.")
        return super().to_internal_value(data)


class DocumentTableRowsCreateSerializer(DocumentTableMutationSerializer):
    rows = serializers.ListField(child=serializers.DictField(child=serializers.JSONField(allow_null=True)), allow_empty=False, max_length=MAX_TABLE_BULK_ROWS)


    def validate_rows(self, rows):
        if sum(len(row) for row in rows) > MAX_TABLE_BULK_CELLS:
            raise serializers.ValidationError("Too many cells.")
        return rows


class DocumentTableRowDeleteSerializer(DocumentTableMutationSerializer):
    expected_revision = serializers.IntegerField(min_value=1)


class DocumentTableRowUpdateSerializer(DocumentTableRowDeleteSerializer):
    values = serializers.DictField(child=serializers.JSONField(allow_null=True), allow_empty=False)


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