"""Алерты о проблемах ingest: классы проблем этого приложения.

§11: «Парсер обязан падать громко: алерт в Telegram при пустых данных, изменении структуры,
росте времени ответа». Сам канал доставки с недели 7 живёт в `config/alerts.py` — его просит и
отправитель пушей, а вторая копия правила «не логировать URL с токеном бота» разошлась бы с
первой. Здесь остаётся то, что действительно про ingest: перечень поводов.
"""

from config.alerts import send_telegram_alert

SOURCE = "ingest"


class AlertKind:
    """Классы проблем — у каждого своя причина и свой способ починки."""

    SOURCE_UNAVAILABLE = "источник недоступен"
    STRUCTURE_CHANGED = "структура источника изменилась"
    EMPTY_DATA = "источник вернул пустые данные"
    SLOW_RESPONSE = "источник отвечает медленнее обычного"
    INGEST_FAILED = "ошибка обработки данных"
    DUPLICATE_EVENT = "два неразличимых события матча"
    UNRESOLVED_ASSIST = "ассистент не привязан к игроку"


def send_alert(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
    """Отправить алерт ingest. Возвращает True, если ушло в Telegram."""
    return send_telegram_alert(SOURCE, kind, message, context=context)
