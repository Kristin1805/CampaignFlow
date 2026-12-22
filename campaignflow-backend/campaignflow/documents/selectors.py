from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Value, DecimalField, DateField, DateTimeField, BooleanField, JSONField, Count, Sum, Avg, Min, Max
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast, NullIf
from django.db.models.lookups import Exact, IsNull
from rest_framework.exceptions import ValidationError
from campaignflow.content.models import ContentItem
from campaignflow.documents.constants import TABLE_NUMERIC_FIELD_TYPES, TABLE_DECIMAL_PLACES
from campaignflow.documents.enums import DocumentFieldType, TableFilterOperator, TableReferenceType
from campaignflow.documents.models import DocumentTable, DocumentTableRow, DocumentTablePreference
from campaignflow.documents.validators import DocumentTemplateValidator, DocumentTableValidator

from campaignflow.documents.models import TaskAttachment
from campaignflow.tasks.models import Task
from django.db.models import Q, Exists, OuterRef, Subquery
from rest_framework.exceptions import NotFound

from campaignflow.documents.constants import TEMPLATE_ORDERING_FIELDS, DOCUMENT_VERSION_DEFAULT_ORDERING, DOCUMENT_VERSION_ORDERING_FIELDS, DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE
from campaignflow.documents.exceptions import DocumentVersionNotFound
from campaignflow.documents.enums import DocumentTemplateStatus, DocumentVersionStorageType
from campaignflow.campaigns.models import Campaign
from campaignflow.documents.models import (
    Document,
    DocumentTemplate,
    DocumentTemplateVersion, DocumentVersion, DocumentVersionChange, DocumentVersionSnapshot, DocumentVersionSnapshotTable, DocumentVersionSnapshotRow,
)
from campaignflow.organization.models import WorkspaceMember


class TaskAttachmentSelector:
    @staticmethod
    def get_task(*, workspace, task_id, include_archived=False):
        queryset = Task.objects.filter(id=task_id, campaign__workspace=workspace)
        if not include_archived:
            queryset = queryset.filter(campaign__is_archived=False)
        return queryset.select_related("campaign").first()

    @staticmethod
    def get_attachments(*, workspace, task_id):
        return TaskAttachment.objects.filter(
            task_id=task_id, task__campaign__workspace=workspace, is_deleted=False
        ).select_related("uploaded_by").order_by("-created_at", "-id")

    @staticmethod
    def get_attachment(*, workspace, task_id, attachment_id, for_update=False):
        queryset = TaskAttachment.objects.filter(
            id=attachment_id, task_id=task_id, task__campaign__workspace=workspace, is_deleted=False
        ).select_related("task__campaign", "uploaded_by")
        if for_update:
            queryset = queryset.select_for_update(of=("self",))
        return queryset.first()


