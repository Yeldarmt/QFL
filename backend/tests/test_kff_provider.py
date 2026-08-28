"""ScraperProvider: какую страницу берёт каждый метод и что из неё достаёт.

Сеть мокается; страницы собираются хелпером в том же виде, в каком их отдаёт Next.js —
чанки `self.__next_f.push` с дехидрированным кешем React Query внутри.
"""

import json
from typing import Any

import httpx
import pytest
import respx

from apps.providers.base import NotSupportedByProviderError
from apps.providers.kff.client import BASE_URL, KffClient
from apps.providers.kff.provider import ScraperProvider
from apps.providers.kff.rsc import RscFormatError

CENTER_KEY = 'matches:center:{\\"group_by_date\\":true,\\"language\\":\\"ru\\",\\"season_id\\":200}'


def rsc_page(entries: dict[str, Any]) -> str:
    """Страница в формате App Router: ключи кеша внутри RSC-чанка."""
    body = ",".join(
        f'"{key}":{json.dumps(value, ensure_ascii=False)}' for key, value in entries.items()
    )
    chunk = json.dumps(f'12:[["$","$L1",null,{{"value":{{{body}}}}}]]')
    return f"<html><body><script>self.__next_f.push([1,{chunk}])</script></body></html>"


@pytest.fixture
def provider() -> ScraperProvider:
    return ScraperProvider(KffClient(min_interval_sec=0, sleep=lambda _: None))


@respx.mock
def test_get_matches_reads_source_window(provider: ScraperProvider) -> None:
    respx.get(f"{BASE_URL}/ru/matches").mock(
        return_value=httpx.Response(
            200,
            text=rsc_page(
                {
                    CENTER_KEY: {
                        "groups": [
                            {
                                "date": "2026-04-19",
                                "games": [
                                    {
                                        "id": 932,
                                        "date": "2026-04-19",
                                        "time": "16:00",
                                        "tour": 6,
                                        "home_team": {
                                            "id": 92,
                                            "name": "Женис",
                                            "name_kz": "Жеңіс",
                                        },
                                        "away_team": {
                                            "id": 51,
                                            "name": "Актобе",
                                            "name_kz": "Ақтөбе",
                                        },
                                        "home_score": 1,
                                        "away_score": 0,
                                        "has_score": True,
                                    }
                                ],
                            }
                        ]
                    }
                }
            ),
        )
    )
    matches = provider.get_matches("premier-league", 2026)
    assert [match.external_id for match in matches] == ["932"]
    assert matches[0].status == "finished"
    assert provider.get_matches("premier-league", 2026, round=7) == []


@respx.mock
def test_get_teams_takes_kazakh_names_from_list(provider: ScraperProvider) -> None:
    """Клубы создаются из списка матчей: только там источник даёт три языка."""
    respx.get(f"{BASE_URL}/ru/matches").mock(
        return_value=httpx.Response(
            200,
            text=rsc_page(
                {
                    CENTER_KEY: {
                        "groups": [
                            {
                                "games": [
                                    {
                                        "id": 1,
                                        "date": "2026-04-19",
                                        "tour": 6,
                                        "home_team": {
                                            "id": 92,
                                            "name": "Женис",
                                            "name_kz": "Жеңіс",
                                            "name_en": "Jenis",
                                        },
                                        "away_team": {
                                            "id": 51,
                                            "name": "Актобе",
                                            "name_kz": "Ақтөбе",
                                        },
                                    }
                                ]
                            }
                        ]
                    }
                }
            ),
        )
    )
    teams = {team.external_id: team for team in provider.get_teams(2026)}
    assert teams["92"].name_kk == "Жеңіс"
    assert teams["92"].name_en == "Jenis"


