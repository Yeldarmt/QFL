"""Расписание задач ingest (§6.4) в базе.

Расписание живёт в БД (`django-celery-beat`), а не в коде: администратор меняет частоту
из админки без релиза. Команда идемпотентна — повторный запуск не создаёт дублей и
приводит существующие записи к заявленным здесь значениям.

Частоты и почему они такие:

- `sync_live_matches` — 30 сек. §6.4 просит 15, но при 8 матчах тура один проход занимает
  ≥16 сек из-за §5.2 (не чаще 1 запроса в 2 сек), и задачи накладывались бы. Решение
  заказчика от 2026-08-28.
- `sync_matches` — 5 мин; вне дней туров задача сама притормаживает до 30 мин.
- `sync_standings` — 5 мин; вне дней туров сама притормаживает до часа (§6.4).
- `sync_catalog` — сутки: клубы и составы меняются редко.
- `rebuild_player_stats` — сутки: считается из загруженных событий, к источнику не ходит.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask

SCHEDULE: tuple[tuple[str, str, int, str], ...] = (
    ("ingest: идущие матчи", "ingest.sync_live_matches", 30, IntervalSchedule.SECONDS),
    ("ingest: календарь и статусы", "ingest.sync_matches", 5, IntervalSchedule.MINUTES),
    ("ingest: таблица", "ingest.sync_standings", 5, IntervalSchedule.MINUTES),
    ("ingest: клубы и составы", "ingest.sync_catalog", 1, IntervalSchedule.DAYS),
    ("ingest: статистика игроков", "ingest.rebuild_player_stats", 1, IntervalSchedule.DAYS),
)


class Command(BaseCommand):
    help = "Создать или обновить расписание задач ingest (§6.4). Идемпотентно."

    def handle(self, *args: Any, **options: Any) -> None:
        for name, task, every, period in SCHEDULE:
            schedule, _ = IntervalSchedule.objects.get_or_create(every=every, period=period)
            _, created = PeriodicTask.objects.update_or_create(
                name=name,
                defaults={"task": task, "interval": schedule, "crontab": None, "enabled": True},
            )
            action = "создано" if created else "обновлено"
            self.stdout.write(f"{action}: {name} — {task} каждые {every} {period}")

        total = PeriodicTask.objects.filter(task__startswith="ingest.").count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Расписание готово: {total} задач ingest. Частоты правятся в админке без релиза."
            )
        )
