"""Сверка загруженного тура с источником — доказательство DoD недели 2.

**Разбор payload здесь свой, независимый от `apps/providers/kff/`.** Это принципиально:
если сверять базу тем же кодом, которым её наполняли, проверяется парсер сам собой, и
ошибка в нём выглядит как совпадение. Здесь свои сканер JSON и карта типов событий —
намеренный дубль ради независимости.

Из рантайма переиспользуется только клиент (`KffClient`): ограничения §5.2 — не чаще
одного запроса в 2 секунды, честный User-Agent, запрет закрытых путей — обязательны и
для сверки.

Запуск (из /app):  python -m scripts.verify_round --round 22
"""

from __future__ import annotations

import argparse
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

CHUNK_RE = re.compile(r'self\.__next_f\.push\(\[1,\s*("(?:[^"\\]|\\.)*")\s*\]\)')

# Независимая копия карты типов событий: сверка не должна зависеть от карты рантайма.
EXPECTED_EVENT_TYPES = {
    "goal": "goal",
    "penalty": "penalty_goal",
    "missed_penalty": "penalty_missed",
    "own_goal": "own_goal",
    "yellow_card": "yellow_card",
    "second_yellow": "second_yellow",
    "red_card": "red_card",
    "substitution": "substitution",
}


@dataclass
class Diff:
    """Одно расхождение: где, что в базе, что у источника."""

    where: str
    field: str
    ours: object
    theirs: object


@dataclass
class Report:
    round_number: int
    matches_checked: int = 0
    events_checked: int = 0
    lineups_checked: int = 0
    standings_checked: int = 0
    diffs: list[Diff] = field(default_factory=list)

    def add(self, where: str, name: str, ours: object, theirs: object) -> None:
        if ours != theirs:
            self.diffs.append(Diff(where, name, ours, theirs))


def payload_of(html: str) -> str:
    """Склейка RSC-чанков — своя реализация, не `rsc.flight`."""
    return "".join(json.loads(chunk) for chunk in CHUNK_RE.findall(html))


class SourceFormatError(RuntimeError):
    """Структура страницы не та, которую умеет читать сверка.

    Падать громко здесь так же важно, как в рантайме (§11): иначе смена вёрстки источника
    выдаст стену разрозненных расхождений вместо одного понятного сообщения.
    """


