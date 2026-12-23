from collections import defaultdict
from copy import deepcopy

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import APIException, ValidationError

from campaignflow.content.enums import ContentStatus
from campaignflow.content.constants import EDITABLE_CONTENT_STATUSES
from campaignflow.content.serializers import ContentCreateSerializer, ContentUpdateSerializer
from campaignflow.content.services import ContentService
from campaignflow.content.approval_services import ContentApprovalService
from campaignflow.documents.services import DocumentTableService
from campaignflow.documents.selectors import DocumentReferenceSelector
from campaignflow.tasks.serializers import TaskCreateInputSerializer, TaskUpdateInputSerializer
from campaignflow.tasks.services import TaskService
from campaignflow.tasks.enums import TaskStatus
from campaignflow.media.constants import MAX_CONTENT_MEDIA

from .enums import ImportTarget, ImportAction, DuplicatePolicy, MatchMode
from .mapping import (
    mapped_values, parse_list, parse_datetime, document_value, fingerprint, json_value,
)
from .selectors import ImportSelector as S, as_uuid

REFERENCE_FIELDS = ("platform_id", "content_format_id", "assignee_id", "related_task_id", "required_skill_id")


def error_detail(exc):
    if isinstance(exc, DjangoValidationError):
        return json_value(exc.message_dict if hasattr(exc, "message_dict") else {"row": exc.messages})
    detail = getattr(exc, "detail", str(exc))
    return json_value(detail if isinstance(detail, dict) else {"row": detail})


def field_error(field, fn):
    try:
        return fn()
    except (ValidationError, DjangoValidationError) as exc:
        raise ValidationError({field: error_detail(exc)}) from exc


def version_of(job, obj):
    if obj is None:
        return ""
    if job.target == ImportTarget.DOCUMENT_ROWS:
        return str(obj.revision)
    # Full precision; never truncate the optimistic concurrency timestamp.
    return obj.updated_at.isoformat()


def row_dict(row):
    return {key: row[key] for key in ("row_number", "raw_values", "payload", "action", "match_key",
                                     "target_id", "expected_version", "errors")}


def plan_digest(config, schema_revision, rows):
    return fingerprint({"config": config, "schema_revision": schema_revision, "rows": [row_dict(r) for r in rows]})


def summary(rows):
    counts = {action: 0 for action in ImportAction.values}
    for row in rows:
        counts[row["action"]] += 1
    return {"total": len(rows), "create": counts["create"], "update": counts["update"],
            "skip": counts["skip"], "error": counts["error"]}


def validate_content(job, payload, matched, workspace, membership, config):
    from campaignflow.content.permissions import ContentPermission
    ContentPermission.require_management(membership=membership)
    data = dict(payload)
    media = data.pop("media_version_ids", None)
    if matched is None:
        serializer = ContentCreateSerializer(data=data)
    else:
        if matched.is_archived:
            raise ValidationError({"record_id": "Archived content is not editable."})
        if matched.status not in EDITABLE_CONTENT_STATUSES:
            if matched.status not in (ContentStatus.APPROVED, ContentStatus.SCHEDULED) or not config["reopen_approved"]:
                raise ValidationError({"status": "Content is not editable. Reopen approved/scheduled content explicitly or cancel its active review."})
            ContentApprovalService.validate_manual_status_transition(
                workspace=workspace, content_item=matched, new_status=ContentStatus.DRAFT,
            )
        serializer = ContentUpdateSerializer(data=data, partial=True)
    serializer.is_valid(raise_exception=True)
    result = json_value(dict(serializer.validated_data))
    if media is not None:
        result["media_version_ids"] = media
    if not result:
        raise ValidationError({"row": "No editable fields supplied."})
    return result


def validate_task(job, payload, matched):
    if matched is not None and (
        getattr(matched, "is_archived", False) or matched.status in
        (TaskStatus.IN_REVIEW, TaskStatus.APPROVED, TaskStatus.COMPLETED, TaskStatus.CANCELLED)
    ):
        raise ValidationError({"status": "Cannot import changes to a task in review, approved, completed or cancelled."})
    serializer = TaskCreateInputSerializer(data=payload) if matched is None else TaskUpdateInputSerializer(data=payload, partial=True)
    serializer.is_valid(raise_exception=True)
    TaskService.validate_fields(data=serializer.validated_data, creating=matched is None)
    if not serializer.validated_data:
        raise ValidationError({"row": "No editable fields supplied."})
    return json_value(dict(serializer.validated_data))


