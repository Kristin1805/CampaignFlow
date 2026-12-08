import logging

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework.exceptions import ValidationError

from .models import User
from .selectors import UserSelector


logger = logging.getLogger(__name__)


def user_create(*, email: str, nickname: str, first_name: str, last_name: str, password: str) -> User:
    try:
        email = User.objects.normalize_email(User.objects.normalize_required_field(email, "Email"))
        nickname = User.objects.normalize_required_field(nickname, "Nickname")
        first_name = User.objects.normalize_required_field(first_name, "First name")
        last_name = User.objects.normalize_required_field(last_name, "Last name")
    except ValueError as exc:
        raise ValidationError(str(exc)) from exc

    if not isinstance(password, str) or not password:
        raise ValidationError({"password": "Password is required."})

    candidate = User(email=email, nickname=nickname, first_name=first_name, last_name=last_name)

    try:
        validate_password(password, user=candidate)
    except DjangoValidationError as exc:
        raise ValidationError({"password": exc.messages}) from exc

    try:
        with transaction.atomic():
            user = User.objects.create_user(email=email, nickname=nickname, first_name=first_name, last_name=last_name, password=password)

            transaction.on_commit(lambda: logger.info("user_registered", extra={"user_id": str(user.id)}))

    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc

    except IntegrityError as exc:
        errors = {}

        if UserSelector.email_exists(email=email):
            errors["email"] = "A user with this email already exists."

        if UserSelector.nickname_exists(nickname=nickname):
            errors["nickname"] = "A user with this nickname already exists."

        if errors:
            raise ValidationError(errors) from exc

        raise

    return user


def user_login(*, request, email: str, password: str) -> User | None:
    if not isinstance(email, str) or not email.strip():
        return None

    if not isinstance(password, str) or not password:
        return None

    email = User.objects.normalize_email(email)
    user = authenticate(request=request, username=email, password=password)

    if user is None or not user.is_active:
        logger.info("user_login_failed")
        return None

    login(request, user)

    logger.info("user_logged_in", extra={"user_id": str(user.id)})

    return user


def user_logout(*, request) -> None:
    user = request.user
    user_id = str(user.id) if user.is_authenticated else None

    logout(request)

    if user_id is not None:
        logger.info("user_logged_out", extra={"user_id": user_id})