class DocumentTemplateSelector:

    @staticmethod
    def get_base_queryset(*, workspace):
        return DocumentTemplate.objects.filter(workspace=workspace)

    @classmethod
    def get_templates(cls, *, workspace, filters=None, is_management=False):
        filters = filters or {}
        queryset = cls.get_base_queryset(workspace=workspace)

        if not is_management:
            queryset = queryset.filter(is_archived=False, latest_version__gt=0)

        else:
            queryset = queryset.filter(
                is_archived=filters.get("is_archived", False),
            )

        if filters.get("category"):
            queryset = queryset.filter(category=filters["category"])

        if filters.get("is_system") is not None:
            queryset = queryset.filter(is_system=filters["is_system"])

        status = filters.get("status")

        if status == DocumentTemplateStatus.DRAFT:
            queryset = queryset.filter(is_archived=False, latest_version=0)

        elif status == DocumentTemplateStatus.PUBLISHED:
            queryset = queryset.filter(is_archived=False, latest_version__gt=0)

        elif status == DocumentTemplateStatus.ARCHIVED:
            queryset = queryset.filter(is_archived=True)

        search = filters.get("search")

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(description__icontains=search)
                | Q(code__icontains=search)
            )

        ordering = filters.get("ordering", "name")

        if ordering not in TEMPLATE_ORDERING_FIELDS:
            ordering = "name"

        return queryset.defer("draft_structure").order_by(ordering, "id")

    @classmethod
    def get_by_id(cls, *, workspace, template_id, include_archived=False, lock=False):
        queryset = cls.get_base_queryset(workspace=workspace)

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        template = queryset.filter(id=template_id).first()

        if template is None:
            raise NotFound("Document template not found.")

        return template

    @staticmethod
    def get_versions(*, template):
        return DocumentTemplateVersion.objects.filter(
            template=template,
        ).select_related("published_by").defer("structure").order_by("-version")

    @staticmethod
    def get_version(*, template, version_id):
        version = DocumentTemplateVersion.objects.filter(
            template=template, id=version_id,
        ).select_related("published_by").first()

        if version is None:
            raise NotFound("Document template version not found.")

        return version

    @staticmethod
    def get_latest_version(*, template):
        return DocumentTemplateVersion.objects.filter(
            template=template, version=template.latest_version,
        ).select_related("published_by").first()


class DocumentSelector:

    ORDERING_FIELDS = {
        "title", "-title",
        "created_at", "-created_at",
        "updated_at", "-updated_at",
        "status", "-status",
        "category", "-category",
    }

    @staticmethod
    def get_campaign(*, workspace, campaign_id, lock=False):
        queryset = Campaign.objects.filter(
            id=campaign_id,
            workspace=workspace,
            is_archived=False,
        )

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.select_related("workspace").first()

    @staticmethod
    def get_base_queryset(*, workspace):
        return Document.objects.filter(
            campaign__workspace=workspace,
            campaign__is_archived=False,
        ).select_related(
            "campaign",
            "campaign__workspace",
            "template_version",
            "template_version__template",
            "owner",
            "owner__user",
            "created_by",
            "updated_by",
        )

    @classmethod
    def get_by_id(cls, *, workspace, document_id, include_archived=False, lock=False):
        queryset = cls.get_base_queryset(workspace=workspace).filter(
            id=document_id,
        )

        if not include_archived:
            queryset = queryset.filter(is_archived=False)

        if lock:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_documents(cls, *, workspace, filters=None):
        filters = filters or {}

        queryset = cls.get_base_queryset(workspace=workspace).filter(
            is_archived=filters.get("is_archived", False),
        )

        filter_fields = {
            "campaign_id": "campaign_id",
            "template_id": "template_version__template_id",
            "category": "category",
            "status": "status",
            "owner_id": "owner_id",
        }

        for key, field in filter_fields.items():
            if filters.get(key) is not None:
                queryset = queryset.filter(**{field: filters[key]})

        if filters.get("search"):
            search = filters["search"]

            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
            )

        if filters.get("period_start"):
            queryset = queryset.filter(
                period_end__gte=filters["period_start"],
            )

        if filters.get("period_end"):
            queryset = queryset.filter(
                period_start__lte=filters["period_end"],
            )

        if filters.get("created_from"):
            queryset = queryset.filter(
                created_at__gte=datetime.combine(filters["created_from"], time.min, tzinfo=ZoneInfo(workspace.timezone)),
            )

        if filters.get("created_to") and filters["created_to"] != date.max:
            queryset = queryset.filter(
                created_at__lt=datetime.combine(filters["created_to"] + timedelta(days=1), time.min, tzinfo=ZoneInfo(workspace.timezone)),
            )

        ordering = filters.get("ordering", "-created_at")

        if ordering not in cls.ORDERING_FIELDS:
            ordering = "-created_at"

        return queryset.defer("content", "structure_snapshot", "template_version__structure", "template_version__template__draft_structure").order_by(ordering, "id")

    @classmethod
    def get_approval_target(cls, *, workspace, document_id, lock=False):
        """Retrieve an active target; callers lock parent rows first."""
        queryset = cls.get_base_queryset(workspace=workspace).filter(
            id=document_id,
            is_archived=False,
            campaign__client__is_archived=False,
        ).select_related("campaign__client")
        if lock:
            queryset = queryset.select_for_update(of=("self",))
        document = queryset.first()
        if document is None:
            raise NotFound("Document not found.")
        return document

    @staticmethod
    def with_approval_summary(*, workspace, queryset):
        """Annotate request metadata, not approval freshness."""
        from campaignflow.approvals.constants import APPROVAL_REQUEST_ACTIVE_STATUSES
        from campaignflow.approvals.enums import ApprovalTargetType
        from campaignflow.approvals.models import ApprovalRequest

        requests = ApprovalRequest.objects.filter(
            workspace=workspace,
            target_type=ApprovalTargetType.DOCUMENT,
            document_version__document_id=OuterRef("pk"),
        )
        latest = requests.order_by("-created_at", "-pk")
        return queryset.filter(campaign__workspace=workspace).annotate(
            has_active_approval=Exists(
                requests.filter(status__in=APPROVAL_REQUEST_ACTIVE_STATUSES),
            ),
            latest_approval_id=Subquery(latest.values("pk")[:1]),
            latest_approval_status=Subquery(latest.values("status")[:1]),
            latest_approval_version_id=Subquery(
                latest.values("document_version_id")[:1],
            ),
        )

    @staticmethod
    def get_published_version(
        *, workspace, template_id, version_id=None, lock=False,
    ):
        templates = DocumentTemplate.objects.filter(
            id=template_id,
            workspace=workspace,
            is_archived=False,
            latest_version__gt=0,
        )

        if lock:
            templates = templates.select_for_update(of=("self",))

        template = templates.first()

        if template is None:
            return None

        versions = DocumentTemplateVersion.objects.filter(
            template=template,
        ).select_related("template")

        if version_id is not None:
            return versions.filter(id=version_id).first()

        return versions.filter(version=template.latest_version).first()

    @staticmethod
    def get_eligible_owner(*, workspace, owner_id):
        return WorkspaceMember.objects.filter(
            id=owner_id,
            workspace=workspace,
            user__is_active=True,
        ).filter(
            role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER),
        ).select_related("user").first()

