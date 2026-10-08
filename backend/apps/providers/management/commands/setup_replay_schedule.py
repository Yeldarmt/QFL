"""Расписание задач под ускоренный повтор туров — и возврат к штатному. Идемпотентно.

`--fast` работает только на стенде закрытого теста (`replay_stand_refusal`): частый опрос
источника в бою — это лишние запросы к kffleague.kz и риск блокировки (§5.2). `--normal`
гарда не имеет: вернуть штатное расписание безопасно где угодно.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.providers.replay_stand import apply_schedule, replay_stand_refusal


class Command(BaseCommand):
    help = "Ускоренное расписание задач под повтор туров (--fast) или штатное (--normal)."

    def add_arguments(self, parser: CommandParser) -> None:
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--fast", action="store_true", help="Интервалы под повтор с ускорением")
        mode.add_argument("--normal", action="store_true", help="Штатные интервалы (§6.4)")

    def handle(self, *args: Any, **options: Any) -> None:
        fast = options["fast"]
        if fast:
            refusal = replay_stand_refusal()
            if refusal is not None:
                raise CommandError(refusal)
        for name, every, period in apply_schedule(fast=fast):
            self.stdout.write(f"  {name}: каждые {every} {period}")
        self.stdout.write(
            self.style.SUCCESS("Расписание ускорено." if fast else "Расписание штатное.")
        )
