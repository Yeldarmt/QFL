"""Цена учёта минут после 90-й: кого он двигает и на сколько (QFL-W8, этап 2).

Источник не отдаёт ни добавленного времени отдельным полем, ни минут игрока вовсе —
проверено по сырым страницам. Единственный след добавленного времени это минуты событий
после 90-й, и предложение этапа 2 было считать концом матча последнюю такую минуту вместо
фиксированной 90-й.

Скрипт меряет, что изменилось бы: сколько матчей это касается, на сколько вырастут минуты и
у скольких вышедших на замену переключится граница «60+» — единственное, что здесь переходит
в очки (`fantasy/scoring.py`, правило `PLAYED_60`). Решение по итогам замера — за заказчиком.

Правило интервалов повторено здесь, а не импортировано из `apps.ingest.aggregation`: тому
нужны сохранённые модели, а замер идёт по сырым страницам до всякой записи в базу. Обе
стороны обязаны совпадать, и расхождение здесь — ошибка замера, не кода.

Запуск (из /app):  python -m scripts.audit_minutes [первый_id] [последний_id] [--force]
"""

from __future__ import annotations

import collections
import json
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from apps.matches.models import MatchEvent  # noqa: E402
from apps.providers.dto import LineupSlotDTO, MatchEventDTO  # noqa: E402
from apps.providers.kff import parsers  # noqa: E402
from apps.providers.kff.client import PageNotFoundError  # noqa: E402
from scripts.audit_assists import SEASON_ID  # noqa: E402
from scripts.probe_source import CACHE_DIR, match_payloads  # noqa: E402

FULL_TIME_MINUTE = 90
CLEAN_SHEET_MINUTES = 60
DISMISSAL_TYPES = (MatchEvent.EventType.RED_CARD, MatchEvent.EventType.SECOND_YELLOW)


def _intervals(
    slots: list[LineupSlotDTO], events: list[MatchEventDTO], until: int
) -> dict[tuple[str, int], tuple[int, int]]:
    """Кто и с какой по какую минуту на поле — по паре (клуб, номер), как в рантайме."""
    entered: dict[tuple[str, int], int] = {}
    left: dict[tuple[str, int], int] = {}
    for event in sorted(events, key=lambda e: e.minute):
        key = (event.team_external_id, event.player_number)
        if event.event_type == MatchEvent.EventType.SUBSTITUTION:
            left[key] = event.minute
            if event.related_player_number is not None:
                entered[(event.team_external_id, event.related_player_number)] = event.minute
        elif event.event_type in DISMISSAL_TYPES:
            left[key] = event.minute

    intervals: dict[tuple[str, int], tuple[int, int]] = {}
    for slot in slots:
        key = (slot.team_external_id, slot.jersey_number)
        if slot.is_starter:
            start = 0
        elif key in entered:
            start = entered[key]
        else:
            continue  # остался на скамейке
        intervals[key] = (start, min(left.get(key, until), until))
    return intervals


def main(argv: list[str]) -> int:
    force = "--force" in argv
    positional = [arg for arg in argv if not arg.startswith("--")]
    first = int(positional[0]) if positional else 884
    last = int(positional[1]) if len(positional) > 1 else 1060

    played = touched = 0
    added_time: collections.Counter[int] = collections.Counter()
    minutes_changed = flips = 0
    added_minutes_total = 0
    flip_examples: list[str] = []

    for match_id in range(first, last + 1):
        try:
            detail, lineup, events = match_payloads(match_id, force=force)
        except PageNotFoundError:
            continue
        if detail is None or detail.get("season_id") != SEASON_ID or not detail.get("has_score"):
            continue
        played += 1

        dtos = list(parsers.match_events(events or {}))
        slots = list(parsers.lineup_slots(lineup or {}))
        if not dtos:
            continue

        final = max(FULL_TIME_MINUTE, max(event.minute for event in dtos))
        added_time[final - FULL_TIME_MINUTE] += 1
        if final == FULL_TIME_MINUTE:
            continue
        touched += 1

        now = _intervals(slots, dtos, FULL_TIME_MINUTE)
        proposed = _intervals(slots, dtos, final)
        for key, (start, end) in proposed.items():
            was_start, was_end = now[key]
            was, becomes = was_end - was_start, end - start
            if becomes == was:
                continue
            minutes_changed += 1
            added_minutes_total += becomes - was
            if (was < CLEAN_SHEET_MINUTES) and (becomes >= CLEAN_SHEET_MINUTES):
                flips += 1
                if len(flip_examples) < 8:
                    flip_examples.append(
                        f"матч {match_id}, клуб {key[0]} №{key[1]}: {was} → {becomes} мин"
                    )

    print(f"\nсыгранных матчей: {played}")
    print(f"матчей с событиями после {FULL_TIME_MINUTE}-й: {touched}")
    print(f"добавленное время (минут: матчей): {dict(sorted(added_time.items()))}")
    print(f"\nвыходов на поле, у которых меняются минуты: {minutes_changed}")
    print(f"суммарно добавляется минут: {added_minutes_total}")
    print(f"из них переключают границу «{CLEAN_SHEET_MINUTES}+»: {flips}")
    for example in flip_examples:
        print(f"  {example}")

    (CACHE_DIR / "minutes_audit.json").write_text(
        json.dumps(
            {
                "matches_played": played,
                "matches_with_stoppage_events": touched,
                "added_time_histogram": dict(sorted(added_time.items())),
                "appearances_with_changed_minutes": minutes_changed,
                "added_minutes_total": added_minutes_total,
                "clean_sheet_boundary_flips": flips,
                "flip_examples": flip_examples,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
