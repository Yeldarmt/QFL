"""Эндпоинты справочной части §6.3.

Данные берутся из фикстур через `seed_mock`, поэтому тесты не касаются сети.
"""

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Player, Team
from apps.matches.models import Match
from apps.standings.models import StandingZone


@pytest.mark.django_db
def test_matches_list_filters_by_round(seeded_api: Client) -> None:
    response = seeded_api.get("/api/v1/matches/", {"round": 1})

    assert response.status_code == 200
    payload = response.json()
    assert payload["results"], "тур 1 есть в фикстурах"
    assert {match["round"] for match in payload["results"]} == {1}


@pytest.mark.django_db
def test_matches_list_is_cursor_paginated(seeded_api: Client) -> None:
    """Курсорная пагинация §6.3. Дефолтная сортировка DRF по `created` роняла список:
    в моделях поле называется `created_at`."""
    response = seeded_api.get("/api/v1/matches/")

    payload = response.json()
    assert response.status_code == 200
    assert "next" in payload and "results" in payload


@pytest.mark.django_db
def test_match_detail_has_timeline_and_lineups(seeded_api: Client) -> None:
    """Экран матча §2.1: события, составы, стадион, посещаемость."""
    match = Match.objects.filter(status=Match.Status.FINISHED).first()
    assert match is not None

    payload = seeded_api.get(f"/api/v1/matches/{match.pk}/").json()

    assert payload["events"], "таймлайн событий пуст"
    assert payload["lineups"], "составы не отданы"
    assert "attendance" in payload
    assert "protocol_url" in payload


@pytest.mark.django_db
def test_match_detail_names_every_participant(seeded_api: Client) -> None:
    """Экран матча (§2.1) подписывает таймлайн и составы именами.

    События и заявки ссылаются на игрока идентификатором, поэтому матч отдаёт справочник
    участников. Без него клиенту пришлось бы дозапрашивать каждого игрока поимённо —
    порядка сорока запросов, ни один из которых не работает в офлайне (§3.4).
    """
    match = Match.objects.filter(status=Match.Status.FINISHED).first()
    assert match is not None

    payload = seeded_api.get(f"/api/v1/matches/{match.pk}/").json()

    named = {player["id"]: player for player in payload["players"]}
    mentioned = {slot["player"] for slot in payload["lineups"]}
    for event in payload["events"]:
        mentioned.update(
            event[field]
            for field in ("player", "assist_player", "related_player")
            if event[field] is not None
        )

    assert mentioned, "матч без единого упоминания игрока — проверять нечего"
    assert mentioned <= set(named), "матч упоминает игроков, которых сам же не называет"
    assert all(player["name"] for player in named.values())


@pytest.mark.django_db
def test_match_detail_names_event_player_absent_from_lineup(seeded_api: Client) -> None:
    """Справочник участников не сводится к заявке матча.

    `resolve_event_player` (`apps/ingest/mappers.py`) ищет игрока сначала по
    идентификатору источника во всём справочнике и только потом в заявке. «Игрок события
    всегда в заявке» — наблюдаемое совпадение (сверка тура 22 нарушений не нашла), а не
    гарантия, и матч, где оно не сработает, показал бы событие без имени.
    """
    from apps.matches.models import MatchEvent

    match = Match.objects.filter(status=Match.Status.FINISHED).first()
    assert match is not None
    outsider = Player.objects.create(
        first_name="Ушедший",
        last_name="Игрок",
        position=Player.Position.FORWARD,
        team=match.home_team,
    )
    assert not match.lineups.filter(player=outsider).exists()
    MatchEvent.objects.create(
        match=match,
        team=match.home_team,
        player=outsider,
        event_type=MatchEvent.EventType.GOAL,
        minute=90,
    )

    payload = seeded_api.get(f"/api/v1/matches/{match.pk}/").json()

    assert outsider.pk in {player["id"] for player in payload["players"]}


