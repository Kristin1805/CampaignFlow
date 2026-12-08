from copy import deepcopy
from datetime import timedelta
from zoneinfo import ZoneInfo

from campaignflow.content.constants import (
    POSTING_PLAN_COLUMN_DEFINITIONS,
    POSTING_PLAN_COLUMN_IDS,
    POSTING_PLAN_DEFAULT_VISIBLE_COLUMNS,
    POSTING_PLAN_DEFAULT_ORDERING,
)
from campaignflow.content.enums import ContentStatus, PostingPlanGrouping
from campaignflow.content.selectors import ContentPlatformSelector, ContentFormatSelector


class PostingPlanColumns:

    @staticmethod
    def get_choices(*, workspace):
        return {
            "status": [
                {"value": value, "label": label}
                for value, label in ContentStatus.choices
            ],
            "platform_id": [
                {"value": str(platform.id), "label": platform.name}
                for platform in ContentPlatformSelector.get_platforms(workspace=workspace)
            ],
            "content_format_id": [
                {"value": str(content_format.id), "label": content_format.name}
                for content_format in ContentFormatSelector.get_formats(workspace=workspace)
            ],
        }

    @classmethod
    def get_columns(cls, *, workspace):
        choices = cls.get_choices(workspace=workspace)

        return [
            {
                "field": field,
                "label": label,
                "data_type": data_type,
                "editable": editable,
                "required": required,
                "sortable": sortable,
                "filterable": filterable,
                "default_visible": visible,
                "choices": choices.get(field, []),
            }
            for field, label, data_type, editable, required, sortable, filterable, visible
            in POSTING_PLAN_COLUMN_DEFINITIONS
        ]


class PostingPlanPreferences:

    @staticmethod
    def get_defaults():
        return {
            "visible_columns": list(POSTING_PLAN_DEFAULT_VISIBLE_COLUMNS),
            "column_order": list(POSTING_PLAN_COLUMN_IDS),
            "column_widths": {},
            "default_ordering": POSTING_PLAN_DEFAULT_ORDERING,
            "default_grouping": PostingPlanGrouping.NONE,
            "default_filters": {},
        }

    @classmethod
    def serialize(cls, *, preference):
        if preference is None:
            return {
                **cls.get_defaults(),
                "is_customized": False,
                "updated_at": None,
            }

        return {
            "visible_columns": list(preference.visible_columns),
            "column_order": list(preference.column_order),
            "column_widths": dict(preference.column_widths),
            "default_ordering": preference.default_ordering,
            "default_grouping": preference.default_grouping,
            "default_filters": deepcopy(preference.default_filters),
            "is_customized": True,
            "updated_at": preference.updated_at,
        }


class PostingPlanGroupingCalculator:

    DATE_GROUPINGS = frozenset({
        PostingPlanGrouping.DATE,
        PostingPlanGrouping.WEEK,
        PostingPlanGrouping.MONTH,
    })

    @staticmethod
    def create_group(*, key, label):
        return {
            "key": str(key),
            "label": label,
        }

    @classmethod
    def get_date_group(cls, *, local_date, grouping):
        if grouping == PostingPlanGrouping.DATE:
            date_key = local_date.isoformat()

            return cls.create_group(key=date_key, label=date_key)

        if grouping == PostingPlanGrouping.WEEK:
            week_start = local_date - timedelta(days=local_date.weekday())
            week_end = week_start + timedelta(days=6)
            week_key = week_start.isoformat()

            return cls.create_group(
                key=week_key, label=f"{week_key} - {week_end.isoformat()}",
            )

        if grouping == PostingPlanGrouping.MONTH:
            return cls.create_group(
                key=f"{local_date.year:04d}-{local_date.month:02d}",
                label=local_date.strftime("%B %Y"),
            )

        return None

    @classmethod
    def get_group(cls, *, content_item, grouping, timezone_name, local_datetime=None):
        if grouping == PostingPlanGrouping.NONE:
            return None

        if grouping == PostingPlanGrouping.CAMPAIGN:
            return cls.create_group(
                key=content_item.campaign_id, label=content_item.campaign.name,
            )

        if grouping == PostingPlanGrouping.PLATFORM:
            return cls.create_group(
                key=content_item.platform_id, label=content_item.platform.name,
            )

        if grouping == PostingPlanGrouping.FORMAT:
            return cls.create_group(
                key=content_item.content_format_id, label=content_item.content_format.name,
            )

        if grouping == PostingPlanGrouping.STATUS:
            return cls.create_group(
                key=content_item.status, label=content_item.get_status_display(),
            )

        if grouping == PostingPlanGrouping.ASSIGNEE:
            if content_item.assignee_id is None:
                return cls.create_group(key="unassigned", label="Unassigned")

            return cls.create_group(
                key=content_item.assignee_id, label=content_item.assignee.user.email,
            )

        if grouping not in cls.DATE_GROUPINGS:
            return None

        if content_item.publication_at is None:
            return cls.create_group(key="unscheduled", label="Unscheduled")

        if local_datetime is None:
            local_datetime = content_item.publication_at.astimezone(ZoneInfo(timezone_name))

        return cls.get_date_group(
            local_date=local_datetime.date(), grouping=grouping,
        )

    @staticmethod
    def group_rows(*, rows):
        groups = {}

        for row in rows:
            group = row.get("group")

            if group is None:
                continue

            key = group["key"]
            current_group = groups.get(key)

            if current_group is None:
                current_group = {
                    "key": key,
                    "label": group["label"],
                    "total": 0,
                    "content_ids": [],
                }

                groups[key] = current_group

            current_group["total"] += 1
            current_group["content_ids"].append(row["id"])

        return list(groups.values())
