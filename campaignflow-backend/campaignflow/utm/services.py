import structlog
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from campaignflow.content.approval_services import ContentApprovalService
from campaignflow.content.enums import ContentStatus
from campaignflow.content.permissions import ContentPermission
from campaignflow.content.services import get_mutation_membership, lock_content_campaigns

from .constants import UTM_MAX_BULK_ITEMS, UTM_MAX_NAME_LENGTH
from .enums import UTMNamingConvention, UTMVersionAction
from .exceptions import UTMConflict
from .models import UTMTemplate, UTMLink, UTMLinkVersion, UTMBatchReceipt
from .permissions import UTMPermission
from .selectors import UTMSelector as S, one
from .utils import UTMValueError, build_tracking_url, resolve_parameters, request_digest, validate_parameter_mapping

logger = structlog.get_logger(__name__)
PROTECTED_CONTENT = frozenset({ContentStatus.PUBLISHED, ContentStatus.CANCELLED})
REVIEW_STATES = frozenset({ContentStatus.IN_REVIEW, ContentStatus.APPROVED, ContentStatus.SCHEDULED})
TEMPLATE_FIELDS = frozenset({"name", "description", "parameters", "naming_convention"})
GENERATION_FIELDS = frozenset({"name", "destination_url", "parameters", "naming_convention", "template_id"})
TARGET_FIELDS = frozenset({"campaign_id", "content_item_id"})


def require_fields(data, allowed):
    if not isinstance(data, dict):
        raise ValidationError("Expected an object.")
    unknown = set(data) - allowed
    if unknown:
        raise ValidationError({"fields": "Unsupported UTM fields: " + ", ".join(sorted(unknown))})



def mutation_membership(workspace_id, user):
    UTMPermission.manage(workspace_id=workspace_id, user=user)
    membership = get_mutation_membership(workspace_id=workspace_id, user=user)
    ContentPermission.require_management(membership=membership)
    return membership


def check_revision(obj, expected):
    if expected is not None and obj.revision != expected:
        raise UTMConflict("The UTM resource revision changed. Refresh and retry.")


def check_content_revision(content, expected):
    if expected is not None and (content is None or content.approval_revision != expected):
        raise UTMConflict("The content revision changed. Refresh and retry.")


def log_event(event, obj):
    workspace_id, resource_id, revision = str(obj.workspace_id), str(obj.pk), obj.revision
    transaction.on_commit(lambda: logger.info(event, workspace_id=workspace_id, resource_id=resource_id, revision=revision), robust=True)