def grab(payload: str, marker: str) -> Any:
    """Вырезать JSON после маркера — свой сканер, не `rsc.json_after`."""
    start = payload.find(marker)
    if start == -1:
        return None
    index = start + len(marker)
    while index < len(payload) and payload[index] not in "{[":
        index += 1
    if index >= len(payload):
        raise SourceFormatError(f"после {marker!r} нет ни объекта, ни массива")

    opener = payload[index]
    closer = {"{": "}", "[": "]"}[opener]
    depth, cursor, in_string, escaped = 0, index, False, False
    while cursor < len(payload):
        char = payload[cursor]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                break
        cursor += 1
    if depth != 0:
        raise SourceFormatError(f"не найден закрывающий {closer} для {marker!r}")

    raw = payload[index : cursor + 1].replace('"$undefined"', "null")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SourceFormatError(f"после {marker!r} лежит не JSON: {exc}") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", type=int, default=22)
    parser.add_argument("--season", type=int, default=2026)
    args = parser.parse_args()

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    import django

    django.setup()

    import logging

    logging.disable(logging.INFO)

    from apps.matches.models import Lineup, Match, MatchEvent
    from apps.providers.kff.client import KffClient
    from apps.standings.models import Standing

    report = Report(round_number=args.round)
    client = KffClient()

    matches = list(
        Match.objects.filter(season=args.season, round=args.round)
        .select_related("home_team", "away_team", "stadium")
        .order_by("kickoff_at")
    )
    if not matches:
        print(f"В базе нет матчей тура {args.round} за сезон {args.season} — сначала бэкфилл")
        return 1

    for match in matches:
        external_id = match.external_id("kff")
        if not external_id:
            report.add(f"матч {match.pk}", "external_id", None, "есть у источника")
            continue

        html = client.fetch(f"/ru/matches/{external_id}", bypass_cache=True)
        payload = payload_of(html)
        detail = grab(payload, f'"matches:{external_id}:ru:detail":') or {}
        events = grab(payload, f'"matches:{external_id}:ru:events":') or {}
        lineup = grab(payload, f'"matches:{external_id}:ru:lineup":') or {}

        where = f"матч {external_id} ({match.home_team.name_ru} — {match.away_team.name_ru})"
        report.matches_checked += 1
        report.add(where, "тур", match.round, detail.get("tour"))
        report.add(where, "счёт хозяев", match.home_score, detail.get("home_score"))
        report.add(where, "счёт гостей", match.away_score, detail.get("away_score"))
        report.add(where, "посещаемость", match.attendance, detail.get("visitors"))
        report.add(where, "судья", match.referee, detail.get("referee") or "")
        source_stadium = detail.get("stadium") or {}
        report.add(
            where,
            "стадион: идентификатор",
            match.stadium.external_id("kff") if match.stadium else None,
            str(source_stadium["id"]) if source_stadium.get("id") else None,
        )
        # Этап 5 научил маппер создавать стадион из данных матча — значит сверять надо не
        # только наличие ссылки, но и сами перенесённые поля.
        report.add(
            where,
            "стадион: название",
            match.stadium.name_ru if match.stadium else None,
            source_stadium.get("name"),
        )
        report.add(
            where,
            "стадион: город",
            match.stadium.city if match.stadium else None,
            source_stadium.get("city") or "",
        )

        all_source_events = events.get("events") or []
        unknown_types = sorted(
            {
                str(event.get("event_type"))
                for event in all_source_events
                if event.get("event_type") not in EXPECTED_EVENT_TYPES
            }
        )
        if unknown_types:
            # Незнакомый тип не выбрасываем молча: он означает, что источник изменился,
            # а карта типов устарела (так однажды потерялся `missed_penalty`).
            report.add(where, "неизвестные типы событий", [], unknown_types)
        source_events = [
            event for event in all_source_events if event.get("event_type") in EXPECTED_EVENT_TYPES
        ]
        ours_events = list(MatchEvent.objects.filter(match=match))
        report.events_checked += len(source_events)
        report.add(where, "число событий", len(ours_events), len(source_events))

        ours_signature = sorted(
            (event.minute, event.event_type, event.source_player_number) for event in ours_events
        )
        theirs_signature = sorted(
            (
                event["minute"],
                EXPECTED_EVENT_TYPES[event["event_type"]],
                event.get("player_number"),
            )
            for event in source_events
        )
        report.add(where, "состав событий", ours_signature, theirs_signature)

        # Фамилия и гражданство в кортеже не для красоты: этап 5 научил маппер заводить
        # игрока из заявки, когда его нет в справочнике, и без этих полей сверка
        # подтверждала бы только наличие строк, а не корректность переноса данных.
        source_slots: list[tuple[str, int, bool, str, str]] = []
        for side in ("home_team", "away_team"):
            side_data = (lineup.get("lineups") or {}).get(side) or {}
            team_id = str(side_data.get("team_id"))
            for group, starter in (("starters", True), ("substitutes", False)):
                for slot in side_data.get(group) or []:
                    country = slot.get("country") or {}
                    source_slots.append(
                        (
                            team_id,
                            int(slot["number"]),
                            starter,
                            str(slot.get("last_name") or ""),
                            str(country.get("code") or ""),
                        )
                    )
        ours_slots = [
            (
                slot.team.external_id("kff") or "",
                slot.jersey_number,
                slot.is_starter,
                slot.player.last_name,
                slot.player.country_code,
            )
            for slot in Lineup.objects.filter(match=match).select_related("team", "player")
        ]
        report.lineups_checked += len(source_slots)
        report.add(where, "число заявок", len(ours_slots), len(source_slots))
        report.add(where, "состав заявок", sorted(ours_slots), sorted(source_slots))

    table_payload = payload_of(client.fetch("/ru/premier-league", bypass_cache=True))
    table_key = next(
        (key for key in re.findall(r'"(league:[^"]*)"', table_payload) if key.endswith(":table")),
        None,
    )
    table = grab(table_payload, f'"{table_key}":') if table_key else None
    rows = (table or {}).get("table") or []
    for row in rows:
        team_id = str(row["team_id"])
        standing = (
            Standing.objects.filter(season=args.season, team__external_ids__kff=team_id)
            .select_related("team")
            .first()
        )
        where = f"таблица: клуб {team_id} ({row.get('team_name')})"
        if standing is None:
            report.add(where, "строка", None, "есть у источника")
            continue
        report.standings_checked += 1
        report.add(where, "позиция", standing.position, row["position"])
        report.add(where, "очки", standing.points, row["points"])
        report.add(where, "игры", standing.played, row.get("games_played"))
        report.add(where, "победы", standing.wins, row.get("wins"))
        report.add(where, "ничьи", standing.draws, row.get("draws"))
        report.add(where, "поражения", standing.losses, row.get("losses"))
        report.add(where, "забито", standing.goals_for, row.get("goals_scored"))
        report.add(where, "пропущено", standing.goals_against, row.get("goals_conceded"))
        report.add(where, "разница", standing.goal_difference, row.get("goal_difference"))
        report.add(where, "форма", standing.form, (row.get("form") or "")[:5])
        report.add(where, "зона", standing.zone, row.get("zone") or "")

    print(f"Сверка тура {report.round_number} сезона {args.season}")
    print(f"  матчей: {report.matches_checked}")
    print(f"  событий у источника: {report.events_checked}")
    print(f"  заявок у источника: {report.lineups_checked}")
    print(f"  строк таблицы: {report.standings_checked}")
    print(f"  расхождений: {len(report.diffs)}")
    for diff in report.diffs:
        print(f"    [{diff.where}] {diff.field}: у нас {diff.ours!r}, у источника {diff.theirs!r}")

    client.close()
    return 0 if not report.diffs else 2


if __name__ == "__main__":
    raise SystemExit(main())
