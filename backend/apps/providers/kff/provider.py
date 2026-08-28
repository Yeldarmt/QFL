"""`ScraperProvider` — источник данных этапа 0 (парсинг kffleague.kz).

Запросы делает `client.py` (ограничения §5.2 живут там), структуру разбирают `rsc.py`
и `parsers.py`. Здесь только склейка: какую страницу взять под какой метод §5.1.

Два ограничения источника, определяющие устройство методов (docs/data-audit.md):

- **Список матчей отдаёт только первые 50** матчей сезона. Поэтому `get_matches` — это
  дешёвое окно источника, а полный сезон собирается бэкфиллом по `get_match_ids()`.
- **Казахские и английские названия клубов есть только в списке матчей.** Поэтому клубы
  создаются из него, а `get_team()` даёт остальное: город, сайт, год основания, стадион.
"""

from apps.providers.base import (
    PREMIER_LEAGUE_SLUG,
    DataProvider,
    NotSupportedByProviderError,
)
from apps.providers.capabilities import KFF_SCRAPER_CAPABILITIES, ProviderCapabilities
from apps.providers.dto import (
    MatchDetailsDTO,
    MatchDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)
from apps.providers.kff import parsers
from apps.providers.kff.client import KffClient
from apps.providers.kff.rsc import RscFormatError, cache_keys, dict_after, flight, json_after

SEASON_IDS: dict[int, int] = {2026: 200}

MATCHES_PATH = "/ru/matches"
TABLE_PATH = "/ru/premier-league"
SITEMAP_PATH = "/sitemap.xml"