class DocumentReferenceSelector:
    @staticmethod
    def get_campaigns(*, workspace, reference_ids):
        return Campaign.objects.filter(workspace=workspace, id__in=reference_ids, is_archived=False)

    @staticmethod
    def get_tasks(*, workspace, reference_ids):
        return Task.objects.filter(campaign__workspace=workspace, campaign__is_archived=False, id__in=reference_ids)

    @staticmethod
    def get_members(*, workspace, reference_ids):
        return WorkspaceMember.objects.filter(workspace=workspace, id__in=reference_ids, user__is_active=True).filter(role__in=(WorkspaceMember.Role.ADMIN, WorkspaceMember.Role.MANAGER, WorkspaceMember.Role.MEMBER)).select_related('user')

    @staticmethod
    def get_content_items(*, workspace, reference_ids):
        return ContentItem.objects.filter(campaign__workspace=workspace, campaign__is_archived=False, is_archived=False, id__in=reference_ids)

    @classmethod
    def get_references(cls, *, workspace, reference_type, reference_ids):
        selector = {TableReferenceType.CAMPAIGN: cls.get_campaigns, TableReferenceType.TASK: cls.get_tasks, TableReferenceType.WORKSPACE_MEMBER: cls.get_members, TableReferenceType.CONTENT_ITEM: cls.get_content_items}.get(reference_type)
        if selector is None:
            raise ValidationError({'reference_type': 'Unsupported reference type.'})
        return selector(workspace=workspace, reference_ids=reference_ids)

    @classmethod
    def get_existing_ids(cls, *, workspace, reference_type, reference_ids):
        return {str(pk) for pk in cls.get_references(workspace=workspace, reference_type=reference_type, reference_ids=reference_ids).values_list('id', flat=True)} if reference_ids else set()


