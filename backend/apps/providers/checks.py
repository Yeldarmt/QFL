"""Проверка конфигурации источника на старте, а не в рантайме.

`manage.py check` выполняется в CI и при запуске команд, поэтому опечатка в
`QFL_DATA_PROVIDER` обнаруживается до деплоя, а не первым упавшим запросом.
"""

from typing import Any

from django.conf import settings
from django.core.checks import Error

from apps.providers.factory import available_provider_codes

INVALID_PROVIDER = "providers.E001"


def check_data_provider(app_configs: Any, **kwargs: Any) -> list[Error]:
    code = settings.QFL_DATA_PROVIDER
    if code in available_provider_codes():
        return []
    return [
        Error(
            f"QFL_DATA_PROVIDER={code!r} — неизвестный источник данных.",
            hint=f"Допустимые значения: {', '.join(available_provider_codes())}.",
            id=INVALID_PROVIDER,
        )
    ]
