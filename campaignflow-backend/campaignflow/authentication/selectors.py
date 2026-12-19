from .models import User


class UserSelector:
    @staticmethod
    def get_user_data(user: User) -> dict:
        return {
            "id": str(user.id),
            "email": user.email,
            "nickname": user.nickname,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }

    @staticmethod
    def get_base_queryset(*, active_only=False):
        queryset = User.objects.all()

        if active_only:
            queryset = queryset.filter(is_active=True)

        return queryset

    @classmethod
    def get_by_id(cls, *, user_id, active_only=False, for_update=False) -> User | None:
        queryset = cls.get_base_queryset(active_only=active_only).filter(pk=user_id)

        if for_update:
            queryset = queryset.select_for_update(of=("self",))

        return queryset.first()

    @classmethod
    def get_by_email(cls, email: str, *, active_only=False) -> User | None:
        if not isinstance(email, str) or not email.strip():
            return None

        email = User.objects.normalize_email(email)

        return cls.get_base_queryset(active_only=active_only).filter(email=email).first()

    @classmethod
    def get_by_nickname(cls, nickname: str, *, active_only=False) -> User | None:
        if not isinstance(nickname, str) or not nickname.strip():
            return None

        return cls.get_base_queryset(active_only=active_only).filter(nickname=nickname.strip()).first()

    @staticmethod
    def email_exists(*, email: str, exclude_user_id=None) -> bool:
        if not isinstance(email, str) or not email.strip():
            return False

        queryset = User.objects.filter(email=User.objects.normalize_email(email))

        if exclude_user_id is not None:
            queryset = queryset.exclude(pk=exclude_user_id)

        return queryset.exists()

    @staticmethod
    def nickname_exists(*, nickname: str, exclude_user_id=None) -> bool:
        if not isinstance(nickname, str) or not nickname.strip():
            return False

        queryset = User.objects.filter(nickname=nickname.strip())

        if exclude_user_id is not None:
            queryset = queryset.exclude(pk=exclude_user_id)

        return queryset.exists()

    @classmethod
    def get_users_by_ids(cls, *, user_ids, active_only=False):
        user_ids = set(user_ids)

        if not user_ids:
            return {}

        queryset = cls.get_base_queryset(active_only=active_only).filter(pk__in=user_ids)

        return {str(user.id): user for user in queryset}