@pytest.mark.django_db
def test_unknown_field_type_is_null_not_empty_string(seeded_api: Client) -> None:
    """«Тип поля неизвестен» — это `null`, а не пустая строка.

    Источник сообщает тип не всегда (стадионы вне окна выдачи), а пустая строка в
    перечислении превращала контракт в объединение с искусственным `BlankEnum`.
    """
    from apps.catalog.models import Stadium

    stadium = Stadium.objects.exclude(field_type="").first()
    assert stadium is not None
    Stadium.objects.filter(pk=stadium.pk).update(field_type="")
    team = Team.objects.filter(stadium=stadium).first()
    assert team is not None

    payload = seeded_api.get(f"/api/v1/teams/{team.pk}/").json()

    assert payload["stadium"]["field_type"] is None


@pytest.mark.django_db
def test_status_is_returned_as_code_not_label(seeded_api: Client) -> None:
    """Клиент собирает подпись из ARB: русская подпись в казахском интерфейсе недопустима."""
    payload = seeded_api.get("/api/v1/matches/").json()

    statuses = {match["status"] for match in payload["results"]}
    assert statuses <= {
        "scheduled",
        "live",
        "halftime",
        "finished",
        "postponed",
        "technical_defeat",
    }
    assert not any("ё" in status or "З" in status for status in statuses)


@pytest.mark.django_db
def test_live_endpoint_returns_only_live_matches(seeded_api: Client) -> None:
    assert seeded_api.get("/api/v1/matches/live/").json() == []

    match = Match.objects.first()
    assert match is not None
    Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE)
    # Ответ кешируется на 10 секунд (§6.3), поэтому в тесте кеш сбрасываем явно:
    # иначе проверялся бы кеш, а не эндпоинт.
    cache.clear()

    live = seeded_api.get("/api/v1/matches/live/").json()
    assert [item["id"] for item in live] == [match.pk]


@pytest.mark.django_db
def test_live_cache_does_not_mix_languages(seeded_api: Client) -> None:
    """Кеш на 10 секунд не должен отдавать казахскому клиенту русские названия.

    Ответ содержит локализованное `name`, поэтому кеш обязан различать `Accept-Language`.
    """
    match = Match.objects.first()
    assert match is not None
    Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE)
    cache.clear()

    ru = seeded_api.get("/api/v1/matches/live/", headers={"accept-language": "ru"}).json()
    kk = seeded_api.get("/api/v1/matches/live/", headers={"accept-language": "kk"}).json()

    assert ru[0]["home_team"]["name"] == ru[0]["home_team"]["name_ru"]
    assert kk[0]["home_team"]["name"] == kk[0]["home_team"]["name_kk"]


@pytest.mark.django_db
def test_rounds_endpoint_marks_current_round(seeded_api: Client) -> None:
    """§2.1: список туров, по умолчанию текущий."""
    rounds = seeded_api.get("/api/v1/matches/rounds/").json()

    assert rounds, "туры не отданы"
    current = [row for row in rounds if row["is_current"]]
    assert len(current) == 1, "текущим должен быть ровно один тур"
    # В фикстурах туры 1 и 2 сыграны, тур 23 предстоит — он и текущий.
    assert current[0]["round"] == 23


@pytest.mark.django_db
def test_standings_return_all_sixteen_without_pagination(seeded_api: Client) -> None:
    payload = seeded_api.get("/api/v1/standings/").json()

    assert isinstance(payload, list), "таблица отдаётся списком, без обёртки пагинации"
    assert len(payload) == 16
    assert payload[0]["position"] == 1
    assert "form" in payload[0] and "zone" in payload[0]


@pytest.mark.django_db
def test_teams_expose_three_languages(seeded_api: Client) -> None:
    """§3.1 и §3.4 вместе: язык переключается одним тапом, а данные лежат в офлайн-кеше."""
    payload = seeded_api.get("/api/v1/teams/").json()

    team = payload[0]
    assert team["name_kk"] and team["name_ru"] and team["name_en"]
    assert team["name"] == team["name_kk"], "по умолчанию язык казахский (§3.1)"


