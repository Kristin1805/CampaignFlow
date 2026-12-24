import logging
from smtplib import SMTPConnectError, SMTPServerDisconnected, SMTPResponseException

from celery import shared_task
from campaignflow.core.performance.limits import MAINTENANCE_LIMITS
from django.conf import settings
from django.core.mail import send_mail


logger = logging.getLogger(__name__)


@shared_task(bind=True, autoretry_for=(ConnectionError, TimeoutError, SMTPConnectError, SMTPServerDisconnected), retry_backoff=True, retry_backoff_max=300, retry_jitter=True, retry_kwargs={"max_retries": 3}, ignore_result=True, **MAINTENANCE_LIMITS.as_kwargs())
def send_workspace_invitation_email(self, *, email: str, workspace_name: str, token: str):
    frontend_url = settings.FRONTEND_URL.rstrip("/")
    invitation_url = f"{frontend_url}/invitations/{token}"
    subject = f"Invitation to join {workspace_name}"
    message = (
        f"You have been invited to join {workspace_name} on CampaignFlow.\n\n"
        f"Accept your invitation:\n{invitation_url}\n\n"
        "This invitation expires 7 days after it was created."
    )

    try:
        sent_count = send_mail(subject=subject, message=message, from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=[email], fail_silently=False)

        if sent_count != 1:
            raise ConnectionError("Invitation email was not sent.")

    except SMTPResponseException as exc:
        if 400 <= exc.smtp_code < 500:
            raise self.retry(exc=ConnectionError(f"Temporary SMTP failure: {exc.smtp_code}"), countdown=min(300, 2 ** self.request.retries))

        logger.error("workspace_invitation_email_rejected", extra={"task_id": self.request.id, "smtp_code": exc.smtp_code})
        raise

    logger.info("workspace_invitation_email_sent", extra={"task_id": self.request.id, "retry_count": self.request.retries})
