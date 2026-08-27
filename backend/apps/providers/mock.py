"""Провайдер на фикстурах — для разработки и тестов без обращения к внешнему источнику.

В этом этапе — заготовка, реализующая контракт; фикстуры реального сезона-2026
(16 клубов, 3 тура) наполняются в этапе 4 вместе с командой `seed_mock`.
"""

from apps.providers.base import DataProvider
from apps.providers.capabilities import MOCK_CAPABILITIES, ProviderCapabilities
from apps.providers.dto import (
    MatchDetailsDTO,
    MatchDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)


class MockProvider(DataProvider):
    code = "mock"
    source_key = "mock"
    capabilities: ProviderCapabilities = MOCK_CAPABILITIES

    def __init__(
        self,
        matches: list[MatchDTO] | None = None,
        details: dict[str, MatchDetailsDTO] | None = None,
        standings: list[StandingDTO] | None = None,
        teams: dict[str, TeamDTO] | None = None,
        squads: dict[str, list[PlayerDTO]] | None = None,
        player_stats: list[PlayerStatsDTO] | None = None,
    ) -> None:
        self._matches = matches or []
        self._details = details or {}
        self._standings = standings or []
        self._teams = teams or {}
        self._squads = squads or {}
        self._player_stats = player_stats or []

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        return [
            match
            for match in self._matches
            if match.tournament_slug == tournament
            and match.season == season
            and (round is None or match.round == round)
        ]

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        return self._details[external_id]

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        return list(self._standings)

    def get_team(self, external_id: str) -> TeamDTO:
        return self._teams[external_id]

    def get_squad(self, external_id: str) -> list[PlayerDTO]:
        return list(self._squads.get(external_id, []))

    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]:
        return [stats for stats in self._player_stats if stats.season == season]
