"""Телеграм-канал алертов — общая инфраструктура, а не свойство одного приложения.

§11 требует громких алертов от парсера («пустые данные, изменение структуры, рост времени
ответа»), и первым их получил ingest. С недели 7 тот же канал нужен отправителю пушей: провал
доставки — такая же авария, которую никто не увидит в логах контейнера. Второй экземпляр этих
сорока строк означал бы вторую копию правила «не логировать URL с токеном бота» — а именно оно
здесь самое ценное и самое легко теряемое.

Живёт в `config/`, а не в `apps/devices/` или `apps/ingest/`: тут уже лежит вся сквозная обвязка
(`exceptions.py`, `sentry.py`, `middleware.py`), и импорт `devices → ingest` был бы зависимостью
одного приложения от другого ради общего инструмента.

Без токена в окружении алерт уходит в лог и **не ломает вызвавшую задачу**: отсутствие канала
доставки не должно останавливать ни синхронизацию данных, ни рассылку.
"""

import logging

import httpx
from django.conf import settings

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"
SEND_TIMEOUT_SEC = 10.0


def send_telegram_alert(
    source: str,
    kind: str,
    message: str,
    *,
    context: dict[str, object] | None = None,
) -> bool:
    """Отправить алерт. Возвращает True, если ушло в Telegram.

    `source` — кто зовёт (`ingest`, `push`): в чате алертов сообщения от парсера и от рассылки
    смешаны, и первое слово строки решает, кому идти разбираться.

    Лог пишется всегда — даже когда Telegram настроен, потому что логи остаются единственным
    следом, если бот заблокирован или чат удалён.
    """
    details = " ".join(f"{key}={value}" for key, value in (context or {}).items())
    text = f"QFL {source}: {kind}\n{message}"
    if details:
        text = f"{text}\n{details}"

    logger.error("Алерт %s [%s]: %s %s", source, kind, message, details)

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
        # Падение доставки алерта не должно превращаться в падение вызвавшей задачи.
        logger.error("Не удалось отправить алерт в Telegram [%s]: %s", kind, type(exc).__name__)
        return False
    return True
