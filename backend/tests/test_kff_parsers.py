"""Карта «поле источника → поле DTO».

Проверяется на словарях, а не на страницах по 800 КБ: так видно, что именно сломалось,
и тесты не зависят от сети. Структуры взяты из реального payload (docs/data-audit.md §3).
"""

import dataclasses
from datetime import UTC, datetime

import pytest

from apps.providers.kff import parsers
from apps.providers.kff.rsc import RscFormatError


def test_kickoff_at_converts_almaty_local_time_to_utc() -> None:
    """Источник отдаёт местное время; в базе всё в UTC (§6.1, TIME_ZONE=Asia/Almaty)."""
    assert parsers.kickoff_at("2026-04-19", "16:00") == datetime(2026, 4, 19, 11, 0, tzinfo=UTC)


def test_kickoff_at_without_time_is_midnight_local() -> None:
    assert parsers.kickoff_at("2026-11-01", None) == datetime(2026, 10, 31, 19, 0, tzinfo=UTC)


def test_kickoff_at_without_date_is_none() -> None:
    assert parsers.kickoff_at("", "18:00") is None


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        # Значения, фактически встреченные на 178 деталях матчей сезона-2026.
        ({"status": "finished", "has_score": True}, "finished"),
        ({"status": "upcoming", "has_score": False}, "scheduled"),
        ({"status": "technical_defeat", "is_technical": True}, "technical_defeat"),
        # live-состояния источник в выборку не отдал (матчей в игре не было) — берём из флагов.
        ({"is_live": True, "live_phase": "first_half"}, "live"),
        ({"is_live": True, "live_phase": "halftime"}, "halftime"),
        # Список матчей строки `status` не содержит вовсе.
        ({"has_score": True, "home_score": 1}, "finished"),
        ({"is_technical": True, "has_score": True}, "technical_defeat"),
        ({}, "scheduled"),
    ],
)
def test_match_status_uses_source_status_then_flags(
    payload: dict[str, object], expected: str
) -> None:
    assert parsers.match_status(payload) == expected


def test_unknown_status_fails_loudly() -> None:
    """Незнакомый статус не должен схлопываться в «не начался».

    Перенос матча (§2.1) источник в наших данных ни разу не отдал, и как он его называет —
    неизвестно. Громкая ошибка сообщит настоящее имя, вместо того чтобы показать
    перенесённый матч как предстоящий.
    """
    with pytest.raises(RscFormatError, match="неизвестный статус матча"):
        parsers.match_status({"status": "abandoned"})


def test_team_from_center_takes_three_languages() -> None:
    """Список матчей — единственное место, где источник даёт казахское название."""
    dto = parsers.team_from_center(
        {"id": 318, "name": "Окжетпес", "name_kz": "Оқжетпес", "name_en": "Okzhetpes"}
    )
    assert (dto.external_id, dto.name_kk, dto.name_ru, dto.name_en) == (
        "318",
        "Оқжетпес",
        "Окжетпес",
        "Okzhetpes",
    )


def test_team_from_overview_has_no_kazakh_name() -> None:
    """На странице клуба казахского названия нет — маппер обязан не затирать сохранённое."""
    dto = parsers.team_from_overview(
        {
            "team": {
                "id": 92,
                "name": "Женис",
                "city": "Астана",
                "website": "https://jenisfk.kz",
                "founded_year": 1964,
                "primary_color": "#000000",
                "stadium": {"name": "СК «Астана Арена»", "city": "Астана"},
            }
        }
    )
    assert dto.name_kk == ""
    assert (dto.city, dto.website, dto.founded_year) == ("Астана", "https://jenisfk.kz", 1964)
    # У стадиона в обзоре клуба нет идентификатора — сущность из него не собрать.
    assert dto.stadium is None


def test_match_from_center_maps_score_and_attendance() -> None:
    dto = parsers.match_from_center(
        {
            "id": 932,
            "date": "2026-04-19",
            "time": "16:00",
            "tour": 6,
            "stage_name": "Тур 6",
            "home_team": {"id": 92},
            "away_team": {"id": 51},
            "home_score": 1,
            "away_score": 0,
            "visitors": 11400,
            "has_score": True,
            "stadium": {"id": 3},
        },
        season=2026,
    )
    assert (dto.external_id, dto.round, dto.status) == ("932", 6, "finished")
    assert (dto.home_score, dto.away_score, dto.attendance) == (1, 0, 11400)
    assert dto.stadium_external_id == "3"


def test_events_map_all_source_types() -> None:
    """Полный перечень типов выяснен обходом всех 172 сыгранных матчей сезона."""
    payload = {
        "game_id": 1,
        "events": [
            {"team_id": 1, "event_type": source, "minute": 10, "player_number": 7}
            for source in parsers.EVENT_TYPES
        ],
    }
    events = parsers.match_events(payload)
    assert [event.event_type for event in events] == list(parsers.EVENT_TYPES.values())
    assert "second_yellow" in {event.event_type for event in events}