def validate_model(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc


def validate_utm_url(url, field):
    try:
        URLValidator(schemes=["http", "https"])(url)
    except DjangoValidationError as exc:
        raise ValidationError({field: exc.messages}) from exc


def validate_active_target(campaign, content=None):
    if campaign.is_archived or (campaign.client_id is not None and campaign.client.is_archived) or (content is not None and content.is_archived):
        raise ValidationError({"target": "Archived resources cannot receive UTM links."})


def lock_targets(workspace, *, campaign_ids=(), content_ids=(), active=True):
    # Shared lock order: Workspace -> Client -> Campaign -> Content -> UTM rows.
    campaign_ids, content_ids = set(campaign_ids), set(content_ids)
    lock_content_campaigns(workspace=workspace, content_ids=content_ids, campaign_ids=campaign_ids)
    contents = {item.pk: item for item in S.targets(workspace, active=active).filter(pk__in=content_ids).order_by("pk").select_for_update(of=("self",))}
    if set(contents) != content_ids:
        raise NotFound("One or more content items were not found.")
    campaign_ids.update(item.campaign_id for item in contents.values())
    campaigns = {item.pk: item for item in S.campaigns(workspace, active=active).filter(pk__in=campaign_ids).order_by("pk").select_for_update(of=("self",))}
    if set(campaigns) != campaign_ids:
        raise NotFound("One or more campaigns were not found.")
    for item in contents.values():
        item.campaign = campaigns[item.campaign_id]
    return campaigns, contents


def get_target(workspace, data, *, lock=False):
    content_id, campaign_id = data.get("content_item_id"), data.get("campaign_id")
    if bool(content_id) == bool(campaign_id):
        raise ValidationError("Provide exactly one target.")
    if lock:
        campaigns, contents = lock_targets(workspace, campaign_ids=[campaign_id] if campaign_id else [], content_ids=[content_id] if content_id else [])
        content = contents[content_id] if content_id else None
        return (content.campaign if content is not None else campaigns[campaign_id]), content
    if content_id:
        content = one(S.targets(workspace).filter(pk=content_id), message="Content item not found.")
        return content.campaign, content
    return one(S.campaigns(workspace).filter(pk=campaign_id), message="Campaign not found."), None


def template_values(data):
    try:
        return validate_parameter_mapping(data, template=True)
    except UTMValueError as exc:
        raise ValidationError({exc.field: str(exc)}) from exc


class UTMTemplateService:
    @staticmethod
    def validate_name(workspace, name, *, exclude_id=None):
        qs = S.templates(workspace).filter(name__iexact=name)
        if exclude_id is not None:
            qs = qs.exclude(pk=exclude_id)
        if qs.exists():
            raise UTMConflict("A template with this name already exists.")

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        require_fields(data, TEMPLATE_FIELDS)
        membership = mutation_membership(workspace_id, user)
        data = dict(data)
        data["parameters"] = template_values(data["parameters"])
        cls.validate_name(membership.workspace, data["name"])
        obj = UTMTemplate(workspace=membership.workspace, created_by=user, updated_by=user, **data)
        validate_model(obj)
        obj.save(force_insert=True)
        log_event("utm_template_created", obj)
        return obj

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, template_id, data):
        require_fields(data, TEMPLATE_FIELDS | {"expected_revision"})
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        data = dict(data)
        expected = data.pop("expected_revision")
        obj = S.template(workspace, template_id, active=True, lock=True)
        check_revision(obj, expected)
        data["parameters"] = template_values(data["parameters"])
        cls.validate_name(workspace, data["name"], exclude_id=obj.pk)
        changed = [key for key, value in data.items() if getattr(obj, key) != value]
        if not changed:
            return obj
        for key in changed:
            setattr(obj, key, data[key])
        obj.updated_by, obj.revision = user, obj.revision + 1
        validate_model(obj)
        obj.save(update_fields=[*changed, "updated_by", "revision", "updated_at"])
        log_event("utm_template_updated", obj)
        return obj

    @staticmethod
    @transaction.atomic
    def set_archived(*, workspace_id, user, template_id, expected_revision, archived):
        membership = mutation_membership(workspace_id, user)
        obj = S.template(membership.workspace, template_id, lock=True)
        check_revision(obj, expected_revision)
        if obj.is_archived == archived:
            return obj
        obj.is_archived, obj.archived_at = archived, timezone.now() if archived else None
        obj.updated_by, obj.revision = user, obj.revision + 1
        obj.save(update_fields=["is_archived", "archived_at", "updated_by", "revision", "updated_at"])
        log_event("utm_template_archive_changed", obj)
        return obj


class UTMGenerationService:
    @staticmethod
    def prepare(*, campaign, content, data, template=None, existing=None, reuse_previous=True):
        raw_name = data.get("name") or (existing.name if existing is not None else (content.title[:UTM_MAX_NAME_LENGTH] if content is not None else ""))
        if not raw_name.strip():
            raise ValidationError({"name": "A link name is required."})
        destination = data.get("destination_url")
        if destination is None:
            destination = (content.destination_url if content is not None else "") or (existing.destination_url if existing is not None else "")
        if not destination:
            raise ValidationError({"destination_url": "A destination URL is required."})
        # PATCH of an existing link uses the frozen resolved parameters unless
        # template_id is explicitly supplied (null resets to automatic defaults).
        keep_previous = reuse_previous and existing is not None and "template_id" not in data
        context = {"campaign": campaign.name, "campaign_id": str(campaign.pk), "client": campaign.client.name if campaign.client_id else ""}
        defaults = {"utm_medium": "organic_social", "utm_campaign": "{campaign}"}
        if content is not None:
            context.update({"platform": content.platform.code, "content": content.title, "content_id": str(content.pk)})
            defaults.update({"utm_source": "{platform}", "utm_content": content.title[:180] + "_" + content.pk.hex})
            # Auto-generated title is literal; do not interpret braces in a title.
            context["content"] = content.title[:180] + "_" + content.pk.hex
            defaults["utm_content"] = "{content}"
        naming = data.get("naming_convention") or (existing.naming_convention if keep_previous else (template.naming_convention if template else UTMNamingConvention.SLUG))
        overrides = dict(data.get("parameters", {}))
        if keep_previous:
            overrides = {**existing.parameters, **overrides}
            defaults = {}
        try:
            parameters = resolve_parameters(context=context, defaults=defaults, template_values=template.parameters if template is not None and not keep_previous else None, overrides=overrides, naming=naming)
            destination, tracking = build_tracking_url(destination, parameters)
        except UTMValueError as exc:
            raise ValidationError({exc.field: str(exc)}) from exc
        validate_utm_url(destination, "destination_url")
        validate_utm_url(tracking, "tracking_url")
        return {
            "name": raw_name, "destination_url": destination, "tracking_url": tracking, "parameters": parameters, "naming_convention": naming,
            "template_id": existing.template_id if keep_previous else template.pk if template is not None else None,
            "template_revision": existing.template_revision if keep_previous else template.revision if template is not None else None,
        }

    @classmethod
    def preview(cls, *, workspace_id, user, data):
        require_fields(data, GENERATION_FIELDS | TARGET_FIELDS)
        membership = UTMPermission.view(workspace_id=workspace_id, user=user)
        workspace = membership.workspace
        campaign, content = get_target(workspace, data)
        template = S.template(workspace, data["template_id"], active=True) if data.get("template_id") else None
        return {"campaign_id": campaign.pk, "content_item_id": content.pk if content else None, **cls.prepare(campaign=campaign, content=content, data=data, template=template)}


