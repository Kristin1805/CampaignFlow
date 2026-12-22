from django.apps import AppConfig


class ExportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "campaignflow.exports"
    verbose_name = "Data Exports"