def test_unknown_event_type_fails_loudly() -> None:
    """Молчаливый пропуск однажды скрыл `missed_penalty` и дал неверный вердикт аудита."""
    with pytest.raises(RscFormatError, match="неизвестный тип события"):
        parsers.match_events(
            {"game_id": 1, "events": [{"team_id": 1, "event_type": "var_review", "minute": 5}]}
        )


def test_event_without_number_fails_loudly() -> None:
    """Без номера событие не привязать к игроку: идентификатор источник часто не даёт."""
    with pytest.raises(RscFormatError, match="без номера игрока"):
        parsers.match_events(
            {"game_id": 1, "events": [{"team_id": 1, "event_type": "goal", "minute": 5}]}
        )


def test_goal_keeps_assist_and_goalkeeper_separately() -> None:
    """У гола `player2` — пропустивший вратарь, ассистент лежит в `assist_player_*`."""
    events = parsers.match_events(
        {
            "game_id": 1,
            "events": [
                {
                    "team_id": 92,
                    "event_type": "goal",
                    "minute": 24,
                    "player_number": 7,
                    "player_id": 1726,
                    "assist_player_id": 1794,
                    "player2_id": 1805,
                    "player2_number": 16,
                }
            ],
        }
    )
    assert events[0].assist_player_external_id == "1794"
    assert events[0].related_player_external_id == "1805"


def test_assist_name_survives_the_dto_boundary() -> None:
    """Имя ассистента источник отдаёт, а DTO до этапа 2 его выбрасывал.

    Ровно на этом терялась четверть голов: без имени пас, пришедший без идентификатора и
    без номера, привязать не к чему (замер этапа 1, `checks/stage-1-feed-audit.md`).
    """
    events = parsers.match_events(
        {
            "game_id": 1,
            "events": [
                {
                    "team_id": 92,
                    "event_type": "goal",
                    "minute": 24,
                    "player_number": 7,
                    "player_id": 1726,
                    "assist_player_name": "Асхат Тағыберген",
                }
            ],
        }
    )
    assert events[0].assist_player_external_id is None
    assert events[0].assist_player_number is None
    assert events[0].assist_player_name == "Асхат Тағыберген"


def test_lineup_slots_split_starters_and_bench() -> None:
    slots = parsers.lineup_slots(
        {
            "lineups": {
                "home_team": {
                    "team_id": 92,
                    "starters": [
                        {"player_id": 2648, "number": 41, "position": "GK", "is_captain": True}
                    ],
                    "substitutes": [{"player_id": 886, "number": 13, "position": "DEF"}],
                },
                "away_team": {"team_id": 51, "starters": [], "substitutes": []},
            }
        }
    )
    assert [(slot.player_external_id, slot.is_starter, slot.is_captain) for slot in slots] == [
        ("2648", True, True),
        ("886", False, False),
    ]


def test_standings_keep_zone_and_form() -> None:
    """`zone` и `form` источник отдаёт — на неделе 1 фикстуры их теряли."""
    rows = parsers.standings_from(
        {
            "table": [
                {
                    "position": 1,
                    "team_id": 81,
                    "games_played": 22,
                    "wins": 16,
                    "draws": 4,
                    "losses": 2,
                    "goals_scored": 43,
                    "goals_conceded": 16,
                    "goal_difference": 27,
                    "points": 52,
                    "form": "WLWWW",
                    "zone": "champion",
                    "total_yellow_cards": 46,
                    "total_red_cards": 1,
                }
            ]
        }
    )
    assert (rows[0].points, rows[0].form, rows[0].zone) == (52, "WLWWW", "champion")


def test_empty_standings_fail_loudly() -> None:
    """Пустая таблица — сломанный парсер, а не пустая лига (§11)."""
    with pytest.raises(RscFormatError, match="таблица источника пуста"):
        parsers.standings_from({"table": []})


def test_players_from_team_keep_citizenship() -> None:
    players = parsers.players_from_team(
        [
            {
                "player_id": 2648,
                "first_name": "Максим",
                "last_name": "Плотников",
                "jersey_number": 41,
                "position": "GK",
                "country_code": "BY",
                "nationality": "Беларусь",
            }
        ],
        team_external_id="92",
    )
    assert (players[0].position, players[0].country_code) == ("GK", "BY")
    assert players[0].team_external_id == "92"


