"""`GET /api/v1/fantasy/players/` — прайс-лист серии (§6.3).

Список публичный по §4.5: цены — часть правил, которые смотрят до регистрации. Позиция и
клуб приходят из строки цены, а не из справочника: серия замораживает оба (решение kickoff
этапа 2), и именно по ним сервер считает схему состава и лимит «три из одного клуба» —
покажи здесь справочник, и клиент дублировал бы валидацию по другим правилам (§11).
"""

from decimal import Decimal

import pytest
from django.test import Client

from apps.catalog.models import Player, Team
from apps.fantasy.models import FantasySeries, PlayerPrice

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
        pytest.param({"sort": "points"}, id="points_is_not_a_sort"),
        pytest.param({"sort": "-name"}, id="unknown_sort"),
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

    `sort=points` отклоняется намеренно: очки хранятся построчно на команду, и игрок,
    которого не держит никто, неотличим от игрока с нулём — сортировка врала бы ровно на
    тех, ради кого её открывают (решение kickoff этапа 4).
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
