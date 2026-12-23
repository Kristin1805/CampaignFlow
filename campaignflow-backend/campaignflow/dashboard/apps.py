from django.apps import AppConfig


class DashboardConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "campaignflow.dashboard"

    def ready(self):
        from .signals import register
        register()
