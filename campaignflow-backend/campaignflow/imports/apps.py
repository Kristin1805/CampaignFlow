from django.apps import AppConfig


class ImportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "campaignflow.imports"
    label = "imports"
    verbose_name = "Data imports"