@pytest.mark.django_db
def test_localized_name_follows_accept_language(seeded_api: Client) -> None:
    for language, field in (("kk", "name_kk"), ("ru", "name_ru"), ("en", "name_en")):
        payload = seeded_api.get("/api/v1/teams/", headers={"accept-language": language}).json()
        assert payload[0]["name"] == payload[0][field], f"язык {language} не применился"


@pytest.mark.django_db
def test_team_squad_endpoint(seeded_api: Client) -> None:
    team = Team.objects.first()
    assert team is not None

    squad = seeded_api.get(f"/api/v1/teams/{team.pk}/squad/").json()

    assert squad, "состав пуст"
    assert {player["team"]["id"] for player in squad} == {team.pk}


@pytest.mark.django_db
def test_player_detail_includes_season_stats(seeded_api: Client) -> None:
    """§2.3: статистика сезона в карточке игрока. Наполняется агрегацией из событий."""
    call_command(
        "shell", "-c", "from apps.ingest.tasks import rebuild_player_stats; rebuild_player_stats()"
    )
    player_id = seeded_api.get("/api/v1/players/").json()["results"][0]["id"]

    payload = seeded_api.get(f"/api/v1/players/{player_id}/").json()

    assert "season_stats" in payload
    assert "is_legionnaire" in payload
    assert payload["name"], "имя игрока пустым быть не должно"


@pytest.mark.django_db
def test_player_season_stats_come_newest_first(seeded_api: Client) -> None:
    """Свежий сезон первым: порядок задаёт выборка, а не порядок вставки строк.

    Раньше сортировку делала вьюха при ручной сборке ответа; после переноса статистики
    в сериализатор порядок обязан сохраниться — иначе карточка игрока откроется прошлым
    сезоном, и это не заметит ни один тест схемы.
    """
    from apps.catalog.models import Tournament
    from apps.standings.models import PlayerSeasonStats

    player = Player.objects.first()
    tournament = Tournament.objects.first()
    assert player is not None and tournament is not None
    for season in (2024, 2026, 2025):
        PlayerSeasonStats.objects.create(
            player=player, tournament=tournament, season=season, goals=season % 10
        )

    payload = seeded_api.get(f"/api/v1/players/{player.pk}/").json()

    assert [row["season"] for row in payload["season_stats"]] == [2026, 2025, 2024]


@pytest.mark.django_db
def test_config_exposes_zones_and_current_round(seeded_api: Client) -> None:
    """§2.2: зоны настраиваются на бэкенде. §7: минимальная версия клиента."""
    payload = seeded_api.get("/api/v1/config/").json()

    assert payload["languages"] == ["kk", "ru", "en"]
    assert payload["default_language"] == "kk"
    assert payload["timezone"] == "Asia/Almaty"
    assert payload["current_round"] == 23
    assert payload["min_app_version"]
    assert {zone["code"] for zone in payload["standing_zones"]} >= {"champion", "relegation"}


@pytest.mark.django_db
def test_config_exposes_store_urls_empty_until_the_app_is_published(seeded_api: Client) -> None:
    """Ключи есть всегда, значение пустое: клиент по пустоте прячет кнопку «Обновить».

    Проверяется именно НАЛИЧИЕ ключей при пустом значении, а не их содержимое: клиент читает
    поля безусловно, и пропажа ключа сломала бы разбор ответа, тогда как пустая строка — штатное
    состояние до публикации (§10).
    """
    payload = seeded_api.get("/api/v1/config/").json()

    assert payload["store_url_ios"] == ""
    assert payload["store_url_android"] == ""


