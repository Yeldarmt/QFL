"""Перевод payload источника в DTO.

Чистые функции без сети и без Django: провайдер отвечает за запросы, парсеры — за
структуру. Так карту «поле источника → поле DTO» можно проверить тестами на словарях,
а не на страницах по 800 КБ.

Соответствие ключей payload и сущностей — в `docs/data-audit.md`, раздел 3.
"""

import re
from datetime import UTC, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from apps.providers.base import PREMIER_LEAGUE_SLUG
from apps.providers.dto import (
    LineupSlotDTO,
    MatchDetailsDTO,
    MatchDTO,
    MatchEventDTO,
    PlayerDTO,
    StadiumDTO,
    StandingDTO,
    TeamDTO,
)
from apps.providers.kff.rsc import RscFormatError

TOURNAMENT_SLUG = PREMIER_LEAGUE_SLUG

# Типы событий источника → коды нашей модели. Полный перечень выяснен расширенным
# аудитом по всем 172 сыгранным матчам сезона-2026 (docs/data-audit.md, раздел 4).
EVENT_TYPES: dict[str, str] = {
    "goal": "goal",
    "penalty": "penalty_goal",
    "missed_penalty": "penalty_missed",
    "own_goal": "own_goal",
    "yellow_card": "yellow_card",
    "second_yellow": "second_yellow",
    "red_card": "red_card",
    "substitution": "substitution",
}

POSITIONS = {"GK", "DEF", "MID", "FWD"}

# Статусы источника → статусы §2.1. Проверено на 178 деталях матчей сезона-2026.
SOURCE_STATUSES: dict[str, str] = {
    "finished": "finished",
    "upcoming": "scheduled",
    "technical_defeat": "technical_defeat",
}
_MATCH_ID_RE = re.compile(r"/matches/(\d+)</loc>")


