"""Расписание задач фэнтези (§6.4) в базе.

Расписание живёт в БД (`django-celery-beat`), как и у ingest: частоту меняет
администратор из админки без релиза. Команда идемпотентна — повторный запуск не создаёт
дублей и приводит существующую запись к заявленному здесь значению.

Частота и почему такая:

- `recalculate_active_rounds` — 5 мин. Чаще нет смысла: события матча приезжают
  синхронизацией `sync_live_matches` раз в 30 секунд, но пересчёт читает уже загруженные
  события, и пять минут — это задержка между голом и очками в приложении, которую §4.3
  допускает статусом `live` («очки предварительные»). Реже — и отмена по VAR доедет до
  пользователя позже, чем новость о ней.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask

SCHEDULE: tuple[tuple[str, str, int, str], ...] = (
    (
        "fantasy: пересчёт очков активных туров",
        "fantasy.recalculate_active_rounds",
        5,
        IntervalSchedule.MINUTES,
    ),
)


class Command(BaseCommand):
    help = "Создать или обновить расписание задач фэнтези (§6.4). Идемпотентно."

    def handle(self, *args: Any, **options: Any) -> None:
        for name, task, every, period in SCHEDULE:
            schedule, _ = IntervalSchedule.objects.get_or_create(every=every, period=period)
            _, created = PeriodicTask.objects.update_or_create(
                name=name,
                defaults={"task": task, "interval": schedule, "crontab": None, "enabled": True},
            )
            action = "создано" if created else "обновлено"
            self.stdout.write(f"{action}: {name} — {task} каждые {every} {period}")

        total = PeriodicTask.objects.filter(task__startswith="fantasy.").count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Расписание готово: {total} задач фэнтези. Частота правится в админке без релиза."
            )
        )
