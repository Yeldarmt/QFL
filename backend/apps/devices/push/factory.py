"""Выбор канала доставки по `QFL_PUSH_PROVIDER` — как `apps/accounts/sms/factory.py`."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from apps.devices.push.base import PushSender
from apps.devices.push.console import ConsolePushSender
from apps.devices.push.fcm import FcmPushSender

PUSH_SENDERS: dict[str, type[PushSender]] = {
    ConsolePushSender.code: ConsolePushSender,
    FcmPushSender.code: FcmPushSender,
}


def available_push_sender_codes() -> tuple[str, ...]:
    return tuple(sorted(PUSH_SENDERS))


def get_push_sender(code: str | None = None) -> PushSender:
    """Канал по коду.

    Неизвестное значение — громкая ошибка, а не фолбэк на консоль: тихий откат означал бы, что
    опечатка в переменной окружения превращает боевую рассылку в запись в лог, и об этом никто
    не узнает — в отличие от SMS, где непришедший код пользователь замечает сам.
    """
    resolved = code or settings.QFL_PUSH_PROVIDER
    try:
        return PUSH_SENDERS[resolved]()
    except KeyError:
        raise ImproperlyConfigured(
            f"QFL_PUSH_PROVIDER={resolved!r} — неизвестный канал доставки пушей. "
            f"Доступны: {', '.join(available_push_sender_codes())}"
        ) from None