@respx.mock
def test_get_match_details_joins_detail_lineup_events(provider: ScraperProvider) -> None:
    respx.get(f"{BASE_URL}/ru/matches/932").mock(
        return_value=httpx.Response(
            200,
            text=rsc_page(
                {
                    "matches:932:ru:detail": {
                        "id": 932,
                        "date": "2026-04-19",
                        "time": "16:00",
                        "tour": 6,
                        "season_id": 200,
                        "home_team": {"id": 92},
                        "away_team": {"id": 51},
                        "home_score": 1,
                        "away_score": 0,
                        "has_score": True,
                        "referee": "Бағдат Абдуллаев",
                        "protocol_url": "https://kffleague.kz/storage/x.pdf",
                    },
                    "matches:932:ru:lineup": {
                        "lineups": {
                            "home_team": {
                                "team_id": 92,
                                "formation": "3-4-3",
                                "kit_color": "#191819",
                                "starters": [{"player_id": 886, "number": 13, "position": "DEF"}],
                                "substitutes": [],
                            },
                            "away_team": {"team_id": 51, "starters": [], "substitutes": []},
                        }
                    },
                    "matches:932:ru:events": {
                        "game_id": 932,
                        "events": [
                            {
                                "team_id": 92,
                                "event_type": "goal",
                                "minute": 10,
                                "player_number": 13,
                            },
                            {
                                "team_id": 51,
                                "event_type": "second_yellow",
                                "minute": 88,
                                "player_number": 17,
                            },
                        ],
                    },
                }
            ),
        )
    )
    details = provider.get_match_details("932")
    assert details.match.round == 6
    assert details.match.protocol_url.endswith(".pdf")
    assert details.home_formation == "3-4-3"
    assert details.home_kit_color == "#191819"
    assert [slot.player_external_id for slot in details.lineups] == ["886"]
    assert [event.event_type for event in details.events] == ["goal", "second_yellow"]


@respx.mock
def test_get_standings_uses_premier_league_page(provider: ScraperProvider) -> None:
    """`/ru/table` в серверных данных пуста — таблицу берём только отсюда."""
    table_route = respx.get(f"{BASE_URL}/ru/premier-league").mock(
        return_value=httpx.Response(
            200,
            text=rsc_page(
                {
                    "league:200:::::0:ru:table": {
                        "table": [
                            {
                                "position": 1,
                                "team_id": 81,
                                "points": 52,
                                "form": "WLWWW",
                                "zone": "champion",
                            }
                        ]
                    }
                }
            ),
        )
    )
    rows = provider.get_standings("premier-league", 2026)
    assert (rows[0].team_external_id, rows[0].points, rows[0].zone) == ("81", 52, "champion")
    assert table_route.call_count == 1


@respx.mock
def test_get_team_and_squad_share_one_page(provider: ScraperProvider) -> None:
    """Обзор и состав лежат на одной странице — второй вызов идёт из кеша клиента."""
    route = respx.get(f"{BASE_URL}/ru/team/92").mock(
        return_value=httpx.Response(
            200,
            text=rsc_page(
                {
                    "teams:92:200:ru:overview": {
                        "team": {"id": 92, "name": "Женис", "city": "Астана", "founded_year": 1964}
                    },
                    "teams:92:200:ru:players": [
                        {
                            "player_id": 2648,
                            "first_name": "Максим",
                            "last_name": "Плотников",
                            "jersey_number": 41,
                            "position": "GK",
                            "country_code": "BY",
                        }
                    ],
                }
            ),
        )
    )
    team = provider.get_team("92")
    squad = provider.get_squad("92")
    assert (team.city, team.founded_year, team.name_kk) == ("Астана", 1964, "")
    assert [player.jersey_number for player in squad] == [41]
    assert route.call_count == 1, "вторая страница обязана прийти из кеша"


@respx.mock
def test_get_match_ids_reads_sitemap(provider: ScraperProvider) -> None:
    respx.get(f"{BASE_URL}/sitemap.xml").mock(
        return_value=httpx.Response(
            200,
            text="<urlset><url><loc>https://kffleague.kz/matches/884</loc></url></urlset>",
        )
    )
    assert provider.get_match_ids() == [884]


def test_get_player_stats_is_not_supported(provider: ScraperProvider) -> None:
    """Источник сезонной статистики не отдаёт — считаем агрегацией из событий."""
    with pytest.raises(NotSupportedByProviderError):
        provider.get_player_stats(2026)


@respx.mock
def test_unknown_season_fails_loudly(provider: ScraperProvider) -> None:
    with pytest.raises(RscFormatError, match="идентификатор сезона"):
        provider.get_standings("premier-league", 2030)


@respx.mock
def test_missing_cache_key_fails_loudly(provider: ScraperProvider) -> None:
    """Страница ответила 200, а данных нет — это поломка структуры, не пустой результат."""
    respx.get(f"{BASE_URL}/ru/premier-league").mock(
        return_value=httpx.Response(200, text=rsc_page({"news:ru:5:pl:latest": []}))
    )
    with pytest.raises(RscFormatError):
        provider.get_standings("premier-league", 2026)