def validate_document(table, payload, matched):
    if not payload:
        raise ValidationError({"row": "No editable fields supplied."})
    DocumentTableService.validate_writable(table=table, values=payload)
    DocumentTableService.validate_payload([payload] if matched is None else [
        {"row_id": matched.pk, "expected_revision": matched.revision, "values": payload},
    ])
    base = deepcopy(matched.values) if matched else {col["id"]: deepcopy(col.get("default")) for col in table.columns}
    base.update(payload)
    # Use the same formula and row validation pipeline as existing table APIs.
    return DocumentTableService.prepare_values(table=table, values=base)


def normalized_document_key(value, column, config, timezone_name):
    if value is None or value == "":
        return None
    return fingerprint(document_value(column, value, config, timezone_name))


def document_reference_errors(job, table, prepared, rows):
    """Batch reference checks, plus stricter same-campaign target rules."""
    from campaignflow.documents.enums import DocumentFieldType
    columns = [col for col in table.columns if col["type"] == DocumentFieldType.REFERENCE]
    for column in columns:
        cid, reference_type = column["id"], column.get("reference_type")
        row_ids = {index: str(values[cid]) for index, values in prepared.items() if values.get(cid) is not None}
        if not row_ids:
            continue
        try:
            qs = DocumentReferenceSelector.get_references(
                workspace=job.workspace, reference_type=reference_type, reference_ids=set(row_ids.values()),
            )
            # Existing document reference API returns a workspace-scoped model queryset.
            model_name = qs.model._meta.model_name
            if model_name == "campaign":
                qs = qs.filter(pk=job.campaign_id)
            elif model_name in {"task", "contentitem"}:
                qs = qs.filter(campaign_id=job.campaign_id)
            allowed = {str(pk) for pk in qs.values_list("pk", flat=True)}
        except (ValidationError, ValueError, DjangoValidationError):
            allowed = set()
        for index, ref in row_ids.items():
            if ref not in allowed:
                rows[index]["errors"][cid] = "Reference is invalid or belongs to another campaign."
                rows[index]["action"] = ImportAction.ERROR


