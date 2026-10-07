"""Снять бэкап прямо сейчас, мимо расписания (`make deploy-backup`)."""

from typing import Any

from django.core.management.base import BaseCommand

from apps.backups.services import create_backup


class Command(BaseCommand):
    # Без системных проверок Django: бэкап нужнее всего ровно тогда, когда конфигурация
    # сломана, и проверка поставщика SMS (`accounts.E001`) не должна его блокировать.
    requires_system_checks = ()
    help = "Снять бэкап Postgres сейчас и прогнать ротацию. Провал — алерт в Telegram."

    def handle(self, *args: Any, **options: Any) -> None:
        result = create_backup()
        self.stdout.write(
            self.style.SUCCESS(
                f"Бэкап {result.stamp.isoformat()}: {result.dump_size} байт, таблиц "
                f"{result.tables}, строк {result.rows}; удалено ротацией: {len(result.deleted)}"
            )
        )
