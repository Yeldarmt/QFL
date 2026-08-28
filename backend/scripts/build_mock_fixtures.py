"""Сборка фикстур `MockProvider` из кеша пробника.

Не рантайм-код: запускается вручную, когда фикстуры нужно пересобрать или обновить.
Фикстуры — данные, а не код: JSON ревьюится и обновляется без правки логики.

В фикстуры попадают ТОЛЬКО спортивные данные (названия, имена, номера, амплуа,
гражданство, счёт, события). Логотипы клубов и фото игроков не переносятся — §5.2 и §11.

Запуск (из /app):  python -m scripts.build_mock_fixtures
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from apps.providers.base import PREMIER_LEAGUE_SLUG
from apps.providers.kff.parsers import EVENT_TYPES
from apps.providers.kff.rsc import flight, json_after

BACKEND_DIR = Path(__file__).resolve().parents[1]
CACHE_DIR = BACKEND_DIR / ".probe-cache"
OUTPUT = BACKEND_DIR / "apps" / "providers" / "fixtures" / "season_2026.json"

SEASON = 2026
TOURNAMENT_SLUG = PREMIER_LEAGUE_SLUG
FINISHED_TOURS = (1, 2)

POSITION_MAP = {"GK": "GK", "DEF": "DEF", "MID": "MID", "FWD": "FWD"}
# Карта типов событий одна на проект — в парсерах рантайма. Вторая копия здесь уже
# однажды стоила неверного вердикта аудита: скрипт молча выбрасывал `missed_penalty`,
# которого в его копии не было.
EVENT_TYPE_MAP = EVENT_TYPES


def flight_of(path: Path) -> str:
    return flight(path.read_text(encoding="utf-8"))


def dict_after(payload: str, marker: str) -> dict[str, Any]:
    """Как `json_after`, но требует объект: иначе структура страницы изменилась."""
    value = json_after(payload, marker)
    if not isinstance(value, dict):
        raise SystemExit(
            f"после {marker!r} ожидался объект, получено {type(value).__name__} — "
            "проверьте формат страницы источника"
        )
    return value


def collect_calendar() -> list[dict[str, Any]]:
    path = next(CACHE_DIR.glob("ru_matches_calendar*"))
    text = flight_of(path)
    raw = re.findall(
        r'\{"id":\d+,"date":"20\d\d-\d\d-\d\d","time":.*?"is_schedule_tentative":(?:true|false)',
        text,
    )
    games: list[dict[str, Any]] = []
    for chunk in raw:
        try:
            games.append(json.loads(chunk + "}"))
        except json.JSONDecodeError:
            continue
    return games


def team_payload(game: dict[str, Any], side: str) -> dict[str, Any]:
    team = game[f"{side}_team"]
    return {
        "external_id": str(team["id"]),
        "name_ru": team["name"],
        "name_kk": team.get("name_kz") or "",
        "name_en": team.get("name_en") or "",
        "primary_color": team.get("primary_color") or "",
    }


def stadium_payload(game: dict[str, Any]) -> dict[str, Any] | None:
    stadium = game.get("stadium")
    if not stadium:
        return None
    return {
        "external_id": str(stadium["id"]),
        "name_ru": stadium["name"],
        "name_en": stadium.get("name_en") or "",
        "city": stadium.get("city") or "",
        "capacity": stadium.get("capacity"),
        "field_type": stadium.get("field_type") or "",
    }


def build() -> dict[str, Any]:
    calendar = collect_calendar()
    teams: dict[str, dict[str, Any]] = {}
    stadiums: dict[str, dict[str, Any]] = {}
    players: dict[str, dict[str, Any]] = {}
    matches: list[dict[str, Any]] = []
    details: dict[str, Any] = {}

    for game in calendar:
        if game["tour"] not in FINISHED_TOURS:
            continue
        for side in ("home", "away"):
            payload = team_payload(game, side)
            teams[payload["external_id"]] = payload
        stadium = stadium_payload(game)
        if stadium:
            stadiums[stadium["external_id"]] = stadium

        match_id = str(game["id"])
        match_record: dict[str, Any] = {
            "external_id": match_id,
            "tournament_slug": TOURNAMENT_SLUG,
            "season": SEASON,
            "round": game["tour"],
            "stage_name": game.get("stage_name") or "",
            "home_team_external_id": str(game["home_team"]["id"]),
            "away_team_external_id": str(game["away_team"]["id"]),
            "status": "finished",
            "kickoff_at": f"{game['date']}T{game.get('time') or '00:00'}:00+05:00",
            "home_score": game.get("home_score"),
            "away_score": game.get("away_score"),
            "attendance": game.get("visitors"),
            "stadium_external_id": str(game["stadium"]["id"]) if game.get("stadium") else None,
        }
        matches.append(match_record)

        page = next(CACHE_DIR.glob(f"ru_matches_{match_id}.*"), None)
        if page is None:
            raise SystemExit(f"нет страницы матча {match_id} в кеше — дозагрузите пробником")
        text = flight_of(page)
        lineup_payload = dict_after(text, f'"matches:{match_id}:ru:lineup":')
        events_payload = dict_after(text, f'"matches:{match_id}:ru:events":')
        detail_payload = dict_after(text, f'"matches:{match_id}:ru:detail":')

        lineups: list[dict[str, Any]] = []
        for side in ("home_team", "away_team"):
            side_data = lineup_payload["lineups"][side]
            team_id = str(side_data["team_id"])
            for group, is_starter in (("starters", True), ("substitutes", False)):
                for slot in side_data.get(group) or []:
                    player_id = str(slot["player_id"])
                    country = slot.get("country") or {}
                    players[player_id] = {
                        "external_id": player_id,
                        "first_name": slot["first_name"],
                        "last_name": slot["last_name"],
                        "position": POSITION_MAP.get(slot["position"], "MID"),
                        "team_external_id": team_id,
                        "jersey_number": slot["number"],
                        "country_code": country.get("code") or "",
                        "country_name": country.get("name") or "",
                    }
                    lineups.append(
                        {
                            "team_external_id": team_id,
                            "player_external_id": player_id,
                            "jersey_number": slot["number"],
                            "position": POSITION_MAP.get(slot["position"], "MID"),
                            "is_starter": is_starter,
                            "field_position": slot.get("field_position") or "",
                            "is_captain": bool(slot.get("is_captain")),
                        }
                    )

        events: list[dict[str, Any]] = []
        for event in events_payload.get("events") or []:
            mapped = EVENT_TYPE_MAP.get(event["event_type"])
            if mapped is None:
                # Молчаливый пропуск неизвестного типа уже один раз стоил неверного
                # вердикта аудита по незабитым пенальти (§11: падать громко).
                raise SystemExit(
                    f"матч {match_id}: неизвестный тип события {event['event_type']!r} — "
                    "добавьте маппинг и перепроверьте docs/data-audit.md"
                )
            events.append(
                {
                    "team_external_id": str(event["team_id"]),
                    "event_type": mapped,
                    "minute": event["minute"],
                    "half": event.get("half"),
                    "player_number": event.get("player_number"),
                    "player_external_id": (
                        str(event["player_id"]) if event.get("player_id") else None
                    ),
                    "player_name": event.get("player_name") or "",
                    "assist_player_external_id": (
                        str(event["assist_player_id"]) if event.get("assist_player_id") else None
                    ),
                    "assist_player_number": event.get("assist_player_number"),
                    "related_player_external_id": (
                        str(event["player2_id"]) if event.get("player2_id") else None
                    ),
                    "related_player_number": event.get("player2_number"),
                }
            )

        # Ссылка на официальный протокол — инструмент ручной сверки начислений (§4.3).
        match_record["protocol_url"] = detail_payload.get("protocol_url") or ""

        lineups_by_team = {
            side: str(lineup_payload["lineups"][side]["team_id"])
            for side in ("home_team", "away_team")
        }
        details[match_id] = {
            "lineups": lineups,
            "events": events,
            "home_formation": lineup_payload["lineups"]["home_team"].get("formation") or "",
            "away_formation": lineup_payload["lineups"]["away_team"].get("formation") or "",
            # ФИО тренеров и судей в фикстуры НЕ переносятся: согласованное исключение
            # из §11 покрывает только игроков (имя, номер, амплуа, гражданство).
            # Цвета формы — не персональные данные, переносятся.
            "home_kit_color": lineup_payload["lineups"]["home_team"].get("kit_color") or "",
            "away_kit_color": lineup_payload["lineups"]["away_team"].get("kit_color") or "",
            "teams": lineups_by_team,
        }

    upcoming = build_upcoming(teams)
    matches.extend(upcoming)

    return {
        "meta": {
            "source": "kffleague.kz",
            "season": SEASON,
            "tournament_slug": TOURNAMENT_SLUG,
            "tournament": {
                "name_kk": "Қазақстан Премьер-Лигасы",
                "name_ru": "Премьер-Лига",
                "name_en": "Kazakhstan Premier League",
            },
            "finished_tours": list(FINISHED_TOURS),
            "note": (
                "Спортивные данные реального сезона-2026. Логотипы клубов и фото игроков "
                "намеренно не переносятся (ТЗ §5.2, §11). Пересобирается скриптом "
                "backend/scripts/build_mock_fixtures.py."
            ),
        },
        "teams": sorted(teams.values(), key=lambda item: int(item["external_id"])),
        "stadiums": sorted(stadiums.values(), key=lambda item: int(item["external_id"])),
        "players": sorted(players.values(), key=lambda item: int(item["external_id"])),
        "matches": matches,
        "match_details": details,
    }


def build_upcoming(teams: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Предстоящий тур — из `next_game` таблицы: настоящий календарь, а не подмена статуса."""
    path = next(CACHE_DIR.glob("ru_premier-league*"))
    table = dict_after(flight_of(path), '"league:200:::::0:ru:table":')
    seen: set[tuple[str, str]] = set()
    upcoming: list[dict[str, Any]] = []
    for row in table["table"]:
        game = row.get("next_game")
        if not game:
            continue
        home_id = str(row["team_id"]) if game["is_home"] else str(game["opponent_id"])
        away_id = str(game["opponent_id"]) if game["is_home"] else str(row["team_id"])
        key = (home_id, away_id)
        if key in seen or home_id not in teams or away_id not in teams:
            continue
        seen.add(key)
        upcoming.append(
            {
                "external_id": str(game["game_id"]),
                "tournament_slug": TOURNAMENT_SLUG,
                "season": SEASON,
                "round": 23,
                "stage_name": "Тур 23",
                "home_team_external_id": home_id,
                "away_team_external_id": away_id,
                "status": "scheduled",
                "kickoff_at": f"{game['date']}T18:00:00+05:00",
                "home_score": None,
                "away_score": None,
                "attendance": None,
                "stadium_external_id": None,
            }
        )
    return upcoming


def main() -> int:
    data = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        f"{OUTPUT.relative_to(BACKEND_DIR)}: "
        f"{len(data['teams'])} клубов, {len(data['players'])} игроков, "
        f"{len(data['matches'])} матчей, {len(data['match_details'])} протоколов"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
