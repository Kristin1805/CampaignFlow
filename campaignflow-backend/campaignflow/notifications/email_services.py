import uuid
from datetime import timedelta
from smtplib import SMTPResponseException, SMTPRecipientsRefused

from django.conf import settings
from django.core.mail import EmailMessage
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
import structlog

from campaignflow.organization.models import WorkspaceInvitation
from .constants import MAX_EMAIL_ATTEMPTS, EMAIL_LEASE_SECONDS
from .enums import EmailMode, DeliveryStatus as D, AttemptStatus as A
from .models import EmailDelivery, EmailAttempt
from .selectors import NotificationSelector as S
from .services import preference
from .utils import key, retry_delay, notification_label

logger = structlog.get_logger(__name__)


def invitation_fernet():
    from cryptography.fernet import Fernet
    value = getattr(settings, "NOTIFICATIONS_INVITATION_ENCRYPTION_KEY", None)
    if not value:
        raise ImproperlyConfigured("NOTIFICATIONS_INVITATION_ENCRYPTION_KEY is required for CF-074 invitation delivery.")
    try:
        return Fernet(value.encode("ascii") if isinstance(value, str) else value)
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured("Invalid CF-074 invitation encryption key.") from exc


class InvitationNotificationService:
    @staticmethod
    def enqueue(*, invitation, token):
        if not transaction.get_connection().in_atomic_block:
            raise RuntimeError("Invitation delivery must be enqueued within the invitation transaction.")
        if WorkspaceInvitation.hash_token(token) != invitation.token_hash:
            raise ValueError("Invitation token mismatch.")
        now = timezone.now()
        encrypted = invitation_fernet().encrypt(token.encode("utf-8")).decode("ascii")
        delivery, _ = EmailDelivery.objects.get_or_create(dedupe_key=key("invitation", invitation.workspace_id, invitation.pk), defaults={"workspace_id": invitation.workspace_id, "invitation_id": invitation.pk, "mode": EmailMode.INVITATION, "due_at": now, "available_at": now, "encrypted_token": encrypted})
        return delivery.pk


