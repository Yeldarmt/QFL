"""Проверка конфигурации пушей и мониторинга на старте. Устроено как `apps/accounts/checks.py`.

Здесь только предупреждения, ни одной ошибки, и это содержательно. Пустой `SENTRY_DSN` не мешает
приложению работать и ничего не открывает наружу — он лишь означает, что аварии в бою никто не
увидит. Запрещать старт из-за него значило бы не дать поднять окружение с боевыми настройками до
появления проекта Sentry на неделе 8, а сам проект — предмет договорённости с заказчиком (§12).

Сравните с `config/settings/guards.py`: там процесс не поднимается вовсе, потому что забытая
настройка означает уходящие в лог коды входа. Разница между «слепота» и «дыра» — это разница
между предупреждением и отказом стартовать.
"""

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Warning

SENTRY_NOT_CONFIGURED = "devices.W001"


def check_monitoring_config(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    messages: list[CheckMessage] = []

    if not settings.SENTRY_DSN and not settings.DEBUG:
        messages.append(
            Warning(
                "SENTRY_DSN пуст при выключенном DEBUG: аварии в бою не увидит никто, "
                "а §7 требует мониторинга.",
                hint="DSN проекта Sentry для Django. До его появления (неделя 8) трейсбеки "
                "остаются только в логах контейнера.",
                id=SENTRY_NOT_CONFIGURED,
            )
        )

    return messages
