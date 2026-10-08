"""Загрузка фикстур JSON в DTO.

Фикстуры — данные, а не код, поэтому лежат в JSON. Валидация — сама конструкция DTO:
опечатка в структуре падает здесь, а не в тесте через три шага.
"""

import json
from collections.abc import Iterable
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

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

FIXTURE_PATH = Path(__file__).resolve().parent / "season_2026.json"


class FixtureData:
    """Разобранные фикстуры: клубы, игроки, матчи, протоколы и посчитанная таблица."""

    def __init__(self, raw: dict[str, Any]) -> None:
        self.season: int = raw["meta"]["season"]
        self.tournament_slug: str = raw["meta"]["tournament_slug"]
        self.tournament_names: dict[str, str] = raw["meta"]["tournament"]
        stadiums = {item["external_id"]: StadiumDTO(**item) for item in raw["stadiums"]}
        self.teams: dict[str, TeamDTO] = {}
        for item in raw["teams"]:
            self.teams[item["external_id"]] = TeamDTO(**item)
        self.players: list[PlayerDTO] = [PlayerDTO(**item) for item in raw["players"]]
        self.matches: list[MatchDTO] = [
            MatchDTO(
                **{
                    **item,
                    "kickoff_at": (
                        datetime.fromisoformat(item["kickoff_at"]) if item["kickoff_at"] else None
                    ),
                }
            )
            for item in raw["matches"]
        ]
        self.stadiums = stadiums
        self.details: dict[str, MatchDetailsDTO] = {}
        matches_by_id = {match.external_id: match for match in self.matches}
        for match_id, detail in raw["match_details"].items():
            self.details[match_id] = MatchDetailsDTO(
                match=matches_by_id[match_id],
                lineups=tuple(LineupSlotDTO(**slot) for slot in detail["lineups"]),
                events=tuple(MatchEventDTO(**event) for event in detail["events"]),
                home_formation=detail["home_formation"],
                away_formation=detail["away_formation"],
                home_kit_color=detail.get("home_kit_color", ""),
                away_kit_color=detail.get("away_kit_color", ""),
                # Тренеры и судьи в фикстурах отсутствуют намеренно: согласованное
                # исключение из §11 покрывает только игроков. В рантайме на неделе 2
                # эти поля заполняет `ScraperProvider` — в репозиторий они не попадают.
            )

    def squad(self, team_external_id: str) -> list[PlayerDTO]:
        return [player for player in self.players if player.team_external_id == team_external_id]

    def team_with_stadium(self, team_external_id: str) -> TeamDTO:
        """Клуб со стадионом, если он известен из его домашних матчей."""
        team = self.teams[team_external_id]
        for match in self.matches:
            if match.home_team_external_id == team_external_id and match.stadium_external_id:
                return _with_stadium(team, self.stadiums[match.stadium_external_id])
        return team

    def standings(self) -> list[StandingDTO]:
        """Таблица считается из результатов матчей — один источник правды на фикстуры.

        Реальную таблицу источника не берём: она отражает 22 тура, а фикстуры — два,
        и числа бы разъехались. `zone` остаётся пустым, потому что цветовые зоны
        настраиваются на бэкенде (§2.2), а угадывать пороги в фикстурах нельзя.
        """
        return standings_from_matches(self.teams, self.matches)


def standings_from_matches(teams: Iterable[str], matches: Iterable[MatchDTO]) -> list[StandingDTO]:
    """Таблица по сыгранным матчам: очки 3/1/0, порядок — очки, разница, забитые.

    Сыгранным считается матч со счётом. Отдельной функцией, а не только методом фикстур:
    проигрыватель туров (`replay.py`) считает ей же таблицу на текущий момент повтора, и
    второй экземпляр правил подсчёта разошёлся бы с фикстурой при первой правке.
    """
    team_ids = list(teams)
    rows: dict[str, dict[str, int]] = {
        team_id: {
            "played": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "goals_for": 0,
            "goals_against": 0,
            "points": 0,
        }
        for team_id in team_ids
    }
    form: dict[str, list[str]] = {team_id: [] for team_id in team_ids}
    played_matches = [
        match for match in matches if match.home_score is not None and match.away_score is not None
    ]
    for match in sorted(played_matches, key=lambda item: (item.round, item.external_id)):
        home_score, away_score = match.home_score, match.away_score
        if home_score is None or away_score is None:  # сужение типов для mypy
            continue
        home, away = match.home_team_external_id, match.away_team_external_id
        for team_id, scored, conceded in (
            (home, home_score, away_score),
            (away, away_score, home_score),
        ):
            row = rows[team_id]
            row["played"] += 1
            row["goals_for"] += scored
            row["goals_against"] += conceded
            if scored > conceded:
                row["wins"] += 1
                row["points"] += 3
                form[team_id].append("W")
            elif scored == conceded:
                row["draws"] += 1
                row["points"] += 1
                form[team_id].append("D")
            else:
                row["losses"] += 1
                form[team_id].append("L")

    ordered = sorted(
        rows.items(),
        key=lambda item: (
            -item[1]["points"],
            -(item[1]["goals_for"] - item[1]["goals_against"]),
            -item[1]["goals_for"],
        ),
    )
    return [
        StandingDTO(
            team_external_id=team_id,
            position=position,
            played=row["played"],
            wins=row["wins"],
            draws=row["draws"],
            losses=row["losses"],
            goals_for=row["goals_for"],
            goals_against=row["goals_against"],
            goal_difference=row["goals_for"] - row["goals_against"],
            points=row["points"],
            form="".join(form[team_id][-5:]),
        )
        for position, (team_id, row) in enumerate(ordered, start=1)
    ]


def _with_stadium(team: TeamDTO, stadium: StadiumDTO) -> TeamDTO:
    return TeamDTO(
        external_id=team.external_id,
        name_ru=team.name_ru,
        name_kk=team.name_kk,
        name_en=team.name_en,
        city=team.city or stadium.city,
        primary_color=team.primary_color,
        secondary_color=team.secondary_color,
        accent_color=team.accent_color,
        founded_year=team.founded_year,
        website=team.website,
        stadium=stadium,
    )


@lru_cache(maxsize=1)
def load_fixtures() -> FixtureData:
    raw: dict[str, Any] = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return FixtureData(raw)