class ScraperProvider(DataProvider):
    code = "scraper"
    source_key = "kff"
    capabilities: ProviderCapabilities = KFF_SCRAPER_CAPABILITIES

    def __init__(self, client: KffClient | None = None) -> None:
        self._client = client or KffClient()

    @staticmethod
    def _require_supported_tournament(tournament: str) -> None:
        """Единственная страница таблицы у источника — премьер-лига.

        Молча вернуть её в ответ на запрос другого турнира нельзя: в модели уже есть
        `Tournament.Kind.CUP`, и подмена выглядела бы как настоящие кубковые данные.
        """
        if tournament != PREMIER_LEAGUE_SLUG:
            raise NotSupportedByProviderError(
                f"источник отдаёт только «{PREMIER_LEAGUE_SLUG}», запрошен «{tournament}»"
            )

    def slow_requests(self) -> int:
        """Сколько ответов источника были медленнее порога — для алерта §11."""
        return self._client.slow_requests()

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        """Окно календаря, которое источник отдаёт одной страницей (первые 50 матчей).

        Полный сезон — через `get_match_ids()` плюс `get_match_details()`: списки глубже
        не отдаются, а обход 240 страниц не должен прятаться внутри одного вызова.
        """
        self._require_supported_tournament(tournament)
        payload = self._center_payload(season)
        matches = parsers.matches_from_center(payload, season)
        if round is not None:
            matches = [match for match in matches if match.round == round]
        return matches

    def get_teams(self, season: int) -> list[TeamDTO]:
        """Клубы с тремя языками названий — из списка матчей, другого источника нет.

        Часть необязательного контракта `DataProvider` (см. `base.py`).
        """
        payload = self._center_payload(season)
        return list(parsers.teams_from_center(payload).values())

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        return self._match_details(external_id, bypass_cache=False)

    def get_live_match_details(self, external_id: str) -> MatchDetailsDTO:
        """То же, но одним запросом мимо кеша: live-синк обязан видеть свежий счёт (§6.4)."""
        return self._match_details(external_id, bypass_cache=True)

    def _match_details(self, external_id: str, *, bypass_cache: bool) -> MatchDetailsDTO:
        html = self._client.fetch(f"{MATCHES_PATH}/{external_id}", bypass_cache=bypass_cache)
        payload = flight(html)
        detail = dict_after(payload, f'"matches:{external_id}:ru:detail":')
        lineup = json_after(payload, f'"matches:{external_id}:ru:lineup":')
        events = json_after(payload, f'"matches:{external_id}:ru:events":')
        season = self._season_year(detail.get("season_id"))
        return parsers.match_details_from(
            detail,
            lineup if isinstance(lineup, dict) else None,
            events if isinstance(events, dict) else None,
            season,
        )

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        """Таблица берётся с `/ru/premier-league`: `/ru/table` в серверных данных пуста."""
        self._require_supported_tournament(tournament)
        season_id = self._season_id(season)  # проверяем до сети: незачем тратить запрос
        payload = flight(self._client.fetch(TABLE_PATH))
        key = self._find_key(payload, f"league:{season_id}:", "table")
        table = dict_after(payload, f'"{key}":')
        return parsers.standings_from(table)

    def get_team(self, external_id: str) -> TeamDTO:
        """Клуб со страницы клуба: город, сайт, год основания, цвета.

        Казахского и английского названий здесь нет — их отдаёт только список матчей,
        поэтому `stadium` тоже приходит без идентификатора (в обзоре клуба у стадиона
        только имя и город) и в DTO не попадает.
        """
        payload = flight(self._client.fetch(f"/ru/team/{external_id}"))
        for season in SEASON_IDS.values():
            overview = json_after(payload, f'"teams:{external_id}:{season}:ru:overview":')
            if isinstance(overview, dict):
                return parsers.team_from_overview(overview)
        raise RscFormatError(f"на странице клуба {external_id} нет обзора сезона")

    def get_squad(self, external_id: str) -> list[PlayerDTO]:
        payload = flight(self._client.fetch(f"/ru/team/{external_id}"))
        for season in SEASON_IDS.values():
            players = json_after(payload, f'"teams:{external_id}:{season}:ru:players":')
            if isinstance(players, list):
                return parsers.players_from_team(players, external_id)
        raise RscFormatError(f"на странице клуба {external_id} нет состава")

    def get_match_ids(self) -> list[int]:
        """Идентификаторы **всех** матчей источника из sitemap — вход для бэкфилла.

        Сезон здесь не фильтруется и параметра не имеет: sitemap сезон не различает
        (проверено на живых данных — 1041 идентификатор с 2 по 1787, все сезоны сразу).
        Отбор по сезону возможен только по `season_id` в деталях конкретного матча,
        поэтому это делает бэкфилл, а не провайдер.

        Сверх интерфейса §5.1: без этого метода календарь произвольного тура недостижим,
        потому что списки отдают только первые 50 матчей. Решение kickoff от 2026-08-28.
        """
        return parsers.match_ids_from_sitemap(self._client.fetch(SITEMAP_PATH))

    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]:
        """Источник сезонной статистики не отдаёт (docs/data-audit.md, раздел 3).

        `PlayerSeasonStats` считается агрегацией из событий — это наша задача, а не
        обязанность провайдера: иначе логика подсчёта расплывётся по реализациям.
        """
        raise NotSupportedByProviderError(
            "kffleague.kz не отдаёт статистику игрока за сезон — используйте агрегацию событий"
        )

    def _center_payload(self, season: int) -> dict[str, object]:
        season_id = self._season_id(season)  # проверяем до сети
        payload = flight(self._client.fetch(MATCHES_PATH))
        key = self._find_key(payload, "matches:center:", f'season_id\\":{season_id}')
        return dict_after(payload, f'"{key}":')

    def _find_key(self, payload: str, prefix: str, contains: str = "") -> str:
        """Найти ключ кеша по префиксу, не завися от порядка полей внутри него.

        React Query сериализует параметры запроса в сам ключ, и порядок полей — деталь
        его реализации: собирать её вручную значило бы ломаться на каждом обновлении.
        """
        for key in cache_keys(payload):
            if key.startswith(prefix) and contains in key:
                return key
        raise RscFormatError(
            f"на странице нет ключа с префиксом {prefix!r}"
            + (f" и подстрокой {contains!r}" if contains else "")
        )

    def _season_id(self, season: int) -> int:
        try:
            return SEASON_IDS[season]
        except KeyError:
            raise RscFormatError(
                f"идентификатор сезона {season} у источника неизвестен; "
                f"известны: {sorted(SEASON_IDS)}"
            ) from None

    def _season_year(self, season_id: object) -> int:
        for year, known_id in SEASON_IDS.items():
            if known_id == season_id:
                return year
        raise RscFormatError(f"страница относится к неизвестному сезону источника: {season_id}")
