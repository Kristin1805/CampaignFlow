from django.apps import AppConfig


class SecurityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "campaignflow.security"

    def ready(self):
        from . import checks  # noqa: F401
