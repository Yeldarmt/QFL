"""Дефолтные цветовые зоны таблицы (§2.2).

Зоны — данные, правятся из админки. Команда создаёт разумный старт, чтобы таблица не
показывалась без зон на свежей установке, и **идемпотентна**: повторный запуск приводит
записи к заявленным значениям, не создавая дублей.

Почему командой, а не только миграцией данных: миграция выполняется на пустой базе, где
турнира ещё нет, — то есть именно в том случае, для которого она написана, она ничего не
сделала бы. Команда вызывается после появления турнира (из `seed_mock` и вручную).
"""

from typing import Any

from django.core.management.base import BaseCommand

from apps.catalog.models import Tournament
from apps.providers.base import PREMIER_LEAGUE_SLUG
from apps.standings.models import StandingZone

# Формат КПЛ: 16 клубов, еврокубковая зона сверху, две последние позиции — вылет.
# Цвета соседних зон обязаны различаться глазом: прежний зелёный «Чемпиона» `#0B7A3B` рядом с
# «Лигой чемпионов» `#1B7F5A` давал ΔE2000 = 7 и читался одной зоной (сухой прогон 2 закрытого
# теста). Чемпион — золотом; порог ΔE2000 ≥ 20 между любыми двумя держит тест. Вылет — `#D9453D`:
# прежний `#B23A3A` давал 2,9:1 к строке тёмной темы, и четырёхточечная полоса не читалась;
# контраст ≥ 3:1 к поверхностям строки (и к белой светлой темы) держит тест.
DEFAULT_ZONES: tuple[tuple[str, str, str, str, str, int, int], ...] = (
    ("champion", "Чемпион", "Чемпион", "Champion", "#C9A227", 1, 1),
    (
        "champions_league",
        "Чемпиондар лигасы",
        "Лига чемпионов",
        "Champions League",
        "#1B7F5A",
        2,
        2,
    ),
    (
        "conference_league",
        "Конференция лигасы",
        "Лига конференций",
        "Conference League",
        "#2E6DB4",
        3,
        4,
    ),
    ("relegation", "Түсу аймағы", "Зона вылета", "Relegation", "#D9453D", 15, 16),
)


class Command(BaseCommand):
    help = "Создать или обновить цветовые зоны таблицы (§2.2). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--season", type=int, default=2026)
        parser.add_argument("--tournament", default=PREMIER_LEAGUE_SLUG)

    def handle(self, *args: Any, **options: Any) -> None:
        tournament = Tournament.objects.filter(slug=options["tournament"]).first()
        if tournament is None:
            self.stderr.write(
                f"Турнир {options['tournament']!r} не найден — зоны не созданы. "
                "Сначала загрузите справочник (make seed-mock или sync_catalog)."
            )
            return

        season: int = options["season"]
        for code, name_kk, name_ru, name_en, color, first, last in DEFAULT_ZONES:
            StandingZone.objects.update_or_create(
                tournament=tournament,
                season=season,
                code=code,
                defaults={
                    "name_kk": name_kk,
                    "name_ru": name_ru,
                    "name_en": name_en,
                    "color": color,
                    "position_from": first,
                    "position_to": last,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Зоны таблицы для сезона {season}: "
                f"{StandingZone.objects.filter(season=season).count()}. "
                "Дальше правятся в админке без релиза."
            )
        )
