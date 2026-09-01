"""Выбор поставщика SMS по `QFL_SMS_PROVIDER` — как `providers/factory.py` для источника."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.accounts.sms.base import SmsProvider
from apps.accounts.sms.console import ConsoleSmsProvider

SMS_PROVIDERS: dict[str, type[SmsProvider]] = {
    ConsoleSmsProvider.code: ConsoleSmsProvider,
    # "mobizon" / "smsc" — когда заказчик выберет поставщика (§12).
}


def available_sms_provider_codes() -> tuple[str, ...]:
    return tuple(sorted(SMS_PROVIDERS))


def get_sms_provider(code: str | None = None) -> SmsProvider:
    """Поставщик по коду.

    Неизвестное значение — громкая ошибка, а не фолбэк на консоль: тихий откат означал бы,
    что опечатка в переменной окружения превращает прод в стенд, где коды видны только в
    логах, а пользователи не могут войти вовсе.
    """
    resolved = code or settings.QFL_SMS_PROVIDER
    try:
        return SMS_PROVIDERS[resolved]()
    except KeyError:
        raise ImproperlyConfigured(
            f"QFL_SMS_PROVIDER={resolved!r} — неизвестный поставщик SMS. "
            f"Доступны: {', '.join(available_sms_provider_codes())}"
        ) from None
