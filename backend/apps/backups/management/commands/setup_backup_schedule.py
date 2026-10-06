"""Расписание бэкапов (§7) в базе — как у ingest и фэнтези, правится в админке без релиза.

Команда идемпотентна: повторный запуск не создаёт дублей и приводит записи к значениям ниже.

- `create_backup` — ежедневно в 04:00 по Алматы: минимум трафика, далеко от вечерних матчей и
  пересчёта тура (решение kickoff этапа 3 недели 13).
- `verify_backup` — по воскресеньям в 05:00: через час после воскресного дампа, который
  ротация держит как недельный, — проверяется именно тот бэкап, что проживёт дольше всех.
- `check_freshness` — каждые 6 часов: при пороге в 26 ч пропущенный бэкап всплывает не позже
  чем через 32 ч после предыдущего, а чат получает не больше четырёх напоминаний в сутки.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule, IntervalSchedule, PeriodicTask

# (название, задача, минута, час, день недели — cron: 0 = воскресенье)
CRONTAB_SCHEDULE: tuple[tuple[str, str, str, str, str], ...] = (
    ("backups: суточный бэкап Postgres", "backups.create_backup", "0", "4", "*"),
    ("backups: проверка восстановления", "backups.verify_backup", "0", "5", "0"),
)
FRESHNESS = ("backups: контроль свежести бэкапа", "backups.check_freshness", 6)


class Command(BaseCommand):
    help = "Создать или обновить расписание бэкапов Postgres (§7). Идемпотентно."

    def handle(self, *args: Any, **options: Any) -> None:
        for name, task, minute, hour, day_of_week in CRONTAB_SCHEDULE:
            crontab, _ = CrontabSchedule.objects.get_or_create(
                minute=minute,
                hour=hour,
                day_of_week=day_of_week,
                day_of_month="*",
                month_of_year="*",
                timezone=settings.TIME_ZONE,
            )
            self._save(name, task, {"crontab": crontab, "interval": None})
            self.stdout.write(f"  {task}: {minute} {hour} * * {day_of_week} ({settings.TIME_ZONE})")

        name, task, hours = FRESHNESS
        interval, _ = IntervalSchedule.objects.get_or_create(
            every=hours, period=IntervalSchedule.HOURS
        )
        self._save(name, task, {"interval": interval, "crontab": None})
        self.stdout.write(f"  {task}: каждые {hours} ч")

        total = PeriodicTask.objects.filter(task__startswith="backups.").count()
        self.stdout.write(
            self.style.SUCCESS(f"Расписание готово: {total} задач бэкапа. Правится в админке.")
        )

    def _save(self, name: str, task: str, schedule: dict[str, Any]) -> None:
        _, created = PeriodicTask.objects.update_or_create(
            name=name, defaults={"task": task, "enabled": True, **schedule}
        )
        self.stdout.write(f"{'создано' if created else 'обновлено'}: {name}")