@pytest.mark.django_db
def test_store_urls_change_without_a_client_release(
    settings: SettingsWrapper,
    seeded_api: Client,
) -> None:
    """Адреса приезжают настройкой деплоя — приложение ради них не пересобирается."""
    settings.QFL_STORE_URL_IOS = "https://apps.apple.com/app/id0000000000"
    settings.QFL_STORE_URL_ANDROID = "https://play.google.com/store/apps/details?id=kz.qfl.app"

    payload = seeded_api.get("/api/v1/config/").json()

    assert payload["store_url_ios"].startswith("https://apps.apple.com/")
    assert payload["store_url_android"].startswith("https://play.google.com/")


@pytest.mark.django_db
def test_zone_label_follows_language(seeded_api: Client) -> None:
    """Подпись зоны — не жёсткий русский: иначе она поедет в казахский интерфейс."""
    kk = seeded_api.get("/api/v1/config/", headers={"accept-language": "kk"}).json()
    ru = seeded_api.get("/api/v1/config/", headers={"accept-language": "ru"}).json()

    kk_zone = next(zone for zone in kk["standing_zones"] if zone["code"] == "relegation")
    ru_zone = next(zone for zone in ru["standing_zones"] if zone["code"] == "relegation")
    assert kk_zone["name"] != ru_zone["name"]
    assert kk_zone["name"] == kk_zone["name_kk"]


@pytest.mark.django_db
def test_config_zone_change_is_visible_without_restart(seeded_api: Client) -> None:
    """Критерий приёмки: администратор меняет зону — `/config/` отдаёт новое значение."""
    zone = StandingZone.objects.get(code="relegation", season=2026)
    zone.position_from = 14
    zone.save(update_fields=["position_from"])

    payload = seeded_api.get("/api/v1/config/").json()

    changed = next(item for item in payload["standing_zones"] if item["code"] == "relegation")
    assert changed["position_from"] == 14


@pytest.mark.django_db
def test_schema_is_served(seeded_api: Client) -> None:
    response = seeded_api.get(reverse("schema"))

    assert response.status_code == 200


@pytest.mark.django_db
def test_player_name_follows_language(seeded_api: Client) -> None:
    """Имя игрока должно учитывать язык запроса, а не только казахское поле.

    Раньше метод возвращал `name_kk or full_name`, игнорируя и `Accept-Language`,
    и `name_en` — тот же класс бага, что был у подписи зоны таблицы.
    """
    player = Player.objects.first()
    assert player is not None
    Player.objects.filter(pk=player.pk).update(name_kk="Сағадат", name_en="Sagadat")

    kk = seeded_api.get(f"/api/v1/players/{player.pk}/", headers={"accept-language": "kk"}).json()
    en = seeded_api.get(f"/api/v1/players/{player.pk}/", headers={"accept-language": "en"}).json()
    ru = seeded_api.get(f"/api/v1/players/{player.pk}/", headers={"accept-language": "ru"}).json()

    assert kk["name"] == "Сағадат"
    assert en["name"] == "Sagadat"
    assert ru["name"] == f"{player.first_name} {player.last_name}"


@pytest.mark.django_db
def test_country_name_follows_language(seeded_api: Client) -> None:
    """Гражданство показывается на языке интерфейса, а не так, как отдал источник.

    Источник присылает `country_name` смесью языков: «Казахстан», но «Ghana» и
    «Faroe Islands». В казахском интерфейсе это выглядит случайным набором, а §3.3
    делает легионерство фактором при выборе игрока — читаемость гражданства не косметика.
    """
    player = Player.objects.first()
    assert player is not None
    Player.objects.filter(pk=player.pk).update(country_code="GH", country_name="Ghana")

    def country_of(language: str) -> str:
        response = seeded_api.get(
            f"/api/v1/players/{player.pk}/", headers={"accept-language": language}
        )
        return str(response.json()["country_name"])

    assert country_of("kk") == "Гана"
    assert country_of("ru") == "Гана"
    assert country_of("en") == "Ghana"


