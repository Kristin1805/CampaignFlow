from copy import deepcopy

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction, IntegrityError
from django.db.models.deletion import ProtectedError
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from campaignflow.content.approval_services import ContentApprovalService
from campaignflow.organization.models import Workspace
from campaignflow.campaigns.models import Campaign
from campaignflow.content.calendar import CalendarPeriod, CalendarCalculator, CalendarConflictDetector
from campaignflow.content.constants import (
    DEFAULT_CONTENT_PLATFORMS, DEFAULT_CONTENT_FORMATS,
    CONTENT_STATUS_TRANSITIONS, EDITABLE_CONTENT_STATUSES,
    PUBLICATION_DATE_REQUIRED_STATUSES, MAX_BULK_RESCHEDULE_ITEMS,
    MAX_POSTING_PLAN_BULK_ITEMS, CONTENT_APPROVAL_SNAPSHOT_FIELDS,
)
from campaignflow.content.enums import ContentStatus, CalendarView
from campaignflow.content.exceptions import PostingPlanConflict
from campaignflow.content.models import (
    ContentItem, ContentStatusHistory, ContentPlatform,
    ContentFormat, PostingPlanPreference,
)
from campaignflow.content.permissions import ContentPermission
from campaignflow.content.posting_plan import PostingPlanColumns, PostingPlanPreferences
from campaignflow.content.selectors import (
    ContentSelector, ContentPlatformSelector, ContentFormatSelector,
    ContentCalendarSelector, PostingPlanSelector,
)