def _text(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    return "" if value is None else str(value)


def _int(payload: dict[str, Any], key: str) -> int | None:
    value = payload.get(key)
    return int(value) if isinstance(value, int | float | str) and str(value).isdigit() else None


def kickoff_at(date_text: str, time_text: str | None) -> datetime | None:
    """Дата и время матча в UTC. Источник отдаёт местное время Asia/Almaty (UTC+5)."""
    if not date_text:
        return None
    parsed_date = datetime.strptime(date_text, "%Y-%m-%d").date()
    parsed_time = time(0, 0)
    if time_text:
        hours, _, minutes = time_text.partition(":")
        parsed_time = time(int(hours), int(minutes or 0))
    local = datetime.combine(parsed_date, parsed_time, tzinfo=ZoneInfo("Asia/Almaty"))
    return local.astimezone(UTC)


def match_status(payload: dict[str, Any]) -> str:
    """Статус матча по строке `status` источника плюс live-флаги.

    Карта построена на факте, а не на догадке: обход всех закешированных деталей
    (178 матчей сезона-2026) дал ровно три значения — `finished` (172), `upcoming` (5)
    и `technical_defeat` (1). Значения для переноса матча среди них нет.

    Незнакомое значение — громкая ошибка (§11), а не тихий фолбэк в `scheduled`: так мы
    узнаем настоящее имя статуса от источника, а не подменим перенесённый матч
    несостоявшимся. Прежнее состояние матча в базе при этом не перезаписывается.
    """
    if payload.get("is_live"):
        phase = _text(payload, "live_phase").lower()
        return "halftime" if phase in {"halftime", "half_time", "break"} else "live"

    source_status = _text(payload, "status")
    if source_status:
        try:
            return SOURCE_STATUSES[source_status]
        except KeyError:
            raise RscFormatError(
                f"неизвестный статус матча {source_status!r} — добавьте его в карту "
                "и перепроверьте docs/data-audit.md"
            ) from None

    # Список матчей строку `status` не отдаёт вовсе — там статус выводится из флагов.
    if payload.get("is_technical"):
        return "technical_defeat"
    if payload.get("has_score") or payload.get("home_score") is not None:
        return "finished"
    return "scheduled"


def stadium_from(payload: dict[str, Any] | None) -> StadiumDTO | None:
    if not payload or payload.get("id") is None:
        return None
    return StadiumDTO(
        external_id=str(payload["id"]),
        name_ru=_text(payload, "name"),
        name_en=_text(payload, "name_en"),
        city=_text(payload, "city"),
        capacity=_int(payload, "capacity"),
        field_type=_text(payload, "field_type"),
        address=_text(payload, "address"),
    )


def team_from_center(payload: dict[str, Any]) -> TeamDTO:
    """Клуб из списка матчей — **единственное место, где источник даёт три языка**.

    На странице клуба и в деталях матча казахского и английского названий нет вовсе
    (проверено в кеше 2026-08-28), поэтому клубы создаются именно отсюда.
    """
    return TeamDTO(
        external_id=str(payload["id"]),
        name_ru=_text(payload, "name"),
        name_kk=_text(payload, "name_kz"),
        name_en=_text(payload, "name_en"),
        primary_color=_text(payload, "primary_color"),
        secondary_color=_text(payload, "secondary_color"),
        accent_color=_text(payload, "accent_color"),
        logo_url=_text(payload, "logo_url"),
    )


def team_from_overview(payload: dict[str, Any]) -> TeamDTO:
    """Клуб со страницы клуба: город, сайт, год основания, цвета — но без казахского имени."""
    team = payload["team"]
    stadium = team.get("stadium") or {}
    return TeamDTO(
        external_id=str(team["id"]),
        name_ru=_text(team, "name"),
        city=_text(team, "city"),
        primary_color=_text(team, "primary_color"),
        secondary_color=_text(team, "secondary_color"),
        accent_color=_text(team, "accent_color"),
        founded_year=_int(team, "founded_year"),
        website=_text(team, "website"),
        logo_url=_text(team, "logo_url"),
        stadium=stadium_from({**stadium, "id": stadium.get("id")} if stadium.get("id") else None),
    )


def _match_dto(raw: dict[str, Any], season: int, *, referee: str = "") -> MatchDTO:
    """Матч из payload источника.

    Один маппер на список и на страницу матча: раньше их было два по восемнадцать
    одинаковых полей, и расхождение уже случилось — список молча терял `ticket_url`,
    `is_free_entry`, `protocol_url`, `live_phase`, `minute` и `half`, хотя источник их
    отдаёт (проверено живьём 2026-08-28, dedup-pass W2). Судья — единственное поле,
    которого в списке действительно нет.
    """
    stadium = raw.get("stadium") or {}
    return MatchDTO(
        external_id=str(raw["id"]),
        tournament_slug=TOURNAMENT_SLUG,
        season=season,
        round=int(raw["tour"]),
        stage_name=_text(raw, "stage_name"),
        home_team_external_id=str(raw["home_team"]["id"]),
        away_team_external_id=str(raw["away_team"]["id"]),
        status=match_status(raw),
        kickoff_at=kickoff_at(_text(raw, "date"), raw.get("time")),
        is_schedule_tentative=bool(raw.get("is_schedule_tentative")),
        home_score=_int(raw, "home_score"),
        away_score=_int(raw, "away_score"),
        home_penalty_score=_int(raw, "home_penalty_score"),
        away_penalty_score=_int(raw, "away_penalty_score"),
        minute=_int(raw, "minute"),
        half=_int(raw, "half"),
        live_phase=_text(raw, "live_phase"),
        stadium_external_id=str(stadium["id"]) if stadium.get("id") else None,
        stadium=stadium_from(stadium),
        attendance=_int(raw, "visitors"),
        referee=referee,
        protocol_url=_text(raw, "protocol_url"),
        ticket_url=_text(raw, "ticket_url"),
        is_free_entry=bool(raw.get("is_free_entry")),
    )


def match_from_center(game: dict[str, Any], season: int) -> MatchDTO:
    """Матч из списка тура. Судьи в списке нет — он приходит только со страницы матча."""
    return _match_dto(game, season)


def matches_from_center(payload: dict[str, Any], season: int) -> list[MatchDTO]:
    matches: list[MatchDTO] = []
    for group in payload.get("groups") or []:
        for game in group.get("games") or []:
            matches.append(match_from_center(game, season))
    return matches


def teams_from_center(payload: dict[str, Any]) -> dict[str, TeamDTO]:
    teams: dict[str, TeamDTO] = {}
    for group in payload.get("groups") or []:
        for game in group.get("games") or []:
            for side in ("home_team", "away_team"):
                dto = team_from_center(game[side])
                teams[dto.external_id] = dto
    return teams


def match_from_detail(payload: dict[str, Any], season: int) -> MatchDTO:
    """Матч со своей страницы: те же поля плюс судья."""
    return _match_dto(payload, season, referee=_text(payload, "referee"))


def lineup_slots(payload: dict[str, Any]) -> tuple[LineupSlotDTO, ...]:
    slots: list[LineupSlotDTO] = []
    lineups = payload.get("lineups") or {}
    for side in ("home_team", "away_team"):
        side_data = lineups.get(side) or {}
        team_id = side_data.get("team_id")
        if team_id is None:
            continue
        for group, is_starter in (("starters", True), ("substitutes", False)):
            for slot in side_data.get(group) or []:
                position = _text(slot, "position")
                country = slot.get("country") or {}
                slots.append(
                    LineupSlotDTO(
                        team_external_id=str(team_id),
                        player_external_id=str(slot["player_id"]),
                        jersey_number=int(slot["number"]),
                        position=position if position in POSITIONS else "MID",
                        is_starter=is_starter,
                        field_position=_text(slot, "field_position"),
                        is_captain=bool(slot.get("is_captain")),
                        first_name=_text(slot, "first_name"),
                        last_name=_text(slot, "last_name"),
                        country_code=_text(country, "code"),
                        country_name=_text(country, "name"),
                    )
                )
    return tuple(slots)


def match_events(payload: dict[str, Any]) -> tuple[MatchEventDTO, ...]:
    """События матча.

    Неизвестный тип события — громкая ошибка: молчаливый пропуск уже один раз скрыл
    существование `missed_penalty` и привёл к неверному вердикту аудита (§11).
    """
    events: list[MatchEventDTO] = []
    for event in payload.get("events") or []:
        source_type = _text(event, "event_type")
        mapped = EVENT_TYPES.get(source_type)
        if mapped is None:
            raise RscFormatError(
                f"неизвестный тип события {source_type!r} в матче {payload.get('game_id')} — "
                "добавьте маппинг и перепроверьте docs/data-audit.md"
            )
        number = _int(event, "player_number")
        if number is None:
            raise RscFormatError(
                f"событие {source_type} на {event.get('minute')}' без номера игрока — "
                "без номера событие не привязать к игроку"
            )
        events.append(
            MatchEventDTO(
                team_external_id=str(event["team_id"]),
                event_type=mapped,
                minute=int(event["minute"]),
                player_number=number,
                player_external_id=str(event["player_id"]) if event.get("player_id") else None,
                player_name=_text(event, "player_name"),
                half=_int(event, "half"),
                assist_player_external_id=(
                    str(event["assist_player_id"]) if event.get("assist_player_id") else None
                ),
                assist_player_number=_int(event, "assist_player_number"),
                assist_player_name=_text(event, "assist_player_name"),
                related_player_external_id=(
                    str(event["player2_id"]) if event.get("player2_id") else None
                ),
                related_player_number=_int(event, "player2_number"),
            )
        )
    return tuple(events)


def match_details_from(
    detail: dict[str, Any],
    lineup: dict[str, Any] | None,
    events: dict[str, Any] | None,
    season: int,
) -> MatchDetailsDTO:
    lineups = lineup or {}
    sides = lineups.get("lineups") or {}
    return MatchDetailsDTO(
        match=match_from_detail(detail, season),
        lineups=lineup_slots(lineups),
        events=match_events(events or {}),
        home_formation=_text(sides.get("home_team") or {}, "formation"),
        away_formation=_text(sides.get("away_team") or {}, "formation"),
        home_coach=_text(sides.get("home_team") or {}, "coach_name"),
        away_coach=_text(sides.get("away_team") or {}, "coach_name"),
        home_kit_color=_text(sides.get("home_team") or {}, "kit_color"),
        away_kit_color=_text(sides.get("away_team") or {}, "kit_color"),
    )


def standings_from(payload: dict[str, Any]) -> list[StandingDTO]:
    rows = payload.get("table")
    if not rows:
        # Пустая таблица — признак сломанного парсера, а не пустой лиги (§11).
        raise RscFormatError("таблица источника пуста — проверьте структуру страницы")
    return [
        StandingDTO(
            team_external_id=str(row["team_id"]),
            position=int(row["position"]),
            played=int(row.get("games_played") or 0),
            wins=int(row.get("wins") or 0),
            draws=int(row.get("draws") or 0),
            losses=int(row.get("losses") or 0),
            goals_for=int(row.get("goals_scored") or 0),
            goals_against=int(row.get("goals_conceded") or 0),
            goal_difference=int(row.get("goal_difference") or 0),
            points=int(row.get("points") or 0),
            form=_text(row, "form")[:5],
            zone=_text(row, "zone"),
            position_change=_int(row, "position_change"),
            total_yellow_cards=int(row.get("total_yellow_cards") or 0),
            total_red_cards=int(row.get("total_red_cards") or 0),
        )
        for row in rows
    ]


def players_from_team(payload: list[dict[str, Any]], team_external_id: str) -> list[PlayerDTO]:
    """Состав клуба — **единственное место, откуда берутся фото игроков**.

    Источник кладёт в состав клуба четыре готовых размера фото структурными полями, а не
    картинками в разметке, поэтому ресайз на нашей стороне не нужен. Берём два: аватар для
    карточки на поле и крупный для карточки игрока (замер этапа 1 недели 9).

    Из заявки на матч фото НЕ берётся, хотя поле `photo_url` там тоже есть: оно содержит
    другой вариант картинки (`_leaderboard_<hash>.png` против `_main.webp` здесь), и два
    пишущих пути перещёлкивали бы фото при каждом прогоне ingest.
    """
    players: list[PlayerDTO] = []
    for item in payload:
        position = _text(item, "position")
        players.append(
            PlayerDTO(
                external_id=str(item["player_id"]),
                first_name=_text(item, "first_name"),
                last_name=_text(item, "last_name"),
                position=position if position in POSITIONS else "MID",
                team_external_id=team_external_id,
                jersey_number=_int(item, "jersey_number"),
                country_code=_text(item, "country_code"),
                country_name=_text(item, "nationality"),
                photo_url_avatar=_text(item, "photo_url_avatar"),
                photo_url_large=_text(item, "photo_url_player_page"),
            )
        )
    return players


def match_ids_from_sitemap(xml: str) -> list[int]:
    """Идентификаторы всех матчей из sitemap — вход для бэкфилла сезона."""
    return sorted({int(found) for found in _MATCH_ID_RE.findall(xml)})