@pytest.mark.django_db
def test_unknown_country_code_keeps_source_name(seeded_api: Client) -> None:
    """Незнакомый код отдаёт то, что прислал источник, а не пустую строку.

    Гражданство молча потерять нельзя: пустое поле в карточке читается как «данных нет»,
    хотя они есть — просто страна не нашлась в справочнике.
    """
    player = Player.objects.first()
    assert player is not None
    Player.objects.filter(pk=player.pk).update(country_code="QQ", country_name="Атлантида")

    response = seeded_api.get(f"/api/v1/players/{player.pk}/", headers={"accept-language": "kk"})

    assert response.json()["country_name"] == "Атлантида"


@pytest.mark.django_db
def test_config_exposes_tournament_name(seeded_api: Client) -> None:
    """Название лиги клиенту больше негде взять (§3.1)."""
    payload = seeded_api.get("/api/v1/config/", headers={"accept-language": "kk"}).json()

    tournament = payload["tournament"]
    assert tournament is not None
    assert tournament["name"] == tournament["name_kk"]
    assert tournament["slug"] == "premier-league"


@pytest.mark.django_db
def test_logo_url_is_hidden_when_flag_is_off(seeded_api: Client, settings: SettingsWrapper) -> None:
    """Флаг обязан УБИРАТЬ ссылку из ответа, а не советовать клиенту её не показывать.

    Иначе перед публикацией в сторах логотипы остались бы доступны любому, кто дёрнет
    API напрямую (§5.2).
    """
    Team.objects.update(logo_url="https://example.com/logo.webp")

    settings.QFL_CLUB_LOGOS_ENABLED = True
    assert seeded_api.get("/api/v1/teams/").json()[0]["logo_url"]

    settings.QFL_CLUB_LOGOS_ENABLED = False
    assert seeded_api.get("/api/v1/teams/").json()[0]["logo_url"] == ""
    assert seeded_api.get("/api/v1/config/").json()["club_logos_enabled"] is False


@pytest.mark.django_db
def test_player_photos_are_hidden_when_flag_is_off(
    seeded_api: Client, settings: SettingsWrapper
) -> None:
    """У фото тот же инвариант, что у логотипов: флаг убирает ссылку, а не прячет её.

    Рубильник отдельный от логотипов намеренно: права на портрет человека и на эмблему
    клуба разные, и гасить их может понадобиться порознь (§5.2, §12).
    """
    Player.objects.update(
        photo_url_avatar="https://example.com/avatar.png",
        photo_url_large="https://example.com/large.png",
    )

    settings.QFL_PLAYER_PHOTOS_ENABLED = True
    shown = seeded_api.get("/api/v1/players/").json()["results"][0]
    assert shown["photo_url_avatar"] and shown["photo_url_large"]

    settings.QFL_PLAYER_PHOTOS_ENABLED = False
    hidden = seeded_api.get("/api/v1/players/").json()["results"][0]
    assert (hidden["photo_url_avatar"], hidden["photo_url_large"]) == ("", "")
    assert seeded_api.get("/api/v1/config/").json()["player_photos_enabled"] is False


@pytest.mark.django_db
def test_kit_image_flag_empties_the_link_instead_of_hiding_it(
    seeded_api: Client, settings: SettingsWrapper
) -> None:
    """Картинка формы гасится третьим рубильником, отдельным от логотипов и фото.

    Права на рендер формы со спонсорами отличаются и от эмблемы клуба, и от портрета
    игрока (§5.2, §12), поэтому флаг свой; убирает он именно ссылку, а не показ на клиенте —
    иначе рендеры остались бы доступны любому, кто дёрнет API напрямую.
    """
    Team.objects.update(kit_image_url="https://example.com/kit.png")

    settings.QFL_CLUB_KIT_IMAGES_ENABLED = True
    shown = seeded_api.get("/api/v1/teams/").json()[0]
    assert shown["kit_image_url"]

    settings.QFL_CLUB_KIT_IMAGES_ENABLED = False
    hidden = seeded_api.get("/api/v1/teams/").json()[0]
    assert hidden["kit_image_url"] == ""
    assert seeded_api.get("/api/v1/config/").json()["club_kit_images_enabled"] is False


