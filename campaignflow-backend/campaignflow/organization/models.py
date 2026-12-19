import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

from campaignflow.organization.validators import validate_timezone, validate_working_days

def default_working_days():
    return [0, 1, 2, 3, 4]


def default_invitation_expiration():
    return timezone.now() + timedelta(days=7)


class WorkspaceMember(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        MANAGER = "manager", "Manager"
        MEMBER = "member", "Member"
        GUEST = "guest", "Guest"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="members", db_index=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workspace_memberships")
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.MEMBER)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["workspace", "role"], name="org_member_ws_role_idx"),
            models.Index(fields=["workspace", "created_at", "id"], name="org_member_ws_history_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "user"], name="unique_workspace_user_membership"),
            models.CheckConstraint(condition=Q(role__in=["admin", "manager", "member", "guest"]), name="org_member_valid_role"),
        ]

    def __str__(self):
        return f"{self.user_id} - {self.workspace_id} ({self.role})"


class Workspace(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_workspaces")
    timezone = models.CharField(max_length=64, default="Europe/Sofia", validators=[validate_timezone])
    working_days = models.JSONField(default=default_working_days, validators=[validate_working_days])
    working_hours_per_day = models.PositiveSmallIntegerField(default=8, validators=[MinValueValidator(1), MaxValueValidator(24)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(working_hours_per_day__gte=1, working_hours_per_day__lte=24), name="org_workspace_valid_hours"),
        ]

    def __str__(self):
        return self.name



class Skill(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=150)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class WorkspaceMemberSkill(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace_member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="member_skills", db_index=False)
    skill = models.ForeignKey("organization.Skill", on_delete=models.PROTECT, related_name="member_skills")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["workspace_member", "skill"], name="unique_workspace_member_skill"),
        ]

    def __str__(self):
        return f"{self.workspace_member_id} - {self.skill_id}"


class WorkspaceInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REVOKED = "revoked", "Revoked"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace = models.ForeignKey("organization.Workspace", on_delete=models.CASCADE, related_name="invitations", db_index=False)
    email = models.EmailField(max_length=254)
    role = models.CharField(max_length=20, choices=WorkspaceMember.Role.choices, default=WorkspaceMember.Role.MEMBER)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_workspace_invitations")
    accepted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="accepted_workspace_invitations")
    expires_at = models.DateTimeField(default=default_invitation_expiration)
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["workspace", "status", "-created_at", "-id"], name="org_invite_ws_status_idx"),
            models.Index(fields=["workspace", "-created_at", "-id"], name="org_invite_ws_history_idx"),
            models.Index(fields=["email", "status"], name="org_invite_email_status_idx"),
            models.Index(fields=["expires_at"], condition=Q(status="pending"), name="org_invite_pending_exp_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "email"], condition=Q(status="pending"), name="unique_pending_workspace_invitation"),
            models.CheckConstraint(condition=Q(role__in=WorkspaceMember.Role.values), name="org_invite_valid_role"),
            models.CheckConstraint(condition=Q(status__in=["pending", "accepted", "revoked"]), name="org_invite_valid_status"),
            models.CheckConstraint(condition=Q(accepted_at__isnull=True) | Q(revoked_at__isnull=True), name="org_invite_exclusive_dates"),
            models.CheckConstraint(condition=Q(accepted_at__isnull=True) | Q(accepted_at__gte=F("created_at")), name="org_invite_valid_accept_date"),
            models.CheckConstraint(condition=Q(revoked_at__isnull=True) | Q(revoked_at__gte=F("created_at")), name="org_invite_valid_revoke_date"),
        ]

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def generate_token():
        token = secrets.token_urlsafe(32)
        return token, WorkspaceInvitation.hash_token(token)

    @property
    def is_expired(self):
        return self.expires_at <= timezone.now()

    @property
    def is_pending(self):
        return self.status == self.Status.PENDING

    @property
    def is_usable(self):
        return self.is_pending and not self.is_expired

    def __str__(self):
        return f"{self.id} - {self.workspace_id} ({self.status})"


class WorkspaceMemberAvailability(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace_member = models.OneToOneField("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="availability")
    working_days = models.JSONField(null=True, blank=True, default=None, validators=[validate_working_days])
    working_hours_per_day = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(24)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(working_hours_per_day__isnull=True) | Q(working_hours_per_day__gte=1, working_hours_per_day__lte=24), name="org_availability_valid_hours"),
        ]

    def __str__(self):
        return f"Availability for {self.workspace_member_id}"


class WorkspaceMemberTimeOff(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workspace_member = models.ForeignKey("organization.WorkspaceMember", on_delete=models.CASCADE, related_name="time_off_periods", db_index=False)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["start_date", "end_date", "id"]
        indexes = [
            models.Index(fields=["workspace_member", "start_date", "end_date"], name="org_timeoff_member_dates_idx"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(end_date__gte=F("start_date")), name="workspace_time_off_valid_date_range"),
        ]

    def clean(self):
        super().clean()

        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValidationError({"end_date": "End date must be on or after start date."})

    def __str__(self):
        return f"{self.workspace_member_id}: {self.start_date} - {self.end_date}"