from decimal import Decimal, InvalidOperation
from datetime import datetime, date
from uuid import UUID

from rest_framework.exceptions import ValidationError

from campaignflow.documents.constants import TABLE_NUMERIC_FIELD_TYPES
from campaignflow.documents.rich_text import RichTextContent

from campaignflow.exports.columns import STATIC_COLUMNS, document_columns, DEFAULT_SHEET_NAMES
from campaignflow.exports.enums import ExportType as T
from campaignflow.exports.constants import MAX_COLUMNS, record_limit
from campaignflow.exports.exceptions import ExportLimitExceeded, ExportStateConflict
from campaignflow.exports.selectors import ExportSelector as S
from .base import PreparedSheet


def scope_value(campaign, client):
    return str(campaign), str(client) if client is not None else None


class DataProvider:
    MEDIA_PATHS = {"export_media_filenames", "export_media_versions", "export_media_references"}

    def __init__(self, *, workspace, membership, spec, campaign_id=None, client_id=None):
        self.workspace, self.membership, self.spec = workspace, membership, spec
        self.campaign_id, self.client_id = campaign_id, client_id
        self.export_type = spec["export_type"]
        self.table = S.table(workspace, membership, spec, campaign_id, client_id) if self.export_type == T.DOCUMENT_TABLE else None

    def available_columns(self):
        return document_columns(self.table) if self.table is not None else STATIC_COLUMNS[self.export_type]

    def selected_columns(self):
        available = {column.key: column for column in self.available_columns()}
        requested = self.spec.get("columns")
        if requested is None:
            requested = [column.key for column in available.values() if column.default]
        if not requested or len(requested) > MAX_COLUMNS or set(requested) - set(available):
            raise ValidationError({"columns": "Unknown columns or unsupported column count. Use the columns endpoint."})
        return tuple(available[key] for key in requested)

    def prepare(self):
        columns = self.selected_columns()
        if self.table is not None and self.spec.get("schema_revision", self.table.schema_revision) != self.table.schema_revision:
            raise ExportStateConflict("Document table schema changed. Generate a new export.")
        qs = S.source(self.workspace, self.membership, self.spec, campaign_id=self.campaign_id, client_id=self.client_id, table=self.table)
        paths = {column.path for column in columns}
        if self.table is not None:
            paths = {"pk", "position", "revision", "values"}
            self.document_meta = S.document_approval(self.workspace, self.table)
        elif self.export_type == T.CAMPAIGNS:
            paths.update(("pk", "client_id"))
        else:
            paths.update(("pk", "campaign_id", "campaign__client_id"))
            if paths & self.MEDIA_PATHS:
                paths.add("export_collection_id")
                paths -= self.MEDIA_PATHS
        # Use explicit projection; no historical snapshots or unselected large fields.
        qs = qs.values(*sorted(paths))
        count = qs.count()
        if count > record_limit():
            raise ExportLimitExceeded()
        return PreparedSheet(name=self.spec.get("name", DEFAULT_SHEET_NAMES[self.export_type]), columns=columns, queryset=qs, count=count, provider=self, table=self.table)

    def scope(self, row):
        if self.table is not None:
            return scope_value(self.table.document.campaign_id, self.table.document.campaign.client_id)
        if self.export_type == T.CAMPAIGNS:
            return scope_value(row["pk"], row["client_id"])
        return scope_value(row["campaign_id"], row["campaign__client_id"])

    def prepare_batch(self, rows, columns):
        paths = {column.path for column in columns}
        if self.table is not None:
            definitions = {column["id"]: column for column in self.table.columns}
            references = {}
            for path in paths:
                if not path.startswith("column:"):
                    continue
                key = path.removeprefix("column:")
                column = definitions[key]
                if column["type"] == "reference":
                    references[key] = S.document_references(self.workspace, self.table, column, [row["values"].get(key) for row in rows])
            for row in rows:
                for path in paths:
                    if path.startswith("column:"):
                        key = path.removeprefix("column:")
                        row[path] = document_value(definitions[key], row["values"].get(key), references.get(key, {}))
                    elif path in self.document_meta:
                        row[path] = self.document_meta[path]
            return
        if not paths & self.MEDIA_PATHS:
            return
        media = S.media(self.workspace.pk, rows)
        for row in rows:
            entries = media.get(row.get("export_collection_id"), ())
            row["export_media_filenames"] = [name for _, name in entries]
            row["export_media_versions"] = [version for version, _ in entries]
            row["export_media_references"] = [f"/api/workspaces/{self.workspace.pk}/media/versions/{version}/download/" for version, _ in entries]


def document_value(column, value, references):
    if value is None or value == "":
        return None
    kind = column["type"]
    if kind == "reference":
        try:
            key = str(UUID(str(value)))
        except (ValueError, TypeError, AttributeError):
            return None
        name = references.get(key)
        # Never disclose an unresolved or cross-campaign reference UUID.
        return f"{name} [{key}]" if name is not None else None
    if kind == "rich_text":
        return RichTextContent.to_plain_text(value) if isinstance(value, dict) else str(value)
    if kind in TABLE_NUMERIC_FIELD_TYPES:
        try:
            number = Decimal(str(value))
            return number if number.is_finite() else str(value)
        except (InvalidOperation, ValueError):
            # Preserve stored calculation error markers as literal text.
            return str(value)
    if kind == "datetime" and isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    if kind == "date" and isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return value
    return value