def validate_content_model(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(
            exc.message_dict if hasattr(exc, "message_dict") else exc.messages
        ) from exc


def get_mutation_membership(*, workspace_id, user):
    # Workspace is the first lock for all approval-aware mutations.
    ContentPermission.get_membership(workspace_id=workspace_id, user=user)
    workspace = Workspace.objects.select_for_update().filter(pk=workspace_id).first()
    if workspace is None:
        raise NotFound("Workspace not found.")
    return ContentPermission.get_membership(workspace_id=workspace_id, user=user)


def lock_content_campaigns(*, workspace, content_ids=(), campaign_ids=()):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Content mutations require an atomic transaction.")

    ids = set(campaign_ids)
    ids.update(ContentItem.objects.filter(
        campaign__workspace=workspace, id__in=content_ids,
    ).values_list("campaign_id", flat=True))

    references = dict(Campaign.objects.filter(
        workspace=workspace, id__in=ids,
    ).values_list("id", "client_id"))

    if set(references) != ids:
        raise NotFound("Campaign not found.")

    client_ids = {value for value in references.values() if value is not None}
    client_model = Campaign._meta.get_field("client").remote_field.model
    clients = list(client_model.objects.filter(
        workspace=workspace, id__in=client_ids,
    ).order_by("id").select_for_update(of=("self",)).values_list("id", flat=True))
    if set(clients) != client_ids:
        raise NotFound("Client not found.")

    campaigns = list(Campaign.objects.filter(
        workspace=workspace, id__in=ids,
    ).order_by("id").select_for_update(of=("self",)))
    if {campaign.id: campaign.client_id for campaign in campaigns} != references:
        raise ValidationError({"campaign": "Campaign scope has changed. Please retry."})
    return {campaign.id: campaign for campaign in campaigns}


class ContentDefaultsService:

    @staticmethod
    @transaction.atomic
    def initialize_workspace(*, workspace):
        ContentPlatform.objects.bulk_create(
            [
                ContentPlatform(workspace=workspace, code=code, name=name, is_default=True)
                for code, name in DEFAULT_CONTENT_PLATFORMS.items()
            ],
            ignore_conflicts=True,
        )

        ContentFormat.objects.bulk_create(
            [
                ContentFormat(workspace=workspace, code=code, name=name, is_default=True)
                for code, name in DEFAULT_CONTENT_FORMATS.items()
            ],
            ignore_conflicts=True,
        )


class ContentService:
    EDITABLE_FIELDS = {
        "title", "topic", "description", "copy",
        "creative_instructions", "cta", "destination_url",
        "utm_url", "hashtags", "internal_notes", "publication_at",
        "platform_id", "content_format_id", "assignee_id", "related_task_id",
    }

    MEMBER_RESTRICTED_FIELDS = {
        "assignee_id", "related_task_id", "platform_id",
        "content_format_id", "publication_at",
    }

    DUPLICATE_FIELDS = {
        "topic", "description", "copy", "creative_instructions",
        "cta", "destination_url", "hashtags", "internal_notes",
        "platform_id", "content_format_id",
    }

    @staticmethod
    def get_membership(*, workspace_id, user):
        return ContentPermission.get_membership(workspace_id=workspace_id, user=user)

    @staticmethod
    def get_campaign(*, workspace, campaign_id):
        campaign = ContentSelector.get_campaign(workspace=workspace, campaign_id=campaign_id)

        if campaign is None:
            raise NotFound("Campaign not found.")

        return campaign

    @staticmethod
    def get_content_item(*, workspace, content_id, include_archived=False, lock=False):
        if lock:
            lock_content_campaigns(workspace=workspace, content_ids=[content_id])

        selector = ContentSelector.get_locked_content if lock else ContentSelector.get_by_id

        content_item = selector(
            workspace=workspace, content_id=content_id,
            include_archived=include_archived,
        )

        if content_item is None:
            raise NotFound("Content item not found.")

        return content_item

    @classmethod
    def validate_fields(cls, *, data):
        unknown_fields = set(data) - cls.EDITABLE_FIELDS

        if unknown_fields:
            raise ValidationError({
                field: "This field cannot be modified."
                for field in sorted(unknown_fields)
            })

    @staticmethod
    def validate_references(*, workspace, campaign, data, references=None):
        cleaned_data = dict(data)
        errors = {}

        if "platform_id" in cleaned_data:
            platform = references["platform_id"].get(cleaned_data["platform_id"]) if references is not None else ContentPlatformSelector.get_by_id(
                workspace=workspace, platform_id=cleaned_data["platform_id"],
            )

            if platform is None:
                errors["platform_id"] = "Invalid workspace platform."

        if "content_format_id" in cleaned_data:
            content_format = references["content_format_id"].get(cleaned_data["content_format_id"]) if references is not None else ContentFormatSelector.get_by_id(
                workspace=workspace, format_id=cleaned_data["content_format_id"],
            )

            if content_format is None:
                errors["content_format_id"] = "Invalid workspace content format."

        if cleaned_data.get("assignee_id") is not None:
            member = references["assignee_id"].get(cleaned_data["assignee_id"]) if references is not None else ContentSelector.get_assignable_member(
                workspace=workspace, member_id=cleaned_data["assignee_id"],
            )

            if member is None:
                errors["assignee_id"] = "Invalid content assignee."

        if cleaned_data.get("related_task_id") is not None:
            task = references["related_task_id"].get(cleaned_data["related_task_id"]) if references is not None else ContentSelector.get_related_task(
                campaign=campaign, task_id=cleaned_data["related_task_id"],
            )

            if task is None or task.campaign_id != campaign.id:
                errors["related_task_id"] = "Task does not belong to the selected campaign."

        if errors:
            raise ValidationError(errors)

        return cleaned_data

    @staticmethod
    def load_references(*, workspace, items):
        ids = {field: set() for field in ("platform_id", "content_format_id", "assignee_id", "related_task_id")}
        for data in items:
            for field, values in ids.items():
                if data.get(field) is not None:
                    values.add(data[field])

        return {
            "platform_id": ContentPlatformSelector.get_by_ids(workspace=workspace, platform_ids=ids["platform_id"]),
            "content_format_id": ContentFormatSelector.get_by_ids(workspace=workspace, format_ids=ids["content_format_id"]),
            "assignee_id": ContentSelector.get_assignable_members_by_ids(workspace=workspace, member_ids=ids["assignee_id"]),
            "related_task_id": ContentSelector.get_related_tasks_by_ids(workspace=workspace, task_ids=ids["related_task_id"]),
        }

    @staticmethod
    def validate_publication_at(*, publication_at):
        if publication_at is not None and timezone.is_naive(publication_at):
            raise ValidationError({
                "publication_at": "Publication date must include timezone information.",
            })

    @staticmethod
    def create_status_history(*, content_item, previous_status, new_status, user, comment=""):
        return ContentStatusHistory.objects.create(
            content_item=content_item, previous_status=previous_status,
            new_status=new_status, changed_by=user, comment=comment,
        )

    @classmethod
    def get_list(cls, *, workspace_id, user, filters=None, campaign_id=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_view(membership=membership)

        filters = dict(filters or {})
        workspace = membership.workspace

        if campaign_id is not None:
            if filters.get("campaign_id") not in (None, campaign_id):
                raise ValidationError({
                    "campaign_id": "Campaign filter conflicts with the requested campaign.",
                })

            filters["campaign_id"] = campaign_id

        if filters.get("campaign_id") is not None:
            cls.get_campaign(workspace=workspace, campaign_id=filters["campaign_id"])

        if filters.get("is_archived"):
            ContentPermission.require_management(membership=membership)

        return ContentSelector.get_content(workspace=workspace, filters=filters)

    @classmethod
    def get_details(cls, *, workspace_id, content_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_view(membership=membership)

        return cls.get_content_item(
            workspace=membership.workspace, content_id=content_id,
            include_archived=ContentPermission.is_management(membership=membership),
        )

    @classmethod
    def _create_content(cls, *, membership, campaign, user, data, references=None):
        ContentPermission.require_management(membership=membership)

        if (
            campaign.workspace_id != membership.workspace_id
            or campaign.is_archived
            or (
                campaign.client_id is not None
                and (
                    campaign.client.workspace_id != membership.workspace_id
                    or campaign.client.is_archived
                )
            )
        ):
            raise NotFound("Campaign not found.")

        data = dict(data)
        initial_status = data.pop("status", ContentStatus.DRAFT)

        if initial_status not in {ContentStatus.IDEA, ContentStatus.DRAFT}:
            raise ValidationError({
                "status": "Content must initially be an idea or draft.",
            })

        cls.validate_fields(data=data)

        required_fields = {"title", "platform_id", "content_format_id"}
        missing_fields = required_fields - set(data)

        if missing_fields:
            raise ValidationError({
                field: "This field is required."
                for field in sorted(missing_fields)
            })

        cls.validate_publication_at(publication_at=data.get("publication_at"))

        data = cls.validate_references(
            workspace=membership.workspace, campaign=campaign, data=data, references=references,
        )

        content_item = ContentItem(
            campaign=campaign, created_by=user, updated_by=user,
            status=initial_status, **data,
        )

        validate_content_model(content_item)
        content_item.save()

        cls.create_status_history(
            content_item=content_item, previous_status="",
            new_status=initial_status, user=user,
        )

        return content_item

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, campaign_id, user, data):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        campaign = lock_content_campaigns(
            workspace=membership.workspace, campaign_ids=[campaign_id],
        ).get(campaign_id)
        if campaign is None or campaign.is_archived:
            raise NotFound("Campaign not found.")

        return cls._create_content(membership=membership, campaign=campaign, user=user, data=data,)

    @classmethod
    def _update_content(cls, *, membership, content_item, user, data, references=None):
        ContentPermission.require_edit(membership=membership, content_item=content_item)

        if content_item.status not in EDITABLE_CONTENT_STATUSES:
            raise ValidationError({
                "status": "Move the content to an editable status before modifying it.",
            })

        cls.validate_fields(data=data)

        if not ContentPermission.is_management(membership=membership):
            restricted_fields = set(data) & cls.MEMBER_RESTRICTED_FIELDS

            if restricted_fields:
                raise PermissionDenied("You cannot modify content assignment or publication settings.")

        if "publication_at" in data:
            cls.validate_publication_at(publication_at=data["publication_at"])

        data = cls.validate_references(
            workspace=membership.workspace, campaign=content_item.campaign, data=data, references=references,
        )

        update_fields = []

        for field, value in data.items():
            if getattr(content_item, field) == value:
                continue

            setattr(content_item, field, value)
            update_fields.append(field)

        if not update_fields:
            return content_item

        content_item.updated_by = user

        validate_content_model(content_item)
        # Every material edit advances identity, including an edit back to
        # previously approved text. Operational changes do not.
        if set(update_fields) & CONTENT_APPROVAL_SNAPSHOT_FIELDS:
            content_item.approval_revision += 1
            update_fields.append("approval_revision")

        content_item.save(update_fields=[*update_fields, "updated_by", "updated_at"])

        ContentApprovalService.handle_content_mutation(
            workspace=membership.workspace, content_item=content_item, user=user,
        )

        return content_item

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, content_id, user, data):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        content_item = cls.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        return cls._update_content(membership=membership, content_item=content_item, user=user, data=data,)

    @classmethod
    def _change_status(cls, *, membership, content_item, user, new_status, comment=""):
        ContentPermission.require_status_change(
            membership=membership, content_item=content_item, new_status=new_status,
        )

        ContentApprovalService.validate_manual_status_transition(
            workspace=membership.workspace, content_item=content_item, new_status=new_status,
        )

        previous_status = content_item.status

        if previous_status == new_status:
            return content_item

        allowed_transitions = CONTENT_STATUS_TRANSITIONS.get(previous_status, set())

        if new_status not in allowed_transitions:
            raise ValidationError({
                "status": f"Transition from {previous_status} to {new_status} is not allowed.",
            })

        if new_status in PUBLICATION_DATE_REQUIRED_STATUSES and content_item.publication_at is None:
            raise ValidationError({
                "publication_at": "Publication date is required for this status.",
            })

        content_item.status = new_status
        content_item.updated_by = user

        update_fields = ["status", "updated_by", "updated_at"]

        if new_status == ContentStatus.PUBLISHED:
            content_item.published_at = timezone.now()
            update_fields.append("published_at")

        validate_content_model(content_item)
        content_item.save(update_fields=update_fields)

        cls.create_status_history(
            content_item=content_item, previous_status=previous_status,
            new_status=new_status, user=user, comment=comment,
        )

        return content_item

    @classmethod
    @transaction.atomic
    def change_status(cls, *, workspace_id, content_id, user, new_status, comment=""):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        content_item = cls.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        return cls._change_status(
            membership=membership, content_item=content_item,
            user=user, new_status=new_status, comment=comment,
        )

    @classmethod
    @transaction.atomic
    def archive(cls, *, workspace_id, content_id, user):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        content_item = cls.get_content_item(
            workspace=membership.workspace, content_id=content_id,
            include_archived=True, lock=True,
        )

        if content_item.is_archived:
            ContentApprovalService.handle_content_archived(
                workspace=membership.workspace, content_item=content_item, user=user,
            )
            return content_item

        ContentPermission.require_active_content(membership=membership, content_item=content_item,)

        content_item.is_archived = True
        content_item.archived_at = timezone.now()
        content_item.updated_by = user

        content_item.save(update_fields=[
            "is_archived", "archived_at", "updated_by", "updated_at",
        ])

        ContentApprovalService.handle_content_archived(
            workspace=membership.workspace, content_item=content_item, user=user,
        )

        return content_item

    @classmethod
    def _duplicate_content(cls, *, membership, original, campaign, user, data=None):
        ContentPermission.require_management(membership=membership)
        ContentPermission.require_active_content(membership=membership, content_item=original,)

        duplicate_data = {
            field: deepcopy(getattr(original, field))
            for field in cls.DUPLICATE_FIELDS
        }

        duplicate_data["title"] = f"{original.title[:248]} (Copy)"
        duplicate_data.update(data or {})
        duplicate_data["status"] = ContentStatus.DRAFT

        return cls._create_content(
            membership=membership, campaign=campaign,
            user=user, data=duplicate_data,
        )

    @classmethod
    @transaction.atomic
    def duplicate(cls, *, workspace_id, content_id, user, title=None):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        original = cls.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        data = {"title": title} if title else {}

        return cls._duplicate_content(
            membership=membership, original=original,
            campaign=original.campaign, user=user, data=data,
        )

    @classmethod
    def get_history(cls, *, workspace_id, content_id, user):
        content_item = cls.get_details(
            workspace_id=workspace_id, content_id=content_id, user=user,
        )

        return ContentSelector.get_status_history(content_item=content_item)

class ContentDefinitionService:
    MODEL_MAP = {
        "platform": ContentPlatform,
        "format": ContentFormat,
    }

    @classmethod
    def get_model(cls, *, definition_type):
        model = cls.MODEL_MAP.get(definition_type)

        if model is None:
            raise ValidationError({"definition_type": "Unknown content definition type."})

        return model

    @classmethod
    def get_definition(cls, *, workspace, definition_type, definition_id, lock=False):
        model = cls.get_model(definition_type=definition_type)

        queryset = model.objects.filter(id=definition_id, workspace=workspace)

        if lock:
            queryset = queryset.select_for_update()

        definition = queryset.first()

        if definition is None:
            raise NotFound("Content definition not found.")

        return definition

    @classmethod
    def get_list(cls, *, workspace_id, user, definition_type):
        membership = ContentPermission.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_view(membership=membership)

        cls.get_model(definition_type=definition_type)

        if definition_type == "platform":
            return ContentPlatformSelector.get_platforms(workspace=membership.workspace)

        return ContentFormatSelector.get_formats(workspace=membership.workspace)

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, definition_type, data):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        model = cls.get_model(definition_type=definition_type)

        definition = model(
            workspace=membership.workspace, code=data["code"].strip().lower(),
            name=data["name"].strip(), is_default=False,
        )

        validate_content_model(definition)

        try:
            with transaction.atomic():
                definition.save()
        except IntegrityError as exc:
            raise ValidationError({
                "code": "This code already exists in the workspace.",
            }) from exc

        return definition

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, definition_type, definition_id, data):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        definition = cls.get_definition(
            workspace=membership.workspace, definition_type=definition_type,
            definition_id=definition_id, lock=True,
        )

        if definition.is_default:
            raise ValidationError({
                "definition": "Default definitions cannot be modified.",
            })

        update_fields = []

        for field in ("name", "code"):
            if field not in data:
                continue

            value = data[field].strip()

            if field == "code":
                value = value.lower()

            if getattr(definition, field) != value:
                setattr(definition, field, value)
                update_fields.append(field)

        if not update_fields:
            return definition

        # Names and codes are part of frozen approval snapshots.
        from campaignflow.approvals.models import ApprovalRequest

        reference_field = "platform_id" if definition_type == "platform" else "content_format_id"
        if ApprovalRequest.objects.filter(
            workspace=membership.workspace,
            content_item__campaign__workspace=membership.workspace,
            **{f"content_item__{reference_field}": definition.id},
        ).exists():
            raise ValidationError({
                "definition": "Definitions referenced by approval-managed content cannot be modified. Create a new definition instead.",
            })

        validate_content_model(definition)

        try:
            with transaction.atomic():
                definition.save(update_fields=[*update_fields, "updated_at"])
        except IntegrityError as exc:
            raise ValidationError({"code": "This code already exists in the workspace."}) from exc

        return definition

    @classmethod
    @transaction.atomic
    def delete(cls, *, workspace_id, user, definition_type, definition_id):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        definition = cls.get_definition(
            workspace=membership.workspace, definition_type=definition_type,
            definition_id=definition_id, lock=True,
        )

        if definition.is_default:
            raise ValidationError({"definition": "Default definitions cannot be deleted."})

        try:
            with transaction.atomic():
                definition.delete()
        except ProtectedError as exc:
            raise ValidationError({
                "definition": "This definition is already used by existing content.",
            }) from exc


