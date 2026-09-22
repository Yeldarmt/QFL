"""`GET /api/v1/fantasy/players/` — прайс-лист серии (§6.3).

Список публичный по §4.5: цены — часть правил, которые смотрят до регистрации. Позиция и
клуб приходят из строки цены, а не из справочника: серия замораживает оба (решение kickoff
этапа 2), и именно по ним сервер считает схему состава и лимит «три из одного клуба» —
покажи здесь справочник, и клиент дублировал бы валидацию по другим правилам (§11).
"""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client

from apps.catalog.models import Player, PlayerAvailability, Team
from apps.fantasy.availability import Origin
from apps.fantasy.models import FantasyRound, FantasySeries, PlayerPrice, PlayerRoundPoints
from apps.fantasy.ownership import SeriesOwnership
from apps.providers.capabilities import ALL_CAPABILITIES
from apps.standings.models import PlayerSeasonStats

PATH = "/api/v1/fantasy/players/"


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.mark.django_db
def test_price_list_is_public_and_carries_the_frozen_position(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Токен не нужен, а позиция в ответе — замороженная серией, не справочная."""
    forward = series_roster[Player.Position.FORWARD][0]
    Player.objects.filter(pk=forward.pk).update(position=Player.Position.GOALKEEPER)

    response = api.get(PATH)

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 22
    row = next(item for item in rows if item["player"]["id"] == forward.pk)
    assert row["position"] == Player.Position.FORWARD
    assert row["player"]["position"] == Player.Position.GOALKEEPER


@pytest.mark.django_db
def test_price_list_is_filtered_by_position_club_and_price(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Три фильтра §6.3 читаются вместе, а не по очереди."""
    keeper = series_roster[Player.Position.GOALKEEPER][0]
    PlayerPrice.objects.filter(player=keeper).update(price=Decimal("9.0"))

    by_position = api.get(PATH, {"position": Player.Position.GOALKEEPER}).json()
    assert {row["player"]["id"] for row in by_position} == {
        player.pk for player in series_roster[Player.Position.GOALKEEPER]
    }

    by_club = api.get(PATH, {"team": str(keeper.team_id)}).json()
    assert [row["player"]["id"] for row in by_club] == [keeper.pk]

    affordable = api.get(PATH, {"max_price": "5.0"}).json()
    assert keeper.pk not in {row["player"]["id"] for row in affordable}
    assert len(affordable) == 21


@pytest.mark.django_db
def test_price_list_is_sorted_by_price_in_both_directions(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Умолчание — от дорогих: экран открывают, чтобы увидеть, кто сколько стоит."""
    cheap = series_roster[Player.Position.FORWARD][0]
    PlayerPrice.objects.filter(player=cheap).update(price=Decimal("1.0"))

    default = api.get(PATH).json()
    ascending = api.get(PATH, {"sort": "price"}).json()

    assert default[-1]["player"]["id"] == cheap.pk
    assert ascending[0]["player"]["id"] == cheap.pk


@pytest.mark.django_db
def test_price_list_is_sorted_by_surname_with_the_language_collation(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """`sort=name` — по фамилии: `name_kk` пуст у большинства (docs/data-audit.md §6).

    Коллация берётся по языку запроса, иначе Қ, Ө, Ұ уезжают в конец алфавита (миграция
    `catalog/0003`) — и казахский список выглядел бы отсортированным случайно.
    """
    first, last = series_roster[Player.Position.DEFENDER][:2]
    Player.objects.filter(pk=first.pk).update(last_name="Әбдіров")
    Player.objects.filter(pk=last.pk).update(last_name="Яковлев")

    ordered = api.get(PATH, {"sort": "name"}, headers={"Accept-Language": "kk"}).json()
    surnames = [row["player"]["id"] for row in ordered]

    assert surnames[0] == first.pk
    assert surnames[-1] == last.pk


@pytest.mark.django_db
@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"sort": "-name"}, id="unknown_sort"),
        pytest.param({"sort": "form_average"}, id="sort_is_a_field_not_an_order"),
        pytest.param({"max_price": "дорого"}, id="price_is_not_a_number"),
        pytest.param({"max_price": "NaN"}, id="price_is_not_finite"),
        pytest.param({"team": "abc"}, id="club_is_not_a_number"),
        pytest.param({"position": "COACH"}, id="unknown_position"),
    ],
)
def test_bad_parameters_are_the_clients_error(
    api: Client, active_series: FantasySeries, params: dict[str, str]
) -> None:
    """Кривой параметр — 400 с кодом, а не 500.

    `sort=form_average` — имя ПОЛЯ, а не порядка: перечисление порядков закрытое, и
    отклонять надо именно правдоподобное чужое имя, а не набор букв.
    """
    response = api.get(PATH, params)

    assert response.status_code == 400, response.content
    assert response.json()["code"] == "invalid_parameter"


@pytest.mark.django_db
def test_price_list_without_an_active_series_is_not_found(
    api: Client, series: FantasySeries
) -> None:
    """Серия в черновике — покупать ещё нечего; код тот же, что у витрины."""
    response = api.get(PATH)

    assert response.status_code == 404
    assert response.json()["code"] == "series_not_started"


@pytest.mark.django_db
def test_price_list_shows_the_frozen_club(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Клуб в ответе — снимок серии, а не текущий клуб игрока.

    Иначе переход игрока посреди серии менял бы то, по чему клиент считает лимит «три из
    одного», — и состав, законный при выставлении, выглядел бы нарушением (решение kickoff
    этапа 2).
    """
    player = series_roster[Player.Position.MIDFIELDER][0]
    frozen_club_id = player.team_id
    other = Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol", city="Костанай")
    Player.objects.filter(pk=player.pk).update(team=other)

    rows = api.get(PATH, {"position": Player.Position.MIDFIELDER}).json()

    row = next(item for item in rows if item["player"]["id"] == player.pk)
    assert row["club"]["id"] == frozen_club_id


@pytest.mark.django_db
def test_row_carries_the_statistics_the_pick_is_made_on(
    api: Client,
    active_series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Критерий этапа 5: цена, позиция, клуб, статистика, очки, форма, владение и статус.

    Всё одним ответом, без дозапроса на игрока, и проверяется вместе, а не по полю: строка
    собирается из пяти источников, и отвалившийся молча виден только на полной сборке.
    """
    striker = series_roster[Player.Position.FORWARD][0]
    PlayerSeasonStats.objects.create(
        player=striker,
        tournament=active_series.tournament,
        season=active_series.season,
        goals=7,
        appearances=12,
    )
    PlayerRoundPoints.objects.create(round=fantasy_round, player=striker, points=9)
    PlayerAvailability.objects.create(
        player=striker, manual_status=PlayerAvailability.Status.INJURED, manual_note="Соғылу"
    )
    # Доля публикуется только с порога собравшихся команд — иначе она раскрывала бы их
    # составы вместо подсказки; здесь проверяется полная строка, поэтому лига добрана.
    for _ in range(SeriesOwnership.MIN_TEAMS):
        fantasy_team_factory(fantasy_round, (striker,))

    rows = api.get(PATH).json()

    row = next(item for item in rows if item["player"]["id"] == striker.pk)
    assert row["price"] == "5.0"
    assert row["position"] == Player.Position.FORWARD
    assert row["club"]["id"] == striker.team_id
    assert row["season_stats"]["goals"] == 7
    assert row["points"] == 9
    assert row["form"] == [9]
    assert row["form_average"] == 9.0
    assert row["ownership"] == 100.0
    # Заметки в ответе нет намеренно: прайс-лист открыт анонимному клиенту, а `manual_note` —
    # свободный текст о здоровье названного человека. Отметка заведена с заметкой ровно затем,
    # чтобы её отсутствие здесь проверялось, а не подразумевалось.
    assert row["availability"] == {
        "status": PlayerAvailability.Status.INJURED,
        "origin": Origin.MANUAL,
        "source_status": "",
    }


@pytest.mark.django_db
def test_row_of_a_player_nobody_measured_is_empty_rather_than_zeroed(
    api: Client,
    active_series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Новичок без статистики, очков и отметок приходит пустым, а не обнулённым.

    Нули сказали бы о нём то, чего никто не измерял: «сыграл сезон и ничего не сделал» и
    «здоров». Пустая `availability` читается по `injuries_supported` серии, которая при
    источнике КФФ равна `false` — то есть «мы не знаем», а не «травм нет».
    """
    newcomer = series_roster[Player.Position.MIDFIELDER][0]

    row = next(item for item in api.get(PATH).json() if item["player"]["id"] == newcomer.pk)

    assert row["season_stats"] is None
    assert row["points"] is None
    assert row["form"] == []
    assert row["form_average"] is None
    assert row["availability"] is None
    assert api.get("/api/v1/fantasy/series/current/").json()["injuries_supported"] is False


@pytest.mark.django_db
def test_new_sorts_reach_the_service_and_stay_stable_on_ties(
    api: Client,
    active_series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Порядки по очкам, форме и владению доезжают до витрины, а равные значения не дрожат.

    Устойчивость проверяется на всём хвосте: у 20 игроков из 22 нет ни очков, ни владения, и
    именно они разъехались бы между двумя одинаковыми запросами.
    """
    leader, second = series_roster[Player.Position.FORWARD][:2]
    PlayerRoundPoints.objects.create(round=fantasy_round, player=leader, points=11)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=second, points=4)
    for _ in range(SeriesOwnership.MIN_TEAMS):
        fantasy_team_factory(fantasy_round, (second,))

    by_points = [row["player"]["id"] for row in api.get(PATH, {"sort": "-points"}).json()]
    by_form = [row["player"]["id"] for row in api.get(PATH, {"sort": "-form"}).json()]
    by_ownership = [row["player"]["id"] for row in api.get(PATH, {"sort": "-ownership"}).json()]

    assert by_points[:2] == [leader.pk, second.pk]
    assert by_form[:2] == [leader.pk, second.pk]
    assert by_ownership[0] == second.pk
    assert by_points == [row["player"]["id"] for row in api.get(PATH, {"sort": "-points"}).json()]


@pytest.mark.django_db
def test_the_price_list_does_not_cost_a_query_per_row(
    api: Client,
    active_series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
    django_assert_max_num_queries: Any,
) -> None:
    """Цена ответа не растёт по числу строк — главный риск этапа.

    Прайс-лист отдаётся целиком без пагинации, и к цене добавились пять источников сразу.
    Проверяется на двух размерах: 11 запросов и на ОДНОЙ строке, и на всех 22 — это и есть
    «пачкой, а не на игрока». Порог поставлен ровно на замеренное число, без запаса: запас
    здесь и есть то самое, что тест обязан ловить.
    """
    everyone = [player for line in series_roster.values() for player in line]
    PlayerRoundPoints.objects.create(round=fantasy_round, player=everyone[0], points=5)
    fantasy_team_factory(fantasy_round, tuple(everyone[:11]))

    with django_assert_max_num_queries(11):
        api.get(PATH, {"team": str(everyone[0].team_id)})

    with django_assert_max_num_queries(11):
        api.get(PATH, {"sort": "-form"})


@pytest.mark.django_db
def test_series_says_whether_the_source_supplies_injuries_at_all(
    api: Client, active_series: FantasySeries, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Флаг живёт в серии: пустая готовность в прайс-листе читается только вместе с ним.

    При `false` пустой статус означает «мы не знаем», при `true` — «сведений о травме нет».
    Конверт вокруг голого массива прайс-листа стоил бы `/api/v2` ради одного булева, поэтому
    флаг здесь (решение kickoff этапа 5).
    """
    assert api.get("/api/v1/fantasy/series/current/").json()["injuries_supported"] is False

    class _Stub:
        capabilities = replace(ALL_CAPABILITIES, has_injuries=True)

    monkeypatch.setattr("apps.fantasy.availability.get_provider", lambda: _Stub())

    assert api.get("/api/v1/fantasy/series/current/").json()["injuries_supported"] is True


@pytest.mark.django_db
def test_form_carries_the_rounds_it_was_measured_on(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Номера туров формы едут в той же строке, что и сами очки, и совпадают по индексу.

    Клиент подписывает столбик спарклайна туром по индексу; разъедься два списка — очки
    оказались бы подписаны чужим туром, и заметить это было бы нечем.
    """
    played = FantasyRound.objects.create(
        series=active_series, round=23, deadline_at=_deadline(1), status=FantasyRound.Status.FINAL
    )
    later = FantasyRound.objects.create(
        series=active_series, round=24, deadline_at=_deadline(8), status=FantasyRound.Status.FINAL
    )
    striker = series_roster["FWD"][0]
    PlayerRoundPoints.objects.create(round=played, player=striker, points=9)
    PlayerRoundPoints.objects.create(round=later, player=striker, points=2)

    row = _row_of(api, striker)

    assert row["form"] == [9, 2]
    assert row["form_round_numbers"] == [23, 24]


@pytest.mark.django_db
def test_form_and_its_rounds_move_together_when_a_round_is_scored(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Досчитали тур — сдвинулись ОБА списка, и сдвинулись в одном ответе.

    Это и есть причина, по которой номера живут в строке, а не в серии (pro-review этапа 1):
    серию и прайс-лист клиент кеширует порознь (`price_list_repository.dart`), и лежи номера
    отдельно — свежие очки склеились бы со старыми номерами молча. Глубина окна здесь
    урезана до двух туров, чтобы сдвиг был виден: с пятью по умолчанию третий тур просто
    добавился бы в хвост.
    """
    active_series.form_rounds = 2
    active_series.save(update_fields=["form_rounds"])
    striker = series_roster["FWD"][0]
    numbers = []
    for index, number in enumerate((23, 24, 25), start=1):
        fantasy_round = FantasyRound.objects.create(
            series=active_series,
            round=number,
            deadline_at=_deadline(index * 7),
            status=FantasyRound.Status.FINAL,
        )
        PlayerRoundPoints.objects.create(round=fantasy_round, player=striker, points=number)
        row = _row_of(api, striker)
        numbers.append((row["form"], row["form_round_numbers"]))

    assert numbers[0] == ([23], [23])
    assert numbers[1] == ([23, 24], [23, 24])
    # Окно уехало: тур 23 выпал из обеих половин разом, а не из одной.
    assert numbers[2] == ([24, 25], [24, 25])


def _deadline(days: int) -> datetime:
    return datetime(2026, 8, 29, 12, tzinfo=UTC) + timedelta(days=days)


def _row_of(api: Client, player: Player) -> dict[str, Any]:
    return next(row for row in api.get(PATH).json() if row["player"]["id"] == player.pk)
