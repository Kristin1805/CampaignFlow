from django.apps import AppConfig


class UtmConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "campaignflow.utm"
    label = "utm"
    verbose_name = "UTM link management"
