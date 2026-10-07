"""Алерты о бэкапах: поводы этого приложения поверх общего канала `config/alerts.py`.

§7: «особенно критично — потеря очков невосстановима». Провал бэкапа в логах контейнера никто
не увидит до того дня, когда бэкап понадобится, поэтому каждый повод ниже — алерт в Telegram.
"""

from config.alerts import send_telegram_alert

SOURCE = "backup"


class AlertKind:
    """Классы проблем — у каждого своя причина и свой способ починки."""

    BACKUP_FAILED = "бэкап не удался"
    RESTORE_FAILED = "проверка восстановления провалилась"
    BACKUP_STALE = "свежего бэкапа нет"


def send_alert(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
    """Отправить алерт о бэкапах. Возвращает True, если ушло в Telegram."""
    return send_telegram_alert(SOURCE, kind, message, context=context)
