"""Алерты о проблемах ingest.

§11: «Парсер обязан падать громко: алерт в Telegram при пустых данных, изменении
структуры, росте времени ответа». Своими тридцатью строками, без зависимости: §11 же
запрещает тянуть библиотеку туда, где хватает двадцати.

Без токена в окружении алерт уходит в лог и **не ломает задачу**: отсутствие канала
доставки не должно останавливать синхронизацию данных.
"""

import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
SEND_TIMEOUT_SEC = 10.0


class AlertKind:
    """Классы проблем — у каждого своя причина и свой способ починки."""

    SOURCE_UNAVAILABLE = "источник недоступен"
    STRUCTURE_CHANGED = "структура источника изменилась"
    EMPTY_DATA = "источник вернул пустые данные"
    SLOW_RESPONSE = "источник отвечает медленнее обычного"
    INGEST_FAILED = "ошибка обработки данных"
    DUPLICATE_EVENT = "два неразличимых события матча"


def send_alert(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
    """Отправить алерт. Возвращает True, если ушло в Telegram.

    Лог пишется всегда — даже когда Telegram настроен, потому что логи остаются
    единственным следом, если бот заблокирован или чат удалён.
    """
    details = " ".join(f"{key}={value}" for key, value in (context or {}).items())
    text = f"QFL ingest: {kind}\n{message}"
    if details:
        text = f"{text}\n{details}"

    logger.error("Алерт ingest [%s]: %s %s", kind, message, details)

    token = getattr(settings, "TELEGRAM_ALERT_BOT_TOKEN", "")
    chat_id = getattr(settings, "TELEGRAM_ALERT_CHAT_ID", "")
    if not token or not chat_id:
        logger.warning("Telegram-алерты не настроены: TELEGRAM_ALERT_BOT_TOKEN/CHAT_ID пусты")
        return False

    try:
        response = httpx.post(
            f"{TELEGRAM_API}/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_notification": False},
            timeout=SEND_TIMEOUT_SEC,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        # Ни сам объект ошибки, ни трейсбек логировать нельзя: httpx кладёт в сообщение
        # полный URL, а токен бота лежит в пути (`/bot<token>/sendMessage`). Иначе боевой
        # токен оказался бы в stdout ровно в момент инцидента, когда логи начинают читать:
        # 401 при неверном токене, 403 если бота выгнали из чата, 429 при флуде.
        logger.error("Telegram отверг алерт [%s]: HTTP %s", kind, exc.response.status_code)
        return False
    except httpx.HTTPError as exc:
        # Падение доставки алерта не должно превращаться в падение задачи ingest.
        logger.error("Не удалось отправить алерт в Telegram [%s]: %s", kind, type(exc).__name__)
        return False
    return True
