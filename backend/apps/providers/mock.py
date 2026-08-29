"""Провайдер на фикстурах реального сезона-2026 — для разработки и тестов.

Внешний источник не дёргается вообще: данные лежат в
`apps/providers/fixtures/season_2026.json` (см. загрузчик рядом).
Пустой конструктор берёт фикстуры; явные аргументы позволяют тестам подставить свои данные.
"""

from apps.providers.base import (
    PREMIER_LEAGUE_SLUG,
    DataProvider,
    NotSupportedByProviderError,
    ProviderPageMissingError,
)
from apps.providers.capabilities import MOCK_CAPABILITIES, ProviderCapabilities
from apps.providers.dto import (
    MatchDetailsDTO,
    MatchDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)
from apps.providers.fixtures.loader import load_fixtures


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
        """Каждое поле подменяется независимо.

        Общий флаг «что-то передали» гасил фикстуры целиком: `MockProvider(player_stats=[])`
        отдавал ноль матчей вместо двадцати четырёх — тест мог зеленеть на пустоте.
        """
        fixtures = load_fixtures()

        self._matches = matches if matches is not None else fixtures.matches
        self._details = details if details is not None else fixtures.details
        self._standings = standings if standings is not None else fixtures.standings()
        self._teams = (
            teams
            if teams is not None
            else {team_id: fixtures.team_with_stadium(team_id) for team_id in fixtures.teams}
        )
        self._squads = (
            squads
            if squads is not None
            else {team_id: fixtures.squad(team_id) for team_id in fixtures.teams}
        )
        self._player_stats = player_stats if player_stats is not None else []

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        return [
            match
            for match in self._matches
            if match.tournament_slug == tournament
            and match.season == season
            and (round is None or match.round == round)
        ]

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        try:
            return self._details[external_id]
        except KeyError:
            # Не `KeyError`: обход сезона (`backfill_season`) отличает «страницы нет» от
            # сбоя и пропускает первое, а голый `KeyError` ронял команду целиком —
            # фикстуры содержат детали только сыгранных туров.
            raise ProviderPageMissingError(f"деталей матча {external_id} нет в фикстурах") from None

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        if tournament != PREMIER_LEAGUE_SLUG:
            raise NotSupportedByProviderError(
                f"фикстуры есть только для «{PREMIER_LEAGUE_SLUG}», запрошен «{tournament}»"
            )
        return list(self._standings)

    def get_team(self, external_id: str) -> TeamDTO:
        try:
            return self._teams[external_id]
        except KeyError:
            raise ProviderPageMissingError(f"клуба {external_id} нет в фикстурах") from None

    def get_squad(self, external_id: str) -> list[PlayerDTO]:
        return list(self._squads.get(external_id, []))

    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]:
        return [stats for stats in self._player_stats if stats.season == season]

    def get_teams(self, season: int) -> list[TeamDTO]:
        return list(self._teams.values())

    def get_match_ids(self) -> list[int]:
        return sorted(int(match.external_id) for match in self._matches)
