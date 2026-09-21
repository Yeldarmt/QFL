"""Заготовка цветов формы клубов из протоколов матчей (§4.1). Идемпотентно.

**Это заготовка, а не официальные цвета клубов.** Источник цвет клуба не отдаёт вовсе: у всех
шестнадцати он либо `null`, либо `#000000` (замер kickoff этапа 4 недели 9). Зато цвет комплекта
НА МАТЧ источник отдаёт в протоколе с недели 1 — из него и собирается первое приближение:
самый частый домашний цвет клуба как заливка, самый частый гостевой как отделка. Официальные
цвета, когда их пришлют, вписываются админкой поверх.

Почему заготовка вообще нужна, а не пустые поля до ответа КФФ: без неё все шестнадцать клубов
на поле выглядят одной нейтральной футболкой, то есть экран команды (этап 5) и демо №1 (этап 7)
показывали бы механику, которую невозможно проверить глазами.

Почему цвет комплекта не берётся как есть на каждый матч: он описывает МАТЧ, а не клуб —
постоянен ровно у одного клуба из шестнадцати, остальные играли в 2–4 цветах за сезон
(`checks/stage-1-media-audit.md` §4). Поэтому здесь он сведён к одному значению на клуб и
записан в поле, которое человек вправе поправить.

Команда НЕ трогает заполненное: и повторный прогон, и правка администратора остаются как есть.
Перезаписывать было бы хуже, чем бесполезно — следующий `seed_mock` откатывал бы ручную работу.

Зачем командой, а не миграцией данных: миграция выполняется на пустой базе, где ни клубов, ни
матчей ещё нет (тот же довод, что у `setup_team_genitives` и `setup_standing_zones`).
"""

from collections import Counter
from typing import Any

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.db.models import Max

from apps.catalog.models import HEX_COLOR, Team
from apps.matches.models import Match


def _is_hex(color: str) -> bool:
    """Цвет записан как `#RRGGBB` — тем же правилом, что проверяет модель."""
    try:
        HEX_COLOR(color)
    except ValidationError:
        return False
    return True


def _most_common(colors: list[str]) -> str:
    """Самый частый цвет; при равенстве — меньший по алфавиту.

    Разрыв ничьей нужен не ради красоты: без него два прогона на одних данных давали бы разные
    цвета, и «идемпотентно» держалось бы на порядке строк в выдаче базы.
    """
    # Цвет приходит из протокола матча, то есть от источника, и формат ему никто не
    # гарантировал. Негодное отбрасывается здесь, а не падает валидатором модели на
    # `save()`: одна кривая строка в протоколе не повод оставить всю лигу без цветов.
    counted = Counter(color for color in colors if color and _is_hex(color))
    if not counted:
        return ""
    top = max(count for _, count in counted.items())
    return min(color for color, count in counted.items() if count == top)


class Command(BaseCommand):
    help = "Заполнить цвета формы клубов заготовкой из протоколов матчей (идемпотентно)"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--season",
            type=int,
            default=None,
            help="Сезон, по которому считать цвета. По умолчанию — последний в базе: форма "
            "меняется от сезона к сезону, и старые протоколы дали бы прошлогодний комплект.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        season = options["season"] or Match.objects.aggregate(last=Max("season"))["last"]
        if season is None:
            self.stderr.write("Матчей в базе нет — заготовку формы считать не из чего.")
            return

        matches = list(
            Match.objects.filter(season=season).values(
                "home_team_id", "away_team_id", "home_kit_color", "away_kit_color"
            )
        )
        home: dict[int, list[str]] = {}
        away: dict[int, list[str]] = {}
        for match in matches:
            home.setdefault(match["home_team_id"], []).append(match["home_kit_color"])
            away.setdefault(match["away_team_id"], []).append(match["away_kit_color"])

        filled = 0
        kept = 0
        without_data: list[str] = []

        for team in Team.objects.all():
            if team.kit_primary_color:
                # Заполнено — либо прошлым прогоном, либо рукой администратора. Отличить их
                # нельзя, и хорошо: ручная правка тем и ценна, что команда её не пересиливает.
                kept += 1
                continue

            primary = _most_common(home.get(team.pk, []))
            if not primary:
                without_data.append(team.name_ru or team.name_kk)
                continue

            secondary = _most_common(
                [color for color in away.get(team.pk, []) if color.upper() != primary.upper()]
            )
            team.kit_primary_color = primary
            # Пустая отделка допустима: контракт разрешит её сам (`catalog/kits.py`).
            team.kit_secondary_color = secondary
            team.save(
                update_fields=["kit_primary_color", "kit_secondary_color", "updated_at"],
            )
            filled += 1

        self.stdout.write(
            f"Форма клубов, сезон {season}: заполнено {filled}, оставлено как есть {kept}"
        )
        if without_data:
            # Не ошибка: новичок лиги ещё не сыграл дома. Но молчать нельзя — такой клуб
            # останется нейтральным на поле, и заметить это можно будет только глазами.
            self.stderr.write(
                "Нет домашних протоколов с цветом для клубов: "
                f"{', '.join(sorted(without_data))}. На поле они будут нейтральными — "
                "впишите цвета формы в админке."
            )
