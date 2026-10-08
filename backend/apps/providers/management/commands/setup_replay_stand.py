"""Разложить стенд закрытого теста: туры 1–2 заново, под проигрыватель (`QFL_DATA_PROVIDER=replay`).

Порядок шагов и почему он такой — в `apps/providers/replay_stand.py`. Работает только на
стенде (`replay_stand_refusal`): гард не по `DEBUG`, потому что на VPS боевые настройки.

Идемпотентна, пока тест не начался: повторный запуск приводит стенд к тому же состоянию,
новый `--round-1-start` двигает расписание тура 1 и его дедлайн. Когда тур 1 серии заморожен,
команда отказывается — заново только с `--restart`.
"""

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.catalog.models import Tournament
from apps.fantasy.schedule import setup_series_rounds
from apps.providers.fixtures.loader import load_fixtures
from apps.providers.replay_stand import (
    ReplayStandError,
    ensure_replay_series,
    lay_out_season,
    other_active_series,
    refuse_started_series,
    replay_series,
    replay_stand_refusal,
    reset_replayed_rounds,
    save_replay_settings,
)


def _moment(value: str) -> datetime:
    """Время старта: ISO, без зоны — по времени Алматы (таймзона проекта)."""
    parsed = parse_datetime(value)
    if parsed is None:
        raise CommandError(f"Не время: {value!r}. Пример: 2026-10-10T15:00")
    return parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)


def _speed(value: str) -> Decimal:
    try:
        speed = Decimal(value)
    except InvalidOperation:
        raise CommandError(f"Не число: {value!r}") from None
    if speed <= 0:
        raise CommandError("Множитель скорости должен быть больше нуля.")
    return speed


class Command(BaseCommand):
    help = "Стенд закрытого теста: туры 1–2 заново под проигрыватель, серия, цены, соперники."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--round-1-start",
            type=_moment,
            help="Начало первого матча тура 1 (ISO, без зоны — Алматы). Дедлайн — за час до него.",
        )
        parser.add_argument("--speed", type=_speed, help="Множитель скорости повтора, например 6")
        parser.add_argument(
            "--restart",
            action="store_true",
            help=(
                "Удалить серию повтора целиком (команды, составы, очки, лиги) и разложить "
                "заново — после сухого прогона, перед настоящим тестом."
            ),
        )

    def handle(self, *args: Any, **options: Any) -> None:
        refusal = replay_stand_refusal()
        if refusal is not None:
            raise CommandError(refusal)

        fixtures = load_fixtures()
        try:
            with transaction.atomic():
                self._lay_out(fixtures, options)
        except ReplayStandError as error:
            raise CommandError(str(error)) from error

    def _lay_out(self, fixtures: Any, options: dict[str, Any]) -> None:
        existing = replay_series(fixtures.tournament_slug, fixtures.season)
        if options["restart"] and existing is not None:
            existing.delete()
            self.stdout.write(self.style.WARNING(f"Серия «{existing.name_ru}» удалена."))
            existing = None
        refuse_started_series(existing)
        replay = save_replay_settings(
            options["round_1_start"], options["speed"], restart=options["restart"]
        )

        call_command("seed_mock", stdout=self.stdout)
        tournament = Tournament.objects.get(slug=fixtures.tournament_slug)
        series = ensure_replay_series(tournament, fixtures.season)
        call_command("setup_scoring_rules", series=series.pk, stdout=self.stdout)
        # До сброса: цены выводятся из сыгранных туров 1–2 (см. `replay_stand.py`).
        call_command("seed_fantasy_prices", series.pk, stdout=self.stdout)

        reset = reset_replayed_rounds(tournament, fixtures.season)
        matches, replayed = lay_out_season(tournament, fixtures.season)
        self.stdout.write(
            f"Туры 1–2 сброшены: {reset} матчей. Сезон через проигрыватель: матчей {matches}, "
            f"из них с протоколом {replayed}."
        )

        for plan in setup_series_rounds(series).plans:
            if plan.deadline_at is not None:
                self.stdout.write(
                    f"  тур серии {plan.round}: дедлайн "
                    f"{timezone.localtime(plan.deadline_at):%d.%m %H:%M}, матчей {plan.matches}"
                )
            else:
                self.stdout.write(f"  тур серии {plan.round}: {plan.skipped}")

        call_command("setup_fantasy_leagues", series.pk, stdout=self.stdout)
        # Соперники без сыгранных туров: составы на тур 1, очки им начислит сам тест.
        call_command(
            "seed_fantasy_rivals", series.pk, scored_rounds=0, squad_round=[1], stdout=self.stdout
        )
        call_command("setup_fantasy_levels", stdout=self.stdout)
        self._report(series, replay)

    def _report(self, series: Any, replay: Any) -> None:
        for other in other_active_series(series):
            self.stdout.write(
                self.style.WARNING(
                    f"⚠ Серия «{other.name_ru}» (туры {other.start_round}–{other.end_round}) "
                    "тоже идёт: приложение покажет серию повтора, но её туры задачи "
                    "по-прежнему замораживают и пересчитывают."
                )
            )
        self.stdout.write(
            self.style.SUCCESS(
                f"Стенд разложен: серия «{series.name_ru}» (id {series.pk}), старт тура 1 "
                f"{timezone.localtime(replay.round_1_start):%d.%m %H:%M}, ×{replay.speed}."
            )
        )
        self.stdout.write(
            "Дальше: python manage.py setup_replay_schedule --fast; старт тура 2 — в админке "
            "(«Настройки проигрывателя туров») после трансферов, тур серии 2 заведётся сам."
        )