def test_players_from_team_takes_two_photo_variants() -> None:
    """Источник отдаёт четыре размера — берём аватар и крупный, остальные не наши.

    `photo_url` источника здесь НЕ берётся намеренно: под этим именем состав клуба отдаёт
    `_main.webp`, а заявка матча — `_leaderboard`, и поле с одним именем означало бы в
    контракте разные картинки. Крупный вариант приезжает из `photo_url_player_page`.
    """
    players = parsers.players_from_team(
        [
            {
                "player_id": 2648,
                "first_name": "Максим",
                "last_name": "Плотников",
                "position": "GK",
                "photo_url": "https://kffleague.kz/storage/qfl-files/player_photos/18251_main.webp",
                "photo_url_avatar": (
                    "https://kffleague.kz/storage/qfl-files/player_photos/18251_avatar.png"
                ),
                "photo_url_leaderboard": (
                    "https://kffleague.kz/storage/qfl-files/player_photos/18251_leaderboard.png"
                ),
                "photo_url_player_page": (
                    "https://kffleague.kz/storage/qfl-files/player_photos/"
                    "18251_player_page_6bd33445.png"
                ),
            }
        ],
        team_external_id="92",
    )

    assert players[0].photo_url_avatar.endswith("18251_avatar.png")
    assert players[0].photo_url_large.endswith("18251_player_page_6bd33445.png")


def test_players_from_team_without_photo_leaves_fields_empty() -> None:
    """Фото есть не у всех: замер недели 9 нашёл 32 игрока из 502 без него.

    Пустое поле — штатный случай, из-за которого клиент показывает силуэт, а не ошибку.
    """
    players = parsers.players_from_team(
        [{"player_id": 1, "first_name": "И", "last_name": "И", "position": "DEF"}], "92"
    )

    assert (players[0].photo_url_avatar, players[0].photo_url_large) == ("", "")


def test_unknown_position_falls_back_to_midfielder() -> None:
    players = parsers.players_from_team(
        [{"player_id": 1, "first_name": "И", "last_name": "И", "position": "СТРАЙКЕР"}], "92"
    )
    assert players[0].position == "MID"


def test_match_ids_from_sitemap() -> None:
    xml = """<urlset>
    <url><loc>https://kffleague.kz/matches/884</loc></url>
    <url><loc>https://kffleague.kz/matches/1122</loc></url>
    <url><loc>https://kffleague.kz/team/92</loc></url>
    <url><loc>https://kffleague.kz/matches/884</loc></url>
    </urlset>"""
    assert parsers.match_ids_from_sitemap(xml) == [884, 1122]


def test_stadium_keeps_address() -> None:
    """Адрес стадиона источник отдаёт, а фикстуры недели 1 его теряли."""
    dto = parsers.stadium_from(
        {
            "id": 6,
            "name": "«Окжетпес»",
            "city": "Кокшетау",
            "capacity": 6000,
            "field_type": "artificial",
            "address": "ул. Абая, 1",
        }
    )
    assert dto is not None
    assert (dto.capacity, dto.field_type, dto.address) == (6000, "artificial", "ул. Абая, 1")


def test_stadium_without_id_is_none() -> None:
    """В обзоре клуба у стадиона только имя и город — сущности из этого не собрать."""
    assert parsers.stadium_from({"name": "СК «Астана Арена»", "city": "Астана"}) is None


def test_match_from_center_keeps_fields_the_list_actually_provides() -> None:
    """Список тура отдаёт больше, чем маппер брал.

    Проверено живьём 2026-08-28: в payload списка есть `ticket_url`, `is_free_entry`,
    `protocol_url`, `live_phase`, `minute` и `half`. Раньше маппер списка и маппер
    страницы матча были двумя копиями по восемнадцать полей, и список эти шесть терял
    (dedup-pass W2). Судья — единственное поле, которого в списке действительно нет.
    """
    game = {
        "id": 1053,
        "date": "2026-08-16",
        "time": "18:00",
        "tour": 22,
        "home_team": {"id": 92},
        "away_team": {"id": 51},
        "status": "upcoming",
        "is_live": True,
        "minute": 67,
        "half": 2,
        "live_phase": "second_half",
        "protocol_url": "https://kffleague.kz/storage/protocol.pdf",
        "ticket_url": "https://ticketon.kz/event/1053",
        "is_free_entry": True,
        "stadium": {"id": 7},
    }

    from_list = parsers.match_from_center(game, season=2026)
    from_detail = parsers.match_from_detail({**game, "referee": "Ержан Ережепов"}, season=2026)

    assert (from_list.minute, from_list.half, from_list.live_phase) == (67, 2, "second_half")
    assert from_list.ticket_url == "https://ticketon.kz/event/1053"
    assert from_list.protocol_url == "https://kffleague.kz/storage/protocol.pdf"
    assert from_list.is_free_entry is True
    # Единственное расхождение между источниками — судья, всё остальное совпадает.
    assert dataclasses.replace(from_detail, referee="") == from_list
    assert from_detail.referee == "Ержан Ережепов"