@pytest.mark.django_db
def test_club_without_kit_image_still_gets_its_colors(seeded_api: Client) -> None:
    """Картинки может не быть, а цвета формы обещаны непустыми всегда.

    Заливка цветом — не запасной путь, а основа карточки состава: новый клуб, выключенный
    рубильник и неразложенный стенд дают пустую ссылку, и во всех трёх случаях карточка
    обязана остаться собой (`catalog/kits.py`, решения kickoff этапа 2 недели 10).
    """
    Team.objects.update(kit_image_url="")

    payload = seeded_api.get("/api/v1/teams/").json()[0]

    assert payload["kit_image_url"] == ""
    assert payload["kit_primary_color"] and payload["kit_secondary_color"]
    assert seeded_api.get("/api/v1/config/").json()["club_kit_images_enabled"] is True


@pytest.mark.django_db
def test_player_without_photo_differs_from_photos_turned_off(seeded_api: Client) -> None:
    """«Источник не дал фото» и «фото выключены» — разные события, различимые по /config/.

    Оба дают пустое поле, и без флага в конфиге клиент не смог бы отличить игрока без
    снимка от выключенного показа — а показывать он должен в обоих случаях силуэт, но
    сообщать о разном (замер недели 9: фото нет у 6 % игроков).
    """
    Player.objects.update(photo_url_avatar="", photo_url_large="")

    payload = seeded_api.get("/api/v1/players/").json()["results"][0]
    assert (payload["photo_url_avatar"], payload["photo_url_large"]) == ("", "")
    assert seeded_api.get("/api/v1/config/").json()["player_photos_enabled"] is True


@pytest.mark.django_db
def test_teams_sorted_by_requested_language(seeded_api: Client) -> None:
    """Список на казахском, отсортированный по чужому алфавиту, выглядит случайным.

    Порядок пришпилен явной ICU-коллацией (`catalog/0003`), а не локалью базы: без неё
    сортировка отличалась в CI и локально, а казахские Қ, Ө, Ұ уезжали в конец алфавита.
    Сравнивать с `sorted()` Python нельзя — он упорядочивает по код-поинтам и казахского
    алфавита тоже не знает, из-за чего `Ақтөбе` оказывался бы после `Атырау`.
    """
    kk_names = [
        team["name_kk"]
        for team in seeded_api.get("/api/v1/teams/", headers={"accept-language": "kk"}).json()
    ]

    assert kk_names == [
        "Ақтөбе",
        "Алтай Өскемен",
        "Астана",
        "Атырау",
        "Елімай",
        "Ертіс",
        "Жеңіс",
        "Жетісу",
        "Каспий",
        "Қайрат",
        "Қайсар",
        "Қызылжар",
        "Оқжетпес",
        "Ордабасы",
        "Тобыл",
        "Ұлытау",
    ]
    # Ровно те два места, где казахский алфавит расходится с порядком код-поинтов:
    # «қ» стоит сразу после «к», а не в конце, поэтому Ақтөбе — первый, а Каспий идёт
    # перед Қайратом.
    assert kk_names.index("Ақтөбе") < kk_names.index("Алтай Өскемен")
    assert kk_names.index("Каспий") < kk_names.index("Қайрат")
    assert kk_names != sorted(kk_names), "порядок код-поинтов — не казахский алфавит"

    ru_names = [
        team["name_ru"]
        for team in seeded_api.get("/api/v1/teams/", headers={"accept-language": "ru"}).json()
    ]
    assert ru_names == sorted(ru_names)


@pytest.mark.django_db
def test_standings_season_follows_match_calendar(seeded_api: Client) -> None:
    """Сезон таблицы определяется по календарю матчей, а не по самой таблице.

    Задачи ingest идут независимо, и на границе сезона таблица иначе показала бы прошлый.
    """
    from apps.matches import services

    assert services.current_season() == 2026
    payload = seeded_api.get("/api/v1/standings/").json()
    assert {row["season"] for row in payload} == {2026}


