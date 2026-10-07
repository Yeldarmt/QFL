"""Проверить восстановление последнего бэкапа прямо сейчас (`make deploy-backup-verify`)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.backups.services import verify_latest_backup


class Command(BaseCommand):
    # Без системных проверок Django: бэкап нужнее всего ровно тогда, когда конфигурация
    # сломана, и проверка поставщика SMS (`accounts.E001`) не должна его блокировать.
    requires_system_checks = ()
    help = (
        "Развернуть последний бэкап в отдельную базу и сверить числа строк с манифестом. "
        "Провал — алерт в Telegram и ненулевой код выхода."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        result = verify_latest_backup()
        self.stdout.write(
            self.style.SUCCESS(
                f"Восстановление OK: бэкап {result.stamp.isoformat()}, таблиц {result.tables}, "
                f"строк {result.rows} — совпадает с манифестом"
            )
        )
