from django.apps import AppConfig
from django.core.checks import register


class ProvidersConfig(AppConfig):
    name = "apps.providers"
    label = "providers"

    def ready(self) -> None:
        from apps.providers.checks import check_data_provider

        register(check_data_provider)
