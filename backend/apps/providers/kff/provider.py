"""Провайдер парсинга kffleague.kz — этап 0 источника данных.

Реализуется на неделе 2 (§10). Здесь объявлены только его возможности: они выяснены
аудитом (docs/data-audit.md §7) и уже нужны, чтобы правила начисления не обещали
пользователю то, чего источник не даёт.

Клиент источника и разбор RSC лежат рядом в этом же пакете: `client.py` (rate limit,
robots-guard, ретраи, кеш) и `rsc.py`. `/api/` и `/_next/` закрыты `robots.txt` источника
и не используются даже для разведки.
"""

from apps.providers.base import DataProvider, NotSupportedByProviderError
from apps.providers.capabilities import KFF_SCRAPER_CAPABILITIES, ProviderCapabilities
from apps.providers.dto import (
    MatchDetailsDTO,
    MatchDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)

_NOT_YET = "ScraperProvider реализуется на неделе 2 (ТЗ §10)"


class ScraperProvider(DataProvider):
    code = "scraper"
    source_key = "kff"
    capabilities: ProviderCapabilities = KFF_SCRAPER_CAPABILITIES

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        raise NotImplementedError(_NOT_YET)

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        raise NotImplementedError(_NOT_YET)

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        raise NotImplementedError(_NOT_YET)

    def get_team(self, external_id: str) -> TeamDTO:
        raise NotImplementedError(_NOT_YET)

    def get_squad(self, external_id: str) -> list[PlayerDTO]:
        raise NotImplementedError(_NOT_YET)

    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]:
        """Источник сезонной статистики не отдаёт (аудит §3).

        `PlayerSeasonStats` считается агрегацией из событий — это наша задача, а не
        обязанность провайдера: иначе логика подсчёта расплывётся по каждой реализации.
        """
        raise NotSupportedByProviderError(
            "kffleague.kz не отдаёт статистику игрока за сезон — используйте агрегацию событий"
        )
