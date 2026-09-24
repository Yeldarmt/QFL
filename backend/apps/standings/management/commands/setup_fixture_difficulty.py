"""Шкала сложности соперника по умолчанию (FDR, §4.4).

Пороги — данные, а не правило игры, и правятся из админки. Команда создаёт разумный старт,
чтобы соперники не показывались без цвета на свежей установке, и **идемпотентна**: повторный
запуск приводит записи к заявленным значениям, не создавая дублей.

Командой, а не миграцией данных, по той же причине, что и зоны таблицы: миграция выполняется
на пустой базе, где турнира ещё нет, — то есть ровно тогда, когда ей нечего делать.
"""

from typing import Any

from django.core.management.base import BaseCommand

from apps.catalog.models import Tournament
from apps.providers.base import PREMIER_LEAGUE_SLUG
from apps.standings.models import FixtureDifficultyLevel

# Формат КПЛ: 16 клубов. Разбивка 3–3–4–3–3 — не поровну: середина таблицы плотная, и
# растягивать «средний» уровень честнее, чем объявлять девятое место тяжёлым соперником.
# Цвета — со снимка FPL (`17.17.47.jpg`), сдвинутые под тёмную тему: плашка стоит поверх
# формы клуба на газоне, и цвет обязан читаться на жёлтой форме «Кайрата» (проверка W10).
DEFAULT_LEVELS: tuple[tuple[int, str, str, str, str, int, int], ...] = (
    (5, "Өте қиын", "Очень тяжёлый", "Very hard", "#80072D", 1, 3),
    (4, "Қиын", "Тяжёлый", "Hard", "#C0392B", 4, 6),
    (3, "Орташа", "Средний", "Average", "#5B6570", 7, 10),
    (2, "Жеңіл", "Лёгкий", "Easy", "#2F9E44", 11, 13),
    (1, "Өте жеңіл", "Очень лёгкий", "Very easy", "#69DB7C", 14, 16),
)


class Command(BaseCommand):
    help = "Создать или обновить шкалу сложности соперника (§4.4). Идемпотентно."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--season", type=int, default=2026)
        parser.add_argument("--tournament", default=PREMIER_LEAGUE_SLUG)

    def handle(self, *args: Any, **options: Any) -> None:
        tournament = Tournament.objects.filter(slug=options["tournament"]).first()
        if tournament is None:
            self.stderr.write(
                f"Турнир {options['tournament']!r} не найден — шкала не создана. "
                "Сначала загрузите справочник (make seed-mock или sync_catalog)."
            )
            return

        season: int = options["season"]
        for level, name_kk, name_ru, name_en, color, first, last in DEFAULT_LEVELS:
            FixtureDifficultyLevel.objects.update_or_create(
                tournament=tournament,
                season=season,
                level=level,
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
                f"Уровней сложности для сезона {season}: "
                f"{FixtureDifficultyLevel.objects.filter(season=season).count()}. "
                "Дальше правятся в админке без релиза."
            )
        )
