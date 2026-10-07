"""Расписание мониторинга (§7) в базе — как у ingest, фэнтези и бэкапов, правится в админке.

Команда идемпотентна: повторный запуск не создаёт дублей и приводит записи к значениям ниже.

- `probe_queue_lag` — раз в минуту: при пороге в 2 минуты задержка всплывает не позже чем
  через минуту после того, как её стало видно.
- `audit_fantasy_data` — раз в 15 минут: алерт требует двух одинаковых проходов подряд
  (`fantasy_audit`), так что устойчивое расхождение доходит до чата за полчаса, а гонка
  с пересчётом (раз в 5 минут) не доходит вовсе. Запуск, простоявший в очереди дольше
  14 минут, истекает: после долгого простоя воркера накопленные сверки иначе разбирали бы
  два процесса разом, и подтверждение «два прохода подряд» (`fantasy_audit._confirmed` —
  чтение, затем запись) сработало бы дважды — два одинаковых алерта (финальный pro-review
  недели 13, тот же класс, что гонка зонда). Следующий запуск по расписанию всё равно придёт.
  Зонду срок не ставится: его опоздание и есть то, что он меряет.
"""

from typing import Any

from django.core.management.base import BaseCommand
from django_celery_beat.models import IntervalSchedule, PeriodicTask

# (название, задача, интервал в минутах, срок жизни запуска в секундах)
SCHEDULE: tuple[tuple[str, str, int, int | None], ...] = (
    ("monitoring: задержка очереди задач", "monitoring.probe_queue_lag", 1, None),
    ("monitoring: сверка данных фэнтези", "monitoring.audit_fantasy_data", 15, 14 * 60),
)


class Command(BaseCommand):
    help = "Создать или обновить расписание мониторинга (§7). Идемпотентно."

    def handle(self, *args: Any, **options: Any) -> None:
        for name, task, minutes, expire_seconds in SCHEDULE:
            schedule, _ = IntervalSchedule.objects.get_or_create(
                every=minutes, period=IntervalSchedule.MINUTES
            )
            _, created = PeriodicTask.objects.update_or_create(
                name=name,
                defaults={
                    "task": task,
                    "interval": schedule,
                    "crontab": None,
                    "enabled": True,
                    "expire_seconds": expire_seconds,
                },
            )
            action = "создано" if created else "обновлено"
            self.stdout.write(f"{action}: {name} — {task} каждые {minutes} мин")
