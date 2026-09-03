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

- `lock_fantasy_round` — 1 мин, как в §6.4. Точность здесь обещана пользователю: §4.1
  закрывает состав за 60 минут до первого матча, и опоздание задачи — это минуты, в которые
  состав ещё правился бы. Дороже проход не стоит: он читает только туры со статусом
  «впереди», которых в серии единицы.

- `send_deadline_reminders` — 1 час, как в §6.4. Частота задаёт и точность напоминания: окно
  «за час» расширено до 90 минут именно потому, что проходов всего 24 в сутки, а дедлайны на
  круглые часы не попадают (решение kickoff этапа 4 недели 7). Чаще не нужно — окна шире
  прохода, и пропущенный запуск ничего не теряет.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask

SCHEDULE: tuple[tuple[str, str, int, str], ...] = (
    (
        "fantasy: заморозка составов по дедлайну",
        "fantasy.lock_fantasy_round",
        1,
        IntervalSchedule.MINUTES,
    ),
    (
        "fantasy: пересчёт очков активных туров",
        "fantasy.recalculate_active_rounds",
        5,
        IntervalSchedule.MINUTES,
    ),
    (
        "fantasy: напоминания о дедлайне тура",
        "fantasy.send_deadline_reminders",
        1,
        IntervalSchedule.HOURS,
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