class DocumentTableSelector:
    SEARCHABLE_FIELD_TYPES = frozenset({DocumentFieldType.TEXT, DocumentFieldType.LONG_TEXT, DocumentFieldType.URL, DocumentFieldType.CHOICE})
    TEXT_FIELD_TYPES = SEARCHABLE_FIELD_TYPES | {DocumentFieldType.REFERENCE}
    SORTABLE_FIELD_TYPES = TEXT_FIELD_TYPES | TABLE_NUMERIC_FIELD_TYPES | {DocumentFieldType.DATE, DocumentFieldType.DATETIME, DocumentFieldType.BOOLEAN}
    COMPARABLE_FIELD_TYPES = TABLE_NUMERIC_FIELD_TYPES | {DocumentFieldType.DATE, DocumentFieldType.DATETIME}
    TEXT_OPERATORS = frozenset({'contains', 'starts_with', 'ends_with'})
    COMPARISON_OPERATORS = frozenset({'gt', 'gte', 'lt', 'lte', 'between'})
    FILTER_LOOKUPS = {'exact': 'exact', 'contains': 'icontains', 'starts_with': 'istartswith', 'ends_with': 'iendswith', 'gt': 'gt', 'gte': 'gte', 'lt': 'lt', 'lte': 'lte', 'in': 'in'}
    AGGREGATION_FUNCTIONS = {'sum': Sum, 'avg': Avg, 'min': Min, 'max': Max}

    @staticmethod
    def get_tables(*, workspace, document_id, include_archived=False):
        qs = DocumentTable.objects.filter(document_id=document_id, document__campaign__workspace=workspace, document__campaign__is_archived=False)
        if not include_archived:
            qs = qs.filter(document__is_archived=False)
        return qs.order_by('section_id', 'id')

    @classmethod
    def get_table(cls, *, workspace, document_id, table_id, lock=False, include_archived=False):
        qs = cls.get_tables(workspace=workspace, document_id=document_id, include_archived=include_archived).filter(id=table_id)
        if lock:
            qs = qs.select_for_update(of=('self',))
        table = qs.first()
        if table is None:
            raise NotFound('Document table not found.')
        return table

    @staticmethod
    def get_base_rows(*, table):
        return DocumentTableRow.objects.filter(table_id=table.id).order_by('position', 'id')

    @staticmethod
    def get_columns(*, table):
        return {column['id']: column for column in table.columns}

    @classmethod
    def get_column(cls, *, table, column_id):
        column = cls.get_columns(table=table).get(column_id) if isinstance(column_id, str) else None
        if column is None:
            raise ValidationError({'column_id': 'Unknown column.'})
        return column

    @staticmethod
    def get_text_expression(*, column_id):
        return KeyTextTransform(column_id, 'values')

    @classmethod
    def get_typed_expression(cls, *, column):
        expression = cls.get_text_expression(column_id=column['id'])
        field_type = column['type']
        if field_type in cls.TEXT_FIELD_TYPES:
            return expression
        expression = NullIf(expression, Value(''))
        if field_type in TABLE_NUMERIC_FIELD_TYPES:
            return Cast(expression, DecimalField(max_digits=27, decimal_places=TABLE_DECIMAL_PLACES))
        fields = {DocumentFieldType.DATE: DateField, DocumentFieldType.DATETIME: DateTimeField, DocumentFieldType.BOOLEAN: BooleanField}
        return Cast(expression, fields[field_type]()) if field_type in fields else expression

    @staticmethod
    def get_empty_condition(*, column_id, field_type):
        # Explicit transforms avoid interpreting column IDs as ORM lookups.
        expression = KeyTransform(column_id, 'values')
        condition = Q(IsNull(KeyTextTransform(column_id, "values"), True))
        if field_type in DocumentTableSelector.TEXT_FIELD_TYPES:
            condition |= Q(Exact(KeyTextTransform(column_id, "values"), Value("")))
        if field_type == DocumentFieldType.MULTI_SELECT:
            condition |= Q(Exact(expression, Value([], output_field=JSONField())))
        return condition

    @staticmethod
    def validate_filter_value(*, column, value):
        try:
            DocumentTemplateValidator.validate_default(value, column['type'], f"filters.{column['id']}", column.get('options'))
        except DjangoValidationError as exc:
            raise ValidationError({'filters': exc.messages}) from exc
        return Decimal(str(value)) if column['type'] in TABLE_NUMERIC_FIELD_TYPES else value

    @classmethod
    def validate_operator(cls, *, column, operator):
        if operator not in TableFilterOperator.values or column['type'] == DocumentFieldType.RICH_TEXT:
            raise ValidationError({'filters': 'Unsupported filter operator or column type.'})
        if operator in cls.TEXT_OPERATORS and column['type'] not in cls.SEARCHABLE_FIELD_TYPES:
            raise ValidationError({'filters': 'Text column required.'})
        if operator in cls.COMPARISON_OPERATORS and column['type'] not in cls.COMPARABLE_FIELD_TYPES:
            raise ValidationError({'filters': 'Comparable column required.'})

    @classmethod
    def apply_filter(cls, *, queryset, table, definition, index):
        column = cls.get_column(table=table, column_id=definition['column_id'])
        operator = definition['operator']
        value = definition.get('value')
        cls.validate_operator(column=column, operator=operator)
        if operator in {'is_empty', 'is_not_empty'}:
            condition = cls.get_empty_condition(column_id=column['id'], field_type=column['type'])
            return queryset.filter(condition if operator == 'is_empty' else ~condition)
        alias = f'table_filter_{index}'
        expression = KeyTransform(column['id'], 'values') if column['type'] == DocumentFieldType.MULTI_SELECT else cls.get_typed_expression(column=column)
        queryset = queryset.alias(**{alias: expression})
        if operator == 'between':
            lower, upper = [cls.validate_filter_value(column=column, value=item) for item in value]
            return queryset.filter(**{f'{alias}__gte': lower, f'{alias}__lte': upper})
        if operator == 'in':
            value = [cls.validate_filter_value(column=column, value=item) for item in value]
        elif operator not in cls.TEXT_OPERATORS:
            value = cls.validate_filter_value(column=column, value=value)
        if operator == 'not_equal':
            return queryset.filter(**{f'{alias}__isnull': False}).exclude(**{alias: value})
        return queryset.filter(**{f'{alias}__{cls.FILTER_LOOKUPS[operator]}': value})

    @classmethod
    def apply_filters(cls, *, queryset, table, filters=None):
        if filters is None:
            return queryset
        try:
            DocumentTableValidator.validate_filters(columns=table.columns, filters=filters)
        except DjangoValidationError as exc:
            raise ValidationError({'filters': exc.messages}) from exc
        for index, definition in enumerate(filters):
            queryset = cls.apply_filter(queryset=queryset, table=table, definition=definition, index=index)
        return queryset

    @classmethod
    def apply_search(cls, *, queryset, table, search=None):
        if search is None:
            return queryset
        if not isinstance(search, str) or len(search) > 255:
            raise ValidationError({'search': 'Invalid search value.'})
        search = search.strip()
        if not search:
            return queryset
        aliases, conditions = {}, Q()
        for index, column in enumerate(table.columns):
            if column['type'] in cls.SEARCHABLE_FIELD_TYPES:
                alias = f'table_search_{index}'
                aliases[alias] = cls.get_text_expression(column_id=column['id'])
                conditions |= Q(**{f'{alias}__icontains': search})
        return queryset.alias(**aliases).filter(conditions) if aliases else queryset.none()

    @classmethod
    def apply_sorting(cls, *, queryset, table, sorting=None):
        if sorting is None:
            return queryset.order_by('position', 'id')
        try:
            DocumentTableValidator.validate_sorting(columns=table.columns, sorting=sorting)
        except DjangoValidationError as exc:
            raise ValidationError({'sorting': exc.messages}) from exc
        aliases, ordering = {}, []
        for index, definition in enumerate(sorting):
            column = cls.get_column(table=table, column_id=definition['column_id'])
            alias = f'table_sort_{index}'
            aliases[alias] = cls.get_typed_expression(column=column)
            ordering.append(F(alias).asc(nulls_last=True) if definition.get('direction', 'asc') == 'asc' else F(alias).desc(nulls_last=True))
        return queryset.alias(**aliases).order_by(*ordering, 'position', 'id')

    @classmethod
    def get_filtered_rows(cls, *, table, filters=None, sorting=None, search=None):
        qs = cls.apply_filters(queryset=cls.get_base_rows(table=table), table=table, filters=filters)
        qs = cls.apply_search(queryset=qs, table=table, search=search)
        return cls.apply_sorting(queryset=qs, table=table, sorting=sorting)

    @classmethod
    def get_rows(cls, *, workspace, document_id, table_id, filters=None, sorting=None, search=None, include_archived=False):
        table = cls.get_table(workspace=workspace, document_id=document_id, table_id=table_id, include_archived=include_archived)
        return cls.get_filtered_rows(table=table, filters=filters, sorting=sorting, search=search)

    @classmethod
    def get_row(cls, *, workspace, document_id, table_id, row_id, lock=False, include_archived=False):
        table = cls.get_table(workspace=workspace, document_id=document_id, table_id=table_id, include_archived=include_archived)
        row = cls.get_rows_by_ids(table=table, row_ids=[row_id], lock=lock).first()
        if row is None:
            raise NotFound('Document table row not found.')
        return row

    @classmethod
    def get_rows_by_ids(cls, *, table, row_ids, lock=False):
        qs = cls.get_base_rows(table=table).filter(id__in=row_ids).order_by('id')
        return qs.select_for_update(of=('self',)) if lock else qs

    @classmethod
    def get_row_count(cls, *, table):
        return cls.get_base_rows(table=table).count()

    @staticmethod
    def get_document_row_count(*, document):
        return DocumentTableRow.objects.filter(table__document_id=document.id).count()

    @classmethod
    def get_max_position(cls, *, table):
        return cls.get_base_rows(table=table).aggregate(max_position=Max('position'))['max_position']

    @classmethod
    def get_completion_rows(cls, *, table):
        return cls.get_base_rows(table=table).values('id', 'values').iterator(chunk_size=500)

    @classmethod
    def get_aggregations(cls, *, table, aggregations, filters=None, search=None):
        if not isinstance(aggregations, list) or len(aggregations) > 50:
            raise ValidationError({'aggregations': 'Expected at most 50 aggregations.'})
        qs = cls.get_filtered_rows(table=table, filters=filters, search=search).order_by()
        expressions, definitions = {}, []
        for index, definition in enumerate(aggregations):
            if not isinstance(definition, dict) or set(definition) != {'column_id', 'operation'}:
                raise ValidationError({'aggregations': 'Invalid aggregation definition.'})
            column = cls.get_column(table=table, column_id=definition['column_id'])
            operation = definition['operation']
            alias = f'table_aggregation_{index}'
            if operation == 'count':
                expressions[alias] = Count('id')
            elif operation == 'count_non_empty' and column['type'] != DocumentFieldType.RICH_TEXT:
                expressions[alias] = Count('id', filter=~cls.get_empty_condition(column_id=column['id'], field_type=column['type']))
            elif isinstance(operation, str) and operation in cls.AGGREGATION_FUNCTIONS and column['type'] in TABLE_NUMERIC_FIELD_TYPES:
                if column['type'] == DocumentFieldType.CURRENCY and (not column.get('currency') or column.get('currency_column')):
                    raise ValidationError({'aggregations': 'Currency aggregation requires a fixed currency.'})
                expressions[alias] = cls.AGGREGATION_FUNCTIONS[operation](cls.get_typed_expression(column=column))
            else:
                raise ValidationError({'aggregations': 'Unsupported aggregation for this column.'})
            definitions.append(definition)
        results = qs.aggregate(**expressions) if expressions else {}
        return [{**definition, 'value': format(value, 'f') if isinstance(value, Decimal) else value} for index, definition in enumerate(definitions) for value in [results[f'table_aggregation_{index}']]]

    @classmethod
    def get_preference(cls, *, workspace, document_id, table_id, user, lock=False, include_archived=False):
        table = cls.get_table(workspace=workspace, document_id=document_id, table_id=table_id, include_archived=include_archived)
        qs = DocumentTablePreference.objects.filter(table_id=table.id, user=user)
        return (qs.select_for_update(of=('self',)) if lock else qs).first()

