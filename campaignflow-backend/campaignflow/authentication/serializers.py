from collections.abc import Mapping

from rest_framework import serializers

from .constants import USER_EMAIL_MAX_LENGTH, USER_NICKNAME_MAX_LENGTH, USER_FIRST_NAME_MAX_LENGTH, USER_LAST_NAME_MAX_LENGTH, USER_PASSWORD_MAX_LENGTH
from .models import User
from .selectors import UserSelector


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if not isinstance(data, Mapping):
            return super().to_internal_value(data)

        unknown_fields = set(data) - set(self.fields)

        if unknown_fields:
            raise serializers.ValidationError({field: "Unknown field." for field in sorted(unknown_fields)})

        return super().to_internal_value(data)


class RegisterInputSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=USER_EMAIL_MAX_LENGTH)
    nickname = serializers.CharField(max_length=USER_NICKNAME_MAX_LENGTH, trim_whitespace=True)
    first_name = serializers.CharField(max_length=USER_FIRST_NAME_MAX_LENGTH, trim_whitespace=True)
    last_name = serializers.CharField(max_length=USER_LAST_NAME_MAX_LENGTH, trim_whitespace=True)
    password = serializers.CharField(max_length=USER_PASSWORD_MAX_LENGTH, write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        email = User.objects.normalize_email(value)

        if UserSelector.email_exists(email=email):
            raise serializers.ValidationError("Email already registered.")

        return email

    def validate_nickname(self, value):
        nickname = value.strip()

        if User.objects.filter(nickname__iexact=nickname).exists():
            raise serializers.ValidationError("Nickname already taken.")

        return nickname


class LoginInputSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=USER_EMAIL_MAX_LENGTH)
    password = serializers.CharField(max_length=USER_PASSWORD_MAX_LENGTH, write_only=True, trim_whitespace=False)

    def validate_email(self, value):
        return User.objects.normalize_email(value)


class UserOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    nickname = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()