"""Завести автоматические лиги серии: общую и по одной на каждый клуб (§4.4).

Идемпотентна, как `setup_fantasy_rounds` и `setup_scoring_rules`: повторный запуск ничего
не удваивает и нужен после того, как в календарь турнира приехал новый клуб.

Вывод намеренно подробный и громкий на пустоте (§11): серия без общей лиги — это экран
«Мои лиги», пустой у каждого пользователя, и узнать об этом администратор обязан здесь, а
не из обращения игрока.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from apps.fantasy.leagues import setup_series_leagues
from apps.fantasy.models import FantasyLeague, FantasySeries


class Command(BaseCommand):
    help = "Создать общую и клубные лиги серии (§4.4). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("series_id", type=int, help="Идентификатор серии")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            series = FantasySeries.objects.get(pk=options["series_id"])
        except FantasySeries.DoesNotExist as error:
            raise CommandError(f"Серии {options['series_id']} нет.") from error

        setups = setup_series_leagues(series)
        self.stdout.write(f"Серия «{series.name_ru}»")
        for setup in setups:
            mark = "создана" if setup.created else "уже была"
            self.stdout.write(f"  {setup.league} ({mark})")

        clubs = [setup for setup in setups if setup.league.kind == FantasyLeague.Kind.CLUB]
        if not clubs:
            self.stdout.write(
                self.style.WARNING(
                    "\nКлубных лиг не создано: в календаре турнира за этот сезон нет ни одного "
                    "матча. Клубы берутся из календаря — загрузите его и запустите команду снова."
                )
            )
            return

        created = sum(1 for setup in setups if setup.created)
        self.stdout.write(
            self.style.SUCCESS(
                f"\nЛиг у серии {len(setups)}: общая и {len(clubs)} клубных. "
                f"Создано за этот запуск: {created}."
            )
        )