class DocumentVersionSelector:
    @staticmethod
    def get_base_queryset(*, workspace, document_id):
        return DocumentVersion.objects.filter(document_id=document_id, document__campaign__workspace=workspace, document__campaign__is_archived=False)

    @classmethod
    def get_versions(cls, *, workspace, document_id, filters=None):
        filters = filters or {}
        qs = cls.get_base_queryset(workspace=workspace, document_id=document_id)
        for field in ('version_number', 'operation_type', 'storage_type', 'created_by_id', 'restored_from_id'):
            if filters.get(field) is not None:
                qs = qs.filter(**{field: filters[field]})
        for key, lookup in (('version_from', 'version_number__gte'), ('version_to', 'version_number__lte')):
            if filters.get(key) is not None:
                qs = qs.filter(**{lookup: filters[key]})
        if filters.get('is_restoration') is not None:
            qs = qs.filter(restored_from__isnull=not filters['is_restoration'])
        if filters.get('created_from') is not None:
            qs = qs.filter(created_at__gte=datetime.combine(filters['created_from'], time.min, tzinfo=ZoneInfo(workspace.timezone)))
        if filters.get('created_to') is not None and filters['created_to'] != date.max:
            qs = qs.filter(created_at__lt=datetime.combine(filters['created_to'] + timedelta(days=1), time.min, tzinfo=ZoneInfo(workspace.timezone)))
        ordering = filters.get('ordering', DOCUMENT_VERSION_DEFAULT_ORDERING)
        if ordering not in DOCUMENT_VERSION_ORDERING_FIELDS:
            raise ValidationError({'ordering': 'Unsupported version ordering.'})
        return qs.select_related('created_by', 'restored_from').order_by(ordering, 'id')

    @classmethod
    def get_version(cls, *, workspace, document_id, version_id):
        version = cls.get_base_queryset(workspace=workspace, document_id=document_id).select_related('created_by', 'restored_from').filter(id=version_id).first()
        if version is None:
            raise DocumentVersionNotFound(document_id=document_id, version_id=version_id)
        return version

    @classmethod
    def get_version_by_number(cls, *, workspace, document_id, version_number):
        return cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(version_number=version_number).first()

    @classmethod
    def get_latest_version(cls, *, workspace, document_id):
        return cls.get_base_queryset(workspace=workspace, document_id=document_id).order_by('-version_number').first()

    @classmethod
    def get_approval_version(cls, *, workspace, document_id, version_id):
        """Resolve an exact immutable version of an active approval target."""
        version = cls.get_base_queryset(
            workspace=workspace, document_id=document_id,
        ).filter(
            id=version_id,
            document__is_archived=False,
            document__campaign__client__is_archived=False,
        ).first()
        if version is None:
            raise DocumentVersionNotFound(
                document_id=document_id, version_id=version_id,
            )
        return version

    @classmethod
    def get_current_approval_version(cls, *, workspace, document):
        """Resolve the recorded head; caller must hold the document lock."""
        version = cls.get_base_queryset(
            workspace=workspace, document_id=document.id,
        ).filter(
            version_number=document.latest_version,
            document_revision=document.revision,
            document__is_archived=False,
            document__campaign__client__is_archived=False,
        ).first()
        if version is None:
            raise ValidationError({"document_version": "Current document version is unavailable."})
        return version

    @classmethod
    def get_nearest_snapshot(cls, *, workspace, document_id, version_number):
        return cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(version_number__lte=version_number, storage_type=DocumentVersionStorageType.SNAPSHOT).order_by('-version_number').first()

    @classmethod
    def get_replay_versions(cls, *, workspace, document_id, after_version, through_version):
        # Do not filter by storage type: reconstruction must detect unexpected records and gaps.
        return cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(version_number__gt=after_version, version_number__lte=through_version).order_by('version_number')

    @classmethod
    def get_changes(cls, *, workspace, document_id, version_id, filters=None):
        filters = filters or {}
        versions = cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(id=version_id).order_by()
        qs = DocumentVersionChange.objects.filter(version__in=versions)
        for field in ('entity_type', 'operation_type', 'entity_id', 'section_id', 'table_id', 'row_id', 'column_id'):
            if filters.get(field) is not None:
                qs = qs.filter(**{field: filters[field]})
        return qs.order_by('sequence')

    @classmethod
    def get_replay_changes(cls, *, workspace, document_id, after_version, through_version):
        versions = cls.get_replay_versions(workspace=workspace, document_id=document_id, after_version=after_version, through_version=through_version).order_by()
        return DocumentVersionChange.objects.filter(version__in=versions).order_by('version__version_number', 'sequence')

    @classmethod
    def get_snapshot(cls, *, workspace, document_id, version_id):
        versions = cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(id=version_id, storage_type=DocumentVersionStorageType.SNAPSHOT).order_by()
        return DocumentVersionSnapshot.objects.filter(version__in=versions).first()

    @classmethod
    def get_snapshot_tables(cls, *, workspace, document_id, version_id):
        versions = cls.get_base_queryset(workspace=workspace, document_id=document_id).filter(id=version_id, storage_type=DocumentVersionStorageType.SNAPSHOT).order_by()
        return DocumentVersionSnapshotTable.objects.filter(snapshot__version__in=versions).order_by('section_id', 'table_id')

    @classmethod
    def get_snapshot_rows(cls, *, workspace, document_id, version_id, table_id=None):
        tables = cls.get_snapshot_tables(workspace=workspace, document_id=document_id, version_id=version_id).order_by()
        if table_id is not None:
            tables = tables.filter(table_id=table_id)
        return DocumentVersionSnapshotRow.objects.filter(snapshot_table__in=tables).order_by('snapshot_table_id', 'position', 'row_id')

    @classmethod
    def iter_snapshot_rows(cls, *, workspace, document_id, version_id, table_id=None):
        return cls.get_snapshot_rows(workspace=workspace, document_id=document_id, version_id=version_id, table_id=table_id).iterator(chunk_size=DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE)

    @staticmethod
    def get_live_snapshot_tables(*, workspace, document_id):
        return DocumentTableSelector.get_tables(workspace=workspace, document_id=document_id, include_archived=True)

    @classmethod
    def iter_live_snapshot_rows(cls, *, workspace, document_id):
        tables = cls.get_live_snapshot_tables(workspace=workspace, document_id=document_id).order_by()
        return DocumentTableRow.objects.filter(table__in=tables).order_by('table_id', 'position', 'id').iterator(chunk_size=DOCUMENT_VERSION_SNAPSHOT_ROW_BATCH_SIZE)