class ContentCalendarService:

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = ContentPermission.get_membership(
            workspace_id=workspace_id, user=user,
        )

        ContentPermission.require_view(membership=membership)

        return membership

    @staticmethod
    def prepare_filters(*, workspace, filters=None, campaign_id=None):
        filters = dict(filters or {})

        if campaign_id is not None:
            requested_campaigns = filters.get("campaign_ids")

            if requested_campaigns and set(requested_campaigns) != {campaign_id}:
                raise ValidationError({
                    "campaign_ids": "Campaign filter conflicts with the requested campaign.",
                })

            filters["campaign_ids"] = [campaign_id]

        campaign_ids = set(filters.get("campaign_ids") or [])
        if campaign_ids:
            campaigns = ContentSelector.get_campaigns_by_ids(workspace=workspace, campaign_ids=campaign_ids)
            if set(campaigns) != campaign_ids:
                raise NotFound("Campaign not found.")

        return filters

    @staticmethod
    def get_period(*, workspace, filters):
        return CalendarPeriod.resolve(
            workspace=workspace, view=filters.get("view", CalendarView.MONTH),
            reference_date=filters.get("reference_date"),
            date_from=filters.get("date_from"), date_to=filters.get("date_to"),
        )

    @staticmethod
    def get_visible_conflicts(*, workspace, period, content_items):
        visible_ids = {item.id for item in content_items}

        if not visible_ids:
            return []

        candidates = ContentCalendarSelector.get_conflict_candidates(
            workspace=workspace, period=period,
        )

        conflicts = CalendarConflictDetector.detect(
            content_items=candidates.iterator(chunk_size=1000),
            timezone_name=workspace.timezone,
        )

        return [
            conflict for conflict in conflicts
            if visible_ids.intersection(conflict["content_ids"])
        ]

    @classmethod
    def get_calendar(cls, *, workspace_id, user, filters=None, campaign_id=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        workspace = membership.workspace

        filters = cls.prepare_filters(
            workspace=workspace, filters=filters, campaign_id=campaign_id,
        )

        period = cls.get_period(workspace=workspace, filters=filters)

        content_items = list(ContentCalendarSelector.get_calendar_events(
            workspace=workspace, period=period, filters=filters, lightweight=True,
        ))

        unscheduled_count = ContentCalendarSelector.get_unscheduled_count(
            workspace=workspace, filters=filters,
        )

        now = timezone.now()

        return {
            "workspace_id": workspace.id,
            "campaign_id": campaign_id,
            "period": period,
            "navigation": CalendarPeriod.get_navigation(period=period),
            "summary": CalendarCalculator.get_summary(
                content_items=content_items, period=period,
                unscheduled_count=unscheduled_count, now=now,
            ),
            "days": CalendarCalculator.group_by_date(
                content_items=content_items, period=period,
            ),
            "conflicts": cls.get_visible_conflicts(
                workspace=workspace, period=period, content_items=content_items,
            ),
            "membership": membership,
        }

    @classmethod
    def get_summary(cls, *, workspace_id, user, filters=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        workspace = membership.workspace

        filters = cls.prepare_filters(workspace=workspace, filters=filters)
        period = cls.get_period(workspace=workspace, filters=filters)

        content_items = ContentCalendarSelector.get_calendar_events(
            workspace=workspace, period=period, filters=filters, lightweight=True,
        ).iterator(chunk_size=1000)

        unscheduled_count = ContentCalendarSelector.get_unscheduled_count(
            workspace=workspace, filters=filters,
        )

        return {
            "workspace_id": workspace.id,
            "period": period,
            "summary": CalendarCalculator.get_summary(
                content_items=content_items, period=period,
                unscheduled_count=unscheduled_count, now=timezone.now(),
            ),
        }

    @classmethod
    def get_unscheduled(cls, *, workspace_id, user, filters=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        workspace = membership.workspace

        filters = cls.prepare_filters(workspace=workspace, filters=filters)

        queryset = ContentCalendarSelector.get_unscheduled_content(
            workspace=workspace, filters=filters,
        )

        return queryset, membership

    @classmethod
    def get_conflicts(cls, *, workspace_id, user, filters=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)
        workspace = membership.workspace

        filters = cls.prepare_filters(workspace=workspace, filters=filters)
        period = cls.get_period(workspace=workspace, filters=filters)

        content_items = list(ContentCalendarSelector.get_calendar_events(
            workspace=workspace, period=period, filters=filters,
        ).select_related(None).defer(None).only("id"))

        conflicts = cls.get_visible_conflicts(
            workspace=workspace, period=period, content_items=content_items,
        )

        return {
            "workspace_id": workspace.id,
            "period": period,
            "total_conflicts": len(conflicts),
            "conflicts": conflicts,
        }

    @staticmethod
    def _reschedule_content(*, membership, content_item, user, publication_at):
        ContentPermission.require_reschedule(
            membership=membership, content_item=content_item,
        )

        ContentService.validate_publication_at(publication_at=publication_at)

        return ContentService._update_content(
            membership=membership, content_item=content_item,
            user=user, data={"publication_at": publication_at},
        )

    @classmethod
    @transaction.atomic
    def reschedule(cls, *, workspace_id, content_id, user, publication_at):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        content_item = ContentService.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        updated_item = cls._reschedule_content(
            membership=membership, content_item=content_item,
            user=user, publication_at=publication_at,
        )

        return updated_item, membership

    @classmethod
    @transaction.atomic
    def bulk_reschedule(cls, *, workspace_id, user, items):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_management(membership=membership)

        if not items:
            raise ValidationError({"items": "At least one content item is required."})

        if len(items) > MAX_BULK_RESCHEDULE_ITEMS:
            raise ValidationError({
                "items": f"Maximum {MAX_BULK_RESCHEDULE_ITEMS} items are allowed.",
            })

        content_ids = [item["content_id"] for item in items]

        if len(content_ids) != len(set(content_ids)):
            raise ValidationError({"items": "Duplicate content IDs are not allowed."})

        lock_content_campaigns(workspace=membership.workspace, content_ids=content_ids)

        content_items = ContentCalendarSelector.get_locked_content_items(
            workspace=membership.workspace, content_ids=content_ids,
        )

        content_map = {item.id: item for item in content_items}

        if set(content_ids) != set(content_map):
            raise NotFound("One or more content items were not found.")

        for item in items:
            content_item = content_map[item["content_id"]]

            ContentPermission.require_reschedule(
                membership=membership, content_item=content_item,
            )

            ContentService.validate_publication_at(publication_at=item["publication_at"],)

        updated_items = []
        changed_count = 0

        for item in items:
            content_item = content_map[item["content_id"]]
            publication_at = item["publication_at"]

            if content_item.publication_at == publication_at:
                updated_items.append(content_item)
                continue

            updated_item = cls._reschedule_content(
                membership=membership, content_item=content_item,
                user=user, publication_at=publication_at,
            )

            updated_items.append(updated_item)
            changed_count += 1

        return {
            "workspace_id": membership.workspace_id,
            "requested_count": len(items),
            "updated_count": changed_count,
            "items": updated_items,
            "membership": membership,
        }

class PostingPlanService:

    @staticmethod
    def get_membership(*, workspace_id, user):
        membership = ContentPermission.get_membership(workspace_id=workspace_id, user=user)
        ContentPermission.require_view(membership=membership)

        return membership

    @classmethod
    def get_list(cls, *, workspace_id, user, filters=None, campaign_id=None):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        filters = ContentCalendarService.prepare_filters(
            workspace=membership.workspace, filters=filters, campaign_id=campaign_id,
        )

        queryset = PostingPlanSelector.get_queryset(
            workspace=membership.workspace, filters=filters,
        )

        return queryset, membership

    @classmethod
    def get_summary(cls, *, workspace_id, user, filters=None, campaign_id=None):
        queryset, membership = cls.get_list(
            workspace_id=workspace_id, user=user,
            filters=filters, campaign_id=campaign_id,
        )

        return {
            "workspace_id": membership.workspace_id,
            "summary": PostingPlanSelector.get_summary(queryset=queryset),
        }

    @classmethod
    def get_columns(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        return {
            "workspace_id": membership.workspace_id,
            "columns": PostingPlanColumns.get_columns(workspace=membership.workspace),
        }

    @staticmethod
    def validate_version(*, content_item, expected_updated_at):
        if expected_updated_at is None or timezone.is_naive(expected_updated_at):
            raise ValidationError({
                "expected_updated_at": "A timezone-aware version is required.",
            })

        if content_item.updated_at != expected_updated_at:
            raise PostingPlanConflict(
                content_id=content_item.id, updated_at=content_item.updated_at,
            )

    @classmethod
    def _validate_update(cls, *, membership, content_item, data):
        changes = dict(data)

        expected_updated_at = changes.pop("expected_updated_at", None)
        new_status = changes.pop("status", None)
        status_comment = changes.pop("status_comment", "")

        ContentPermission.require_active_content(
            membership=membership, content_item=content_item,
        )

        if not changes and new_status is None:
            raise ValidationError("At least one editable field is required.")

        if status_comment and new_status is None:
            raise ValidationError({
                "status_comment": "A status is required when providing a status comment.",
            })

        if changes:
            ContentPermission.require_edit(
                membership=membership, content_item=content_item,
            )

            ContentService.validate_fields(data=changes)

            if content_item.status not in EDITABLE_CONTENT_STATUSES:
                raise ValidationError({
                    "status": "Content cannot be edited in its current status.",
                })

            if not ContentPermission.is_management(membership=membership):
                if set(changes) & ContentService.MEMBER_RESTRICTED_FIELDS:
                    raise PermissionDenied(
                        "You cannot modify content assignment or publication settings."
                    )

        if new_status is not None:
            ContentPermission.require_status_change(membership=membership, content_item=content_item, new_status=new_status,)

            allowed_transitions = CONTENT_STATUS_TRANSITIONS.get(content_item.status, set(),)

            if new_status != content_item.status and new_status not in allowed_transitions:
                raise ValidationError({
                    "status": f"Transition from {content_item.status} to {new_status} is not allowed.",
                })

        if "publication_at" in changes:
            ContentPermission.require_reschedule(membership=membership, content_item=content_item,)

            ContentService.validate_publication_at(publication_at=changes["publication_at"],)

        cls.validate_version(
            content_item=content_item, expected_updated_at=expected_updated_at,
        )

        final_status = new_status if new_status is not None else content_item.status
        final_publication_at = changes.get("publication_at", content_item.publication_at)

        if final_status in PUBLICATION_DATE_REQUIRED_STATUSES and final_publication_at is None:
            raise ValidationError({
                "publication_at": "Publication date is required for this status.",
            })

        return changes, new_status, status_comment

    @classmethod
    def _update_content(cls, *, membership, content_item, user, data, references=None, validated=None):
        changes, new_status, status_comment = validated if validated is not None else cls._validate_update(
            membership=membership, content_item=content_item, data=data,
        )

        if changes:
            content_item = ContentService._update_content(
                membership=membership, content_item=content_item,
                user=user, data=changes, references=references,
            )

        if new_status is not None:
            content_item = ContentService._change_status(
                membership=membership, content_item=content_item,
                user=user, new_status=new_status, comment=status_comment,
            )

        return content_item

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, content_id, user, data):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        content_item = ContentService.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        content_item = cls._update_content(
            membership=membership, content_item=content_item, user=user, data=data,
        )

        return content_item, membership

    @staticmethod
    def validate_bulk_items(*, items):
        if not items:
            raise ValidationError({
                "items": "At least one item is required.",
            })

        if len(items) > MAX_POSTING_PLAN_BULK_ITEMS:
            raise ValidationError({
                "items": f"Maximum {MAX_POSTING_PLAN_BULK_ITEMS} items are allowed.",
            })

    @classmethod
    @transaction.atomic
    def bulk_update(cls, *, workspace_id, user, items):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        cls.validate_bulk_items(items=items)

        content_ids = [item["content_id"] for item in items]

        if len(content_ids) != len(set(content_ids)):
            raise ValidationError({
                "items": "Duplicate content IDs are not allowed.",
            })

        lock_content_campaigns(workspace=membership.workspace, content_ids=content_ids)

        locked_items = ContentCalendarSelector.get_locked_content_items(
            workspace=membership.workspace, content_ids=content_ids,
        )

        content_map = {item.id: item for item in locked_items}

        if set(content_ids) != set(content_map):
            raise NotFound("One or more content items were not found.")

        validated_items = {}
        for item in items:
            validated_items[item["content_id"]] = cls._validate_update(
                membership=membership,
                content_item=content_map[item["content_id"]],
                data=item["changes"],
            )

        references = ContentService.load_references(workspace=membership.workspace, items=[item["changes"] for item in items])
        updated_items = []

        for item in items:
            updated_item = cls._update_content(
                membership=membership,
                content_item=content_map[item["content_id"]],
                user=user, data=item["changes"], references=references, validated=validated_items[item["content_id"]],
            )

            updated_items.append(updated_item)

        return {
            "workspace_id": membership.workspace_id,
            "requested_count": len(items),
            "processed_count": len(updated_items),
            "items": updated_items,
            "membership": membership,
        }

    @classmethod
    @transaction.atomic
    def bulk_create(cls, *, workspace_id, user, items):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        ContentPermission.require_management(membership=membership)

        cls.validate_bulk_items(items=items)

        campaign_ids = {item["campaign_id"] for item in items}
        campaigns = lock_content_campaigns(
            workspace=membership.workspace, campaign_ids=campaign_ids,
        )
        if set(campaigns) != campaign_ids or any(c.is_archived for c in campaigns.values()):
            raise NotFound("Campaign not found.")

        references = ContentService.load_references(workspace=membership.workspace, items=items)

        created_items = []

        for item in items:
            data = dict(item)
            campaign_id = data.pop("campaign_id")

            content_item = ContentService._create_content(
                membership=membership, campaign=campaigns[campaign_id],
                user=user, data=data, references=references,
            )

            created_items.append(content_item)

        return {
            "workspace_id": membership.workspace_id,
            "created_count": len(created_items),
            "items": created_items,
            "membership": membership,
        }

    @classmethod
    @transaction.atomic
    def duplicate(cls, *, workspace_id, content_id, user, data=None):
        membership = get_mutation_membership(workspace_id=workspace_id, user=user)

        ContentPermission.require_management(membership=membership)

        data = dict(data or {})

        allowed_fields = {
            "title", "campaign_id", "platform_id",
            "content_format_id", "publication_at",
        }

        unknown_fields = set(data) - allowed_fields

        if unknown_fields:
            raise ValidationError({
                field: "This field cannot be modified during duplication."
                for field in sorted(unknown_fields)
            })

        destination_id = data.pop("campaign_id", None)
        campaigns = lock_content_campaigns(
            workspace=membership.workspace, content_ids=[content_id],
            campaign_ids=[destination_id] if destination_id is not None else [],
        )
        original = ContentService.get_content_item(
            workspace=membership.workspace, content_id=content_id, lock=True,
        )

        campaign_id = destination_id or original.campaign_id
        campaign = campaigns.get(campaign_id)
        if campaign is None or campaign.is_archived:
            raise NotFound("Campaign not found.")

        duplicate = ContentService._duplicate_content(
            membership=membership, original=original,
            campaign=campaign, user=user, data=data,
        )

        return duplicate, membership

    @classmethod
    def get_preferences(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        preference = PostingPlanSelector.get_preference(
            workspace=membership.workspace, user=user,
        )

        return PostingPlanPreferences.serialize(preference=preference)

    @classmethod
    @transaction.atomic
    def update_preferences(cls, *, workspace_id, user, data):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        defaults = PostingPlanPreferences.get_defaults()
        unknown_fields = set(data) - set(defaults)

        if unknown_fields:
            raise ValidationError({
                field: "Unknown preference."
                for field in sorted(unknown_fields)
            })

        if not data:
            return cls.get_preferences(workspace_id=workspace_id, user=user)

        preference, _ = PostingPlanPreference.objects.select_for_update().get_or_create(
            workspace=membership.workspace, user=user, defaults=defaults,
        )

        update_fields = []

        for field, value in data.items():
            if getattr(preference, field) == value:
                continue

            setattr(preference, field, deepcopy(value))
            update_fields.append(field)

        if update_fields:
            validate_content_model(preference)
            preference.save(update_fields=[*update_fields, "updated_at"])

        return PostingPlanPreferences.serialize(preference=preference)

    @classmethod
    @transaction.atomic
    def reset_preferences(cls, *, workspace_id, user):
        membership = cls.get_membership(workspace_id=workspace_id, user=user)

        PostingPlanPreference.objects.filter(workspace=membership.workspace, user=user,).delete()

        return PostingPlanPreferences.serialize(preference=None)