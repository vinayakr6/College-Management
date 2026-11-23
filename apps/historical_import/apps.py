from django.apps import AppConfig


class HistoricalImportConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.historical_import'
    verbose_name = 'Historical Data Migration & Provenance'
