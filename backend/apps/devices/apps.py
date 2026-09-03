from django.apps import AppConfig
from django.core.checks import register


class DevicesConfig(AppConfig):
    name = "apps.devices"
    label = "devices"

    def ready(self) -> None:
        from apps.devices.checks import check_monitoring_config, check_push_config

        register(check_monitoring_config)
        register(check_push_config)