class EmailDeliveryService:
    @staticmethod
    @transaction.atomic
    def claim_next():
        delivery = S.next_delivery()
        if delivery is None:
            return None
        now = timezone.now()
        delivery.status = D.SENDING
        delivery.attempts += 1
        delivery.claim_id = uuid.uuid4()
        delivery.lease_until = now + timedelta(seconds=EMAIL_LEASE_SECONDS)
        delivery.save(update_fields=["status", "attempts", "claim_id", "lease_until"])
        EmailAttempt.objects.create(delivery=delivery, number=delivery.attempts, claim_id=delivery.claim_id, started_at=now)
        return delivery.pk, delivery.claim_id

    @staticmethod
    def current_delivery(delivery_id, claim_id):
        return EmailDelivery.objects.filter(pk=delivery_id, status=D.SENDING, claim_id=claim_id, lease_until__gt=timezone.now()).select_related("workspace", "member__workspace", "member__user", "invitation").first()

    @staticmethod
    def build_message(delivery):
        # No sensitive task title, comment, client name, document data, or
        # approval decision is sent over email. Only sign-in notification.
        frontend = settings.FRONTEND_URL.rstrip("/")
        if not frontend.startswith(("https://", "http://")):
            raise ImproperlyConfigured("FRONTEND_URL must be an absolute web URL.")
        if delivery.mode == EmailMode.INVITATION:
            inv = delivery.invitation
            if inv is None or inv.workspace_id != delivery.workspace_id or inv.status != WorkspaceInvitation.Status.PENDING or inv.expires_at <= timezone.now():
                return None
            if S.members(delivery.workspace_id).filter(user__email__iexact=inv.email).exists():
                return None
            token = invitation_fernet().decrypt(delivery.encrypted_token.encode("ascii")).decode("utf-8")
            if WorkspaceInvitation.hash_token(token) != inv.token_hash:
                raise ValueError("Invitation token mismatch.")
            address = inv.email
            subject = "CampaignFlow workspace invitation"
            body = render_to_string("notifications/invitation.txt", {"workspace_name": delivery.workspace.name, "invitation_url": f"{frontend}/invitations/{token}"})
        else:
            member = delivery.member
            if member is None or member.workspace_id != delivery.workspace_id or not member.user.is_active or not member.user.email:
                return None
            # Recheck the live member role, active reviewer grant, target
            # visibility and per-category mode. No N+1 per digest item.
            prefs = {(row.member_id, row.category): row for row in S.preferences([member.pk])}
            categories = [category for category in delivery.notifications.values_list("category", flat=True).distinct().order_by() if preference(prefs, member.pk, category)[1] == delivery.mode]
            if not categories:
                return None
            visible = S.visible(member, inbox=False).filter(email_delivery_id=delivery.pk, category__in=categories)
            count = visible.count()
            if not count:
                return None
            address = member.user.email
            subject = "CampaignFlow notification" if delivery.mode == EmailMode.IMMEDIATE else "CampaignFlow notification digest"
            items = [{"label": notification_label(row["event__event_type"]), "url": f"{frontend}/workspaces/{delivery.workspace_id}/notifications/{row['id']}"} for row in visible.order_by("-created_at", "-pk").values("id", "event__event_type")[:25]]
            body = render_to_string("notifications/activity.txt", {"count": count, "items": items, "frontend_url": f"{frontend}/workspaces/{delivery.workspace_id}/notifications?channel=email"})
        # Same Message-ID across safe retried attempts (recipient server may
        # dedupe; SMTP does not promise exactly-once).
        message_id = f"<cf074.{delivery.pk}@campaignflow.invalid>"
        return EmailMessage(subject=subject, body=body, from_email=settings.DEFAULT_FROM_EMAIL, to=[address], headers={"Message-ID": message_id})

    @staticmethod
    def classify(exc):
        # A known explicit SMTP rejection has not accepted the message.
        # Disconnects, socket timeouts and unknown exceptions after send
        # starts are ambiguous; never silently resend those.
        if isinstance(exc, SMTPRecipientsRefused):
            codes = [value[0] for value in exc.recipients.values()]
            return A.RETRY if codes and all(400 <= code < 500 for code in codes) else A.FAILED
        if isinstance(exc, SMTPResponseException):
            return A.RETRY if 400 <= exc.smtp_code < 500 else A.FAILED
        if isinstance(exc, ConnectionRefusedError):
            return A.RETRY
        return A.UNCERTAIN

    @staticmethod
    @transaction.atomic
    def finish(delivery_id, claim_id, outcome, error_code=""):
        delivery = EmailDelivery.objects.select_for_update(of=("self",)).filter(pk=delivery_id, claim_id=claim_id, status=D.SENDING).first()
        if delivery is None:
            return False
        now = timezone.now()
        attempt = EmailAttempt.objects.select_for_update(of=("self",)).get(delivery=delivery, claim_id=claim_id)
        if outcome == A.RETRY and delivery.attempts >= MAX_EMAIL_ATTEMPTS:
            outcome = A.FAILED
        attempt.status, attempt.finished_at, attempt.error_code = outcome, now, error_code
        attempt.save(update_fields=["status", "finished_at", "error_code"])
        delivery.claim_id, delivery.lease_until, delivery.error_code = None, None, error_code
        if outcome == A.RETRY:
            delivery.status, delivery.available_at = D.PENDING, now + retry_delay(delivery.attempts)
        else:
            delivery.status = {A.SENT: D.SENT, A.FAILED: D.FAILED, A.SUPPRESSED: D.SUPPRESSED, A.UNCERTAIN: D.UNCERTAIN}[outcome]
            delivery.finished_at, delivery.encrypted_token = now, ""
        delivery.save(update_fields=["claim_id", "lease_until", "error_code", "status", "available_at", "finished_at", "encrypted_token"])
        logger.info("notification_email_finished", delivery_id=str(delivery_id), workspace_id=str(delivery.workspace_id), status=delivery.status, attempts=delivery.attempts, error_code=error_code)
        return True

    @classmethod
    def process_next(cls):
        claimed = cls.claim_next()
        if not claimed:
            return False
        delivery_id, claim_id = claimed
        delivery = cls.current_delivery(delivery_id, claim_id)
        if delivery is None:
            return True
        try:
            message = cls.build_message(delivery)
        except Exception as exc:
            # No SMTP attempt happened yet. Retry transient preparation
            # errors, but not secret/configuration errors forever.
            return cls.finish(delivery_id, claim_id, A.FAILED if isinstance(exc, (ImproperlyConfigured, ValueError)) else A.RETRY, type(exc).__name__[:80])
        if message is None:
            cls.finish(delivery_id, claim_id, A.SUPPRESSED)
            return True
        if not EmailDelivery.objects.filter(pk=delivery_id, claim_id=claim_id, status=D.SENDING, lease_until__gt=timezone.now()).exists():
            return True
        try:
            count = message.send(fail_silently=False)
        except Exception as exc:
            cls.finish(delivery_id, claim_id, cls.classify(exc), type(exc).__name__[:80])
        else:
            cls.finish(delivery_id, claim_id, A.SENT if count == 1 else A.UNCERTAIN, "" if count == 1 else "mail_backend_returned_zero")
        return True

    @classmethod
    def expire_claims(cls, limit=100):
        # A crashed worker may have submitted SMTP DATA before dying. Mark
        # uncertain and require explicit operator investigation, not resend.
        stale = list(EmailDelivery.objects.filter(status=D.SENDING, lease_until__lte=timezone.now()).order_by("lease_until", "pk").values_list("pk", "claim_id")[:limit])
        for delivery_id, claim_id in stale:
            cls.finish(delivery_id, claim_id, A.UNCERTAIN, "lease_expired")
        return len(stale)