class ImportPlanner:
    @classmethod
    def prepare(cls, *, job, workspace, membership, config, records, table=None, lock=False):
        rows, mapped, tokens = [], [], defaultdict(set)
        timezone_name = workspace.timezone
        columns = {column["id"]: column for column in table.columns} if table is not None else {}
        match_column = columns.get(config.get("match_column"))
        # Normalize mappings and collect references in one pass.
        for number, raw, parse_errors in records:
            row = {
                "row_number": number, "raw_values": raw, "payload": {}, "action": ImportAction.ERROR,
                "match_key": "", "target_id": None, "expected_version": "", "errors": dict(parse_errors),
            }
            data = mapped_values(raw, config["mapping"])
            if not row["errors"]:
                try:
                    if "record_id" in data and as_uuid(data["record_id"]) is None:
                        raise ValidationError({"record_id": "Expected a UUID."})
                    if job.target == ImportTarget.DOCUMENT_ROWS:
                        data = {field: field_error(field, lambda f=field, v=value: document_value(columns[f], v, config, timezone_name))
                                if field != "record_id" else value for field, value in data.items()}
                    else:
                        for field in ("publication_at", "due_at"):
                            if field in data:
                                data[field] = field_error(field, lambda f=field: parse_datetime(
                                    data[f], config["date_format"], timezone_name, config["default_time"]).isoformat())
                        if "hashtags" in data:
                            data["hashtags"] = field_error("hashtags", lambda: parse_list(data["hashtags"]))
                        if "media_version_ids" in data:
                            data["media_version_ids"] = field_error("media_version_ids", lambda: parse_list(data["media_version_ids"]))
                            if len(data["media_version_ids"]) > MAX_CONTENT_MEDIA:
                                raise ValidationError({"media_version_ids": "Too many media versions."})
                            tokens["media_version_ids"].update(data["media_version_ids"])
                        for field in REFERENCE_FIELDS:
                            if field in data:
                                tokens[field].add(str(data[field]))
                except (ValidationError, DjangoValidationError) as exc:
                    row["errors"] = error_detail(exc)
            rows.append(row)
            mapped.append(data)

        refs = S.references(job, tokens)
        for row, data in zip(rows, mapped):
            if row["errors"] or job.target == ImportTarget.DOCUMENT_ROWS:
                continue
            try:
                for field in REFERENCE_FIELDS:
                    if field in data:
                        data[field] = str(S.resolve(refs, field, data[field]))
                if "media_version_ids" in data:
                    media = [str(S.resolve(refs, "media_version_ids", token)) for token in data["media_version_ids"]]
                    if len(media) != len(set(media)):
                        raise ValidationError({"media_version_ids": "Duplicate media version."})
                    data["media_version_ids"] = media
            except ValidationError as exc:
                row["errors"] = error_detail(exc)

        record_ids, titles = set(), set()
        mode = config["match_mode"]
        for row, data in zip(rows, mapped):
            if row["errors"]:
                continue
            if mode == MatchMode.RECORD_ID and data.get("record_id"):
                record_ids.add(as_uuid(data["record_id"]))
            elif mode == MatchMode.TITLE:
                if not str(data.get("title", "")).strip():
                    row["errors"] = {"title": "Title matching requires a non-empty title."}
                else:
                    titles.add(str(data["title"]).strip().lower())
            elif mode == MatchMode.TABLE_COLUMN and not data.get(match_column["id"]) and data.get(match_column["id"]) not in (False, 0):
                row["errors"] = {match_column["id"]: "Matching column cannot be empty."}

        existing = S.match_targets(job, record_ids=record_ids, titles=titles, table_column=match_column if mode == MatchMode.TABLE_COLUMN else None, lock=lock)
        indexed = defaultdict(list)
        for obj in existing:
            if mode == MatchMode.RECORD_ID:
                indexed[str(obj.pk)].append(obj)
            elif mode == MatchMode.TITLE:
                indexed[obj.title.strip().lower()].append(obj)
            else:
                try:
                    key = normalized_document_key(obj.values.get(match_column["id"]), match_column, config, timezone_name)
                except ValidationError:
                    continue
                if key is not None:
                    indexed[key].append(obj)

        used = set()
        prepared_document = {}
        for index, (row, data) in enumerate(zip(rows, mapped)):
            if row["errors"]:
                continue
            try:
                data = dict(data)
                explicit_id = data.pop("record_id", None)
                if mode == MatchMode.RECORD_ID:
                    key = str(as_uuid(explicit_id)) if explicit_id else None
                    candidates = indexed.get(key, [])
                    if explicit_id and not candidates:
                        raise ValidationError({"record_id": "Record does not exist in this destination."})
                    dedup = ("id", key) if key else ("new", fingerprint(data))
                elif mode == MatchMode.TITLE:
                    key = str(data["title"]).strip().lower()
                    candidates = indexed.get(key, [])
                    dedup = ("title", key)
                else:
                    key = normalized_document_key(data[match_column["id"]], match_column, config, timezone_name)
                    candidates = indexed.get(key, [])
                    dedup = ("column", key)
                row["match_key"] = fingerprint(dedup)
                if len(candidates) > 1:
                    raise ValidationError({"match": "Multiple matching records. Use the record UUID."})
                matched = candidates[0] if candidates else None
                if matched is not None:
                    row["target_id"] = matched.pk
                    row["expected_version"] = version_of(job, matched)
                if dedup in used:
                    if config["duplicate_policy"] == DuplicatePolicy.SKIP:
                        row["action"] = ImportAction.SKIP
                        row["payload"] = json_value(data)
                        continue
                    raise ValidationError({"duplicate": "Duplicate row in the same file."})
                used.add(dedup)
                if matched is not None:
                    if getattr(matched, "is_archived", False):
                        raise ValidationError({"match": "Matching record is archived."})
                    if config["duplicate_policy"] == DuplicatePolicy.REJECT:
                        raise ValidationError({"duplicate": "Matching record already exists."})
                    if config["duplicate_policy"] == DuplicatePolicy.SKIP:
                        row["action"] = ImportAction.SKIP
                        row["payload"] = json_value(data)
                        continue
                if job.target == ImportTarget.CONTENT:
                    data = validate_content(job, data, matched, workspace, membership, config)
                elif job.target == ImportTarget.TASKS:
                    data = validate_task(job, data, matched)
                else:
                    prepared_document[index] = validate_document(table, data, matched)
                row["payload"] = json_value(data)
                row["action"] = ImportAction.UPDATE if matched is not None else ImportAction.CREATE
            except (APIException, DjangoValidationError) as exc:
                row["errors"] = error_detail(exc)
                row["action"] = ImportAction.ERROR

        if prepared_document:
            document_reference_errors(job, table, prepared_document, rows)
            capacity = S.document_row_capacity(job)
            for row in rows:
                if row["action"] == ImportAction.CREATE:
                    if capacity <= 0:
                        row["errors"] = {"row": "Document table or document row limit exceeded."}
                        row["action"] = ImportAction.ERROR
                    else:
                        capacity -= 1
        return rows
