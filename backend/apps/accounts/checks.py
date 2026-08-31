"""Проверка конфигурации входа на старте, а не первым упавшим запросом.

`manage.py check` идёт в CI и перед командами, поэтому опечатка в поставщике SMS и забытые
идентификаторы Apple обнаруживаются до деплоя. Устроено как `apps/providers/checks.py`.

Разделение на `Error` и `Warning` здесь содержательное. Неизвестный поставщик SMS — ошибка:
приложение с ним не работает вовсе, войти не сможет никто. Пустой список Apple — только
предупреждение: неделя 5 закрывается без ключей заказчика осознанно (§12), и запрещать старт
из-за них значило бы не дать поднять окружение вообще.

Чего эти проверки НЕ заменяют. `manage.py check` не выполняется ни при запуске gunicorn, ни в
CI (там `DEBUG` включён), поэтому запрет на обходной вход не может держаться на них одних:
фиксированные коды вне `DEBUG` игнорируются самим `codes.test_codes()`, а здесь только
сообщается, что переменная забыта. Проверка на старте говорит человеку, код защищает систему.
"""

from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Error, Warning

from apps.accounts.sms.console import ConsoleSmsProvider
from apps.accounts.sms.factory import available_sms_provider_codes

INVALID_SMS_PROVIDER = "accounts.E001"
TEST_CODES_IN_PROD = "accounts.E002"
CONSOLE_PROVIDER_IN_PROD = "accounts.E003"
APPLE_NOT_CONFIGURED = "accounts.W001"
TEST_CODES_ALLOWED_IN_PROD = "accounts.W002"

# Поставщики, которым нечего делать в бою. Множеством, а не сравнением с одним значением:
# так же устроена сверка источника данных (`apps/providers/checks.py`), и следующая
# реализация «для разработки» попадёт сюда строкой, а не новой веткой условия.
DEV_ONLY_SMS_PROVIDERS = frozenset({ConsoleSmsProvider.code})


def check_accounts_config(app_configs: Any, **kwargs: Any) -> list[CheckMessage]:
    messages: list[CheckMessage] = []

    code = settings.QFL_SMS_PROVIDER
    if code not in available_sms_provider_codes():
        messages.append(
            Error(
                f"QFL_SMS_PROVIDER={code!r} — неизвестный поставщик SMS.",
                hint=f"Допустимые значения: {', '.join(available_sms_provider_codes())}.",
                id=INVALID_SMS_PROVIDER,
            )
        )

    if not settings.DEBUG and settings.QFL_SMS_PROVIDER in DEV_ONLY_SMS_PROVIDERS:
        messages.append(
            Error(
                "QFL_SMS_PROVIDER=console при выключенном DEBUG: коды подтверждения уходят в "
                "лог вместо абонента, а войти сможет всякий, кто читает логи.",
                hint="В бою нужен настоящий поставщик SMS (§12 — выбор за заказчиком).",
                id=CONSOLE_PROVIDER_IN_PROD,
            )
        )

    if settings.QFL_SMS_TEST_CODES and not settings.DEBUG:
        if settings.QFL_SMS_TEST_CODES_PROD:
            messages.append(
                Warning(
                    "QFL_SMS_TEST_CODES включены в боевом окружении осознанно "
                    "(QFL_SMS_TEST_CODES_PROD): по этим номерам войти можно без SMS.",
                    hint="Оставлять только на время ревью App Store и снимать после него.",
                    id=TEST_CODES_ALLOWED_IN_PROD,
                )
            )
        else:
            messages.append(
                Error(
                    "QFL_SMS_TEST_CODES заполнена при выключенном DEBUG и не разрешена явно: "
                    "пары игнорируются, тестовый вход не работает.",
                    hint="Очистите переменную либо включите QFL_SMS_TEST_CODES_PROD, если "
                    "фиксированный вход нужен для ревью App Store.",
                    id=TEST_CODES_IN_PROD,
                )
            )

    if not settings.QFL_APPLE_CLIENT_IDS:
        messages.append(
            Warning(
                "QFL_APPLE_CLIENT_IDS пуст: вход через Apple вернёт ошибку конфигурации.",
                hint="Идентификатор приложения из Apple Developer; до его получения кнопку "
                "входа через Apple в клиенте показывать нельзя (§12).",
                id=APPLE_NOT_CONFIGURED,
            )
        )

    return messages
