"""Алерты мониторинга (§7): задержка очереди задач и аномалии данных фэнтези.

Канал тот же, что у ingest, бэкапов и рассылки (`config/alerts.py`), но источников два, а не
один: в чате первое слово строки решает, кому идти разбираться, а очередь задач чинят на
сервере, расхождение очков — в данных или в движке.
"""

from config.alerts import send_telegram_alert

SOURCE_QUEUE = "celery"
SOURCE_FANTASY = "fantasy"


class AlertKind:
    """Классы проблем — у каждого своя причина и свой способ починки."""

    QUEUE_LAG = "очередь задач отстаёт"
    QUEUE_RECOVERED = "очередь задач восстановилась"
    POINTS_MISMATCH = "очки расходятся с независимым расчётом"
    MATCH_INCOMPLETE = "у сыгранного матча неполные данные"


def send_alert(
    source: str, kind: str, message: str, *, context: dict[str, object] | None = None
) -> bool:
    """Отправить алерт мониторинга. Возвращает True, если ушло в Telegram."""
    return send_telegram_alert(source, kind, message, context=context)