class UTMContentService:
    @staticmethod
    def apply(*, workspace, content, user, destination_url, tracking_url):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Applying a UTM URL requires an atomic transaction and locked target.")
        ContentApprovalService.validate_content_scope(workspace=workspace, content_item=content)
        if content.status in PROTECTED_CONTENT:
            raise ValidationError({"content_item": "Published or cancelled content cannot be modified."})
        if content.destination_url == destination_url and content.utm_url == tracking_url:
            return False
        # Both values are already validated by the generator. Bump exactly once
        # for the pair; approval history stays immutable.
        content.destination_url, content.utm_url = destination_url, tracking_url
        content.approval_revision += 1
        content.updated_by = user
        content.save(update_fields=["destination_url", "utm_url", "approval_revision", "updated_by", "updated_at"])
        ContentApprovalService.handle_content_mutation(workspace=workspace, content_item=content, user=user)
        if content.status in REVIEW_STATES:
            raise UTMConflict("The content approval state could not be invalidated safely.")
        return True


class UTMLinkService:
    @staticmethod
    def validate_name(workspace, campaign, content, name, *, exclude_id=None):
        if content is not None:
            return
        qs = S.links(workspace).filter(campaign=campaign, content_item__isnull=True, name__iexact=name)
        if exclude_id:
            qs = qs.exclude(pk=exclude_id)
        if qs.exists():
            raise UTMConflict("A campaign tracking link with this name already exists.")

    @staticmethod
    def record_version(link, user, action, *, applied_revision=None):
        return UTMLinkVersion.objects.create(
            link=link, revision=link.revision, action=action, name=link.name, destination_url=link.destination_url,
            tracking_url=link.tracking_url, parameters=link.parameters, naming_convention=link.naming_convention,
            template_id_snapshot=link.template_id, template_revision=link.template_revision, is_archived=link.is_archived,
            applied_content_revision=applied_revision, created_by=user,
        )

    @classmethod
    def save_generated(cls, *, workspace, campaign, content, user, data, template=None, existing=None, latest=None, reuse_previous=True):
        validate_active_target(campaign, content)
        if existing is not None and existing.is_archived:
            raise UTMConflict("Restore the archived link before generating a new version.")
        check_content_revision(content, data.get("expected_content_revision"))
        if data.get("expected_link_revision") is not None:
            if existing is None:
                raise UTMConflict("The requested existing link was not found.")
            check_revision(existing, data["expected_link_revision"])
        spec = UTMGenerationService.prepare(campaign=campaign, content=content, data=data, template=template, existing=existing, reuse_previous=reuse_previous)
        cls.validate_name(workspace, campaign, content, spec["name"], exclude_id=existing.pk if existing is not None else None)
        # Scope is taken exclusively from locked server-side resources.
        link = existing if existing is not None else UTMLink(workspace=workspace, campaign=campaign, client_id=campaign.client_id, content_item=content, created_by=user, updated_by=user)
        changed = list(spec) if existing is None else [key for key, value in spec.items() if getattr(link, key) != value]
        for key in changed:
            setattr(link, key, spec[key])
        applied_revision, content_changed = None, False
        if data.get("apply_to_content", True) and content is not None:
            content_changed = UTMContentService.apply(workspace=workspace, content=content, user=user, destination_url=link.destination_url, tracking_url=link.tracking_url)
            applied_revision = content.approval_revision
        if existing is None:
            # The input values and all foreign-key scopes were validated in the
            # generation/target selectors; DB constraints enforce uniqueness.
            link.save(force_insert=True)
            version = cls.record_version(link, user, UTMVersionAction.GENERATED, applied_revision=applied_revision)
        else:
            latest = latest if latest is not None else S.versions(workspace, link_id=link.pk).filter(revision=link.revision).first()
            if latest is None:
                raise UTMConflict("Tracking link history is inconsistent.")
            if not changed and not content_changed and (applied_revision is None or latest.applied_content_revision == applied_revision):
                return link, latest
            link.updated_by, link.revision = user, link.revision + 1
            link.save(update_fields=[*changed, "updated_by", "revision", "updated_at"])
            action = UTMVersionAction.GENERATED if changed else UTMVersionAction.APPLIED
            version = cls.record_version(link, user, action, applied_revision=applied_revision)
        log_event("utm_link_version_created", link)
        return link, version

    @classmethod
    @transaction.atomic
    def create(cls, *, workspace_id, user, data):
        require_fields(data, GENERATION_FIELDS | TARGET_FIELDS | {"apply_to_content", "expected_content_revision"})
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        campaign, content = get_target(workspace, data, lock=True)
        if content is not None and S.links(workspace).filter(content_item=content).exists():
            raise UTMConflict("This content item already has a managed tracking link.")
        template = S.template(workspace, data["template_id"], active=True, lock=True) if data.get("template_id") else None
        link, _ = cls.save_generated(workspace=workspace, campaign=campaign, content=content, user=user, data=data, template=template)
        return S.link_for_output(workspace, link.pk)

    @staticmethod
    def lock_link_scope(workspace, link_id, *, active=True):
        reference = S.link(workspace, link_id)
        campaigns, contents = lock_targets(workspace, campaign_ids=[reference.campaign_id], content_ids=[reference.content_item_id] if reference.content_item_id else [], active=active)
        link = S.link(workspace, link_id, lock=True)
        if (link.campaign_id, link.client_id, link.content_item_id) != (reference.campaign_id, reference.client_id, reference.content_item_id):
            raise UTMConflict("Tracking link scope changed.")
        return link, campaigns[link.campaign_id], contents.get(link.content_item_id)

    @classmethod
    @transaction.atomic
    def update(cls, *, workspace_id, user, link_id, data):
        require_fields(data, GENERATION_FIELDS | {"expected_revision", "apply_to_content", "expected_content_revision"})
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        link, campaign, content = cls.lock_link_scope(workspace, link_id)
        check_revision(link, data["expected_revision"])
        template = S.template(workspace, data["template_id"], active=True, lock=True) if data.get("template_id") else None
        link, _ = cls.save_generated(workspace=workspace, campaign=campaign, content=content, user=user, data=data, template=template, existing=link)
        return S.link_for_output(workspace, link.pk)

    @classmethod
    @transaction.atomic
    def apply(cls, *, workspace_id, user, link_id, expected_revision, expected_content_revision=None):
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        link, campaign, content = cls.lock_link_scope(workspace, link_id)
        check_revision(link, expected_revision)
        check_content_revision(content, expected_content_revision)
        if link.is_archived or content is None:
            raise UTMConflict("Only an active content tracking link can be applied.")
        validate_active_target(campaign, content)
        validate_utm_url(link.destination_url, "destination_url")
        validate_utm_url(link.tracking_url, "tracking_url")
        changed = UTMContentService.apply(workspace=workspace, content=content, user=user, destination_url=link.destination_url, tracking_url=link.tracking_url)
        latest = S.versions(workspace, link_id=link.pk).filter(revision=link.revision).first()
        if latest is None:
            raise UTMConflict("Tracking link history is inconsistent.")
        if changed or latest.applied_content_revision != content.approval_revision:
            link.revision += 1
            link.updated_by = user
            link.save(update_fields=["revision", "updated_by", "updated_at"])
            cls.record_version(link, user, UTMVersionAction.APPLIED, applied_revision=content.approval_revision)
            log_event("utm_link_applied", link)
        return S.link_for_output(workspace, link.pk)

    @classmethod
    @transaction.atomic
    def set_archived(cls, *, workspace_id, user, link_id, expected_revision, archived):
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        link, campaign, content = cls.lock_link_scope(workspace, link_id, active=not archived)
        check_revision(link, expected_revision)
        if link.is_archived == archived:
            return S.link_for_output(workspace, link.pk)
        link.is_archived, link.archived_at = archived, timezone.now() if archived else None
        link.updated_by, link.revision = user, link.revision + 1
        link.save(update_fields=["is_archived", "archived_at", "updated_by", "revision", "updated_at"])
        cls.record_version(link, user, UTMVersionAction.ARCHIVED if archived else UTMVersionAction.RESTORED)
        log_event("utm_link_archive_changed", link)
        # Archive is a management action; do not silently remove or reapply a
        # URL already used on a published post.
        return S.link_for_output(workspace, link.pk)

    @staticmethod
    def receipt_versions(workspace, receipt):
        versions = S.versions(workspace).filter(pk__in=receipt.version_ids).select_related("link")
        by_id = {str(item.pk): item for item in versions}
        if set(by_id) != set(receipt.version_ids):
            raise UTMConflict("The earlier batch of UTM results is no longer available in this scope.")
        return [by_id[pk] for pk in receipt.version_ids]

    @classmethod
    @transaction.atomic
    def bulk_generate(cls, *, workspace_id, user, data):
        require_fields(data, {"request_key", "template_id", "naming_convention", "parameters", "items", "apply_to_content"})
        membership = mutation_membership(workspace_id, user)
        workspace = membership.workspace
        items = list(data["items"])
        for item in items:
            require_fields(item, GENERATION_FIELDS | {"content_item_id", "expected_content_revision", "expected_link_revision"})
        ids = [item["content_item_id"] for item in items]
        if not ids or len(ids) > UTM_MAX_BULK_ITEMS or len(ids) != len(set(ids)):
            raise ValidationError({"items": "Provide between 1 and 100 distinct content items."})
        digest = request_digest({key: value for key, value in data.items() if key != "request_key"})
        receipt = S.receipt(workspace, user, data["request_key"])
        if receipt is not None:
            if receipt.digest != digest:
                raise UTMConflict("This request key is already associated with a different payload.")
            return receipt, cls.receipt_versions(workspace, receipt), True
        _, contents = lock_targets(workspace, content_ids=ids)
        template_ids = {item.get("template_id", data.get("template_id")) for item in items} - {None}
        templates = {obj.pk: obj for obj in S.templates(workspace).filter(pk__in=template_ids, is_archived=False).order_by("pk").select_for_update(of=("self",))}
        if set(templates) != template_ids:
            raise NotFound("One or more active UTM templates were not found.")
        links = {obj.content_item_id: obj for obj in S.links(workspace).filter(content_item_id__in=ids).order_by("pk").select_for_update(of=("self",))}
        latest = {obj.link_id: obj for obj in S.versions(workspace).filter(link_id__in=[link.pk for link in links.values()], revision=F("link__revision"))}
        versions = {}
        # Lock order is deterministic; execution order is deterministic too.
        for item in sorted(items, key=lambda value: str(value["content_item_id"])):
            content = contents[item["content_item_id"]]
            spec = {**{key: data[key] for key in ("template_id", "naming_convention") if key in data}, **item, "apply_to_content": data.get("apply_to_content", True)}
            spec["parameters"] = {**data.get("parameters", {}), **item.get("parameters", {})}
            link = links.get(content.pk)
            if link is not None and link.pk not in latest:
                raise UTMConflict("Tracking link history is inconsistent.")
            _, version = cls.save_generated(workspace=workspace, campaign=content.campaign, content=content, user=user, data=spec, template=templates.get(spec.get("template_id")), existing=link, latest=latest.get(link.pk) if link else None, reuse_previous=False)
            versions[content.pk] = version
        receipt = UTMBatchReceipt.objects.create(workspace=workspace, requested_by=user, request_key=data["request_key"], digest=digest, version_ids=[str(versions[pk].pk) for pk in ids])
        transaction.on_commit(lambda: logger.info("utm_bulk_generated", workspace_id=str(workspace.pk), batch_id=str(receipt.pk), item_count=len(ids)), robust=True)
        return receipt, cls.receipt_versions(workspace, receipt), False