@pytest.mark.django_db
def test_current_round_survives_rescheduled_match(seeded_api: Client) -> None:
    """Доигровка старого тура не должна тянуть календарь назад.

    В сезоне-2026 четыре матча туров 6, 14, 18 и 21 доигрываются осенью. Прежнее правило
    «первый тур с несыгранными матчами» застревало на них: живая проверка показала
    текущим тур 1 вместо двадцать пятого, потому что один матч тура 1 играется сегодня.
    """
    from django.utils import timezone

    from apps.matches import services

    early = Match.objects.filter(round=1).first()
    assert early is not None
    Match.objects.filter(pk=early.pk).update(status=Match.Status.LIVE, kickoff_at=timezone.now())

    payload = seeded_api.get("/api/v1/config/").json()

    assert payload["current_round"] == services.current_round(2026)
    assert payload["current_round"] != 1, "перенесённый матч не должен делать тур 1 текущим"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "query"),
    [
        ("/api/v1/matches/", "season=abc"),
        ("/api/v1/matches/", "team=abc"),
        ("/api/v1/matches/", "round=abc"),
        ("/api/v1/matches/", "status=%00"),
        ("/api/v1/matches/rounds/", "season=abc"),
        ("/api/v1/standings/", "season=abc"),
    ],
)
def test_bad_query_parameter_is_client_error_not_server_error(
    seeded_api: Client, path: str, query: str
) -> None:
    """Находка security-review W2: нечисловой параметр давал пять разных 500.

    Разбор `?season=` был скопирован в три вьюхи, и `int("abc")` в каждой ронял запрос.
    Ошибка ввода — это 400 с внятным сообщением, а не наша авария.
    """
    response = seeded_api.get(f"{path}?{query}")

    assert response.status_code == 400, response.content
    assert response.json()  # сообщение, а не пустое тело


@pytest.mark.django_db
def test_matches_list_defaults_to_current_season(seeded_api: Client) -> None:
    """Схема обещает «сезон по умолчанию — текущий», код обязан это делать.

    OpenAPI — источник правды контракта (CLAUDE.md), а список отдавал все сезоны:
    сгенерированный из схемы клиент получил бы не то, что описано (dedup-pass W2).
    """
    old = Match.objects.order_by("kickoff_at").first()
    assert old is not None
    Match.objects.filter(pk=old.pk).update(season=2019)

    ids = [row["id"] for row in seeded_api.get("/api/v1/matches/").json()["results"]]

    assert old.pk not in ids
    assert old.pk in [
        row["id"] for row in seeded_api.get("/api/v1/matches/?season=2019").json()["results"]
    ]


@pytest.mark.django_db
def test_live_endpoint_and_ingest_share_one_definition_of_live(seeded_api: Client) -> None:
    """«Матч идёт» определён один раз (`Match.LIVE_STATUSES`).

    Определений было три — свойство модели, вьюха и выборка `sync_live_matches`. Новая
    live-фаза у источника дала бы `is_live: true` в API при матче, который синхронизация
    не забирает: счёт замёрз бы молча (dedup-pass W2).
    """
    from apps.ingest import tasks
    from apps.matches import services

    for status in Match.LIVE_STATUSES:
        Match.objects.update(status=Match.Status.SCHEDULED)
        target = Match.objects.order_by("kickoff_at").first()
        assert target is not None
        Match.objects.filter(pk=target.pk).update(status=status)

        from_api = {row["id"] for row in seeded_api.get("/api/v1/matches/live/").json()}
        from_service = {match.pk for match in services.live_matches()}
        from_ingest = {match.pk for match in tasks._live_matches()}

        assert from_api == from_service == from_ingest == {target.pk}
        target.refresh_from_db()
        assert target.is_live, "свойство модели должно согласовываться с выборкой"
