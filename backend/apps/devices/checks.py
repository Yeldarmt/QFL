"""Проверка конфигурации пушей и мониторинга на старте. Устроено как `apps/accounts/checks.py`.

Разделение на `Error` и `Warning` здесь содержательное, и граница проходит не там, где кажется.
Пустой `SENTRY_DSN` — только предупреждение: он не мешает приложению работать и ничего не
открывает наружу, а запрещать старт из-за него значило бы не дать поднять окружение с боевыми
настройками до появления проекта Sentry на неделе 8 (§12 — договорённость с заказчиком). Канал
доставки пушей — ошибка: неизвестное значение означает, что рассылки нет вовсе, а консольный
канал вне `DEBUG` — что она уходит в лог, и об этом не узнает никто, кроме пользователей.

Сравните с `config/settings/guards.py`: там процесс не поднимается вовсе, потому что забытая
настройка означает уходящие в лог коды входа. Разница между «слепота» и «дыра» — это разница
между предупреждением и отказом стартовать.
"""

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Warning

from apps.devices.push.factory import available_push_sender_codes
from apps.devices.push.fcm import FcmPushSender
from config.settings.guards import DEV_ONLY_PUSH_PROVIDERS

SENTRY_NOT_CONFIGURED = "devices.W001"
FCM_NOT_CONFIGURED = "devices.W002"
INVALID_PUSH_PROVIDER = "devices.E001"
CONSOLE_PUSH_PROVIDER_IN_PROD = "devices.E002"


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


def check_push_config(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    """Канал доставки пушей: опечатка в переменной и забытый service account.

    Здесь, в отличие от мониторинга выше, есть и ошибки. Неизвестное значение
    `QFL_PUSH_PROVIDER` означает, что рассылка не работает вовсе; консольный канал вне `DEBUG`
    означает, что она «работает» в лог, и это худший из исходов — тишина без единой ошибки.
    Оба случая ловятся и без `check`: фабрика поднимает `ImproperlyConfigured`, боевые настройки
    не поднимаются вовсе. Проверка нужна, чтобы человек узнал об этом до деплоя, а не первым
    пропущенным дедлайном (та же логика, что в `apps/accounts/checks.py`).
    """
    messages: list[CheckMessage] = []
    code = settings.QFL_PUSH_PROVIDER

    if code not in available_push_sender_codes():
        messages.append(
            Error(
                f"QFL_PUSH_PROVIDER={code!r} — неизвестный канал доставки пушей.",
                hint=f"Допустимые значения: {', '.join(available_push_sender_codes())}.",
                id=INVALID_PUSH_PROVIDER,
            )
        )

    if not settings.DEBUG and code in DEV_ONLY_PUSH_PROVIDERS:
        messages.append(
            Error(
                "QFL_PUSH_PROVIDER=console при выключенном DEBUG: пуши печатаются в лог "
                "вместо отправки, и об этом не узнает никто, кроме пользователей.",
                hint="В бою нужен канал fcm и service account проекта Firebase.",
                id=CONSOLE_PUSH_PROVIDER_IN_PROD,
            )
        )

    if code == FcmPushSender.code and not settings.QFL_FCM_CREDENTIALS_FILE:
        messages.append(
            Warning(
                "QFL_PUSH_PROVIDER=fcm, но QFL_FCM_CREDENTIALS_FILE пуст: первая же попытка "
                "отправки поднимет ошибку конфигурации.",
                hint="Путь к JSON service account того же проекта Firebase, что и "
                "google-services.json. Файл монтируется секретом, в репозиторий не кладётся.",
                id=FCM_NOT_CONFIGURED,
            )
        )

    return messages
