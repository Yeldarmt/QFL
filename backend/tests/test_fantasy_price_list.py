"""Критерий приёмки этапа 5 недели 8: строка прайс-листа шире пяти полей.

Здесь проверяется СБОРКА строки и её порядок, а не эндпоинт: сведение пяти источников в
одну строку и правила пустоты — свойство сервиса, и падать оно должно с именем сервиса, а не
с именем пути. Контракт и бюджет запросов витрины — в `test_fantasy_players_api.py`.

Главное свойство, которое эти тесты стерегут: **пустое поле и ноль значат разное.** Ноль в
очках — «сыграл и ничего не заработал», пусто — «не выходил на поле»; подмени одно другим, и
витрина соврёт ровно про тех игроков, ради сравнения которых её открывают.
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from apps.catalog.models import Player, PlayerAvailability
from apps.fantasy import price_list
from apps.fantasy.availability import Origin
from apps.fantasy.models import FantasyRound, FantasySeries, PlayerPrice, PlayerRoundPoints
from apps.fantasy.ownership import SeriesOwnership
from apps.standings.models import PlayerSeasonStats

pytestmark = pytest.mark.django_db


@pytest.fixture
def next_round(series: FantasySeries) -> FantasyRound:
    """Второй тур серии: одного тура мало — форма и сумма за серию на нём неразличимы."""
    return FantasyRound.objects.create(
        series=series, round=24, deadline_at=datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    )


def _players(series_roster: dict[str, list[Player]], count: int) -> list[Player]:
    return [player for line in series_roster.values() for player in line][:count]


def _prices(series: FantasySeries, players: list[Player]) -> list[PlayerPrice]:
    return list(PlayerPrice.objects.filter(series=series, player__in=players).order_by("pk"))


def _rows_by_player(rows: list[price_list.PriceRow]) -> dict[int, price_list.PriceRow]:
    return {row.entry.player_id: row for row in rows}


def test_row_carries_everything_the_pick_is_made_on(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Строка сводит пять источников: цену серии, статистику сезона, очки, форму и владение.

    Проверяется вместе, а не по одному: смысл этапа в том, что игрока сравнивают ОДНОЙ
    строкой, и источник, отвалившийся молча, виден только на полной сборке.
    """
    striker = _players(series_roster, 1)[0]
    PlayerSeasonStats.objects.create(
        player=striker, tournament=series.tournament, season=series.season, goals=7, appearances=12
    )
    PlayerRoundPoints.objects.create(round=fantasy_round, player=striker, points=9)
    PlayerRoundPoints.objects.create(round=next_round, player=striker, points=3)
    # Команд ровно столько, сколько нужно для публикации доли: ниже порога она не отдаётся,
    # и строка выглядела бы недособранной там, где проверяется её полнота.
    for _ in range(SeriesOwnership.MIN_TEAMS):
        fantasy_team_factory(fantasy_round, (striker,))

    row = _rows_by_player(price_list.rows(series, _prices(series, [striker])))[striker.pk]

    assert row.entry.price == Decimal("5.0")
    assert row.entry.position == striker.position
    assert row.entry.club_id == striker.team_id
    assert row.season_stats is not None
    assert row.season_stats.goals == 7
    assert row.points == 12
    assert row.form == [9, 3]
    assert row.form_average == 6.0
    assert row.ownership == 100.0


def test_player_without_season_statistics_gets_empty_fields_rather_than_zeros(
    series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Пусто, а не нули: ноль утверждал бы сыгранный сезон, в котором игрок ничего не сделал.

    Тот же смысл у пустых очков и формы — новичок, не выходивший на поле, не «худший
    бомбардир лиги», о нём просто нечего сказать.
    """
    newcomer = _players(series_roster, 1)[0]

    row = _rows_by_player(price_list.rows(series, _prices(series, [newcomer])))[newcomer.pk]

    assert row.season_stats is None
    assert row.points is None
    assert row.form == []
    assert row.form_average is None


def test_points_are_summed_over_the_whole_series(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Очки в строке — сумма за серию, а не за последний тур (решение kickoff этапа 5).

    Пропустивший последний тур бомбардир по очкам тура выглядел бы пустым, хотя именно он и
    заработал больше всех.
    """
    scorer, steady = _players(series_roster, 2)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=scorer, points=14)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=steady, points=4)
    PlayerRoundPoints.objects.create(round=next_round, player=steady, points=4)

    rows = _rows_by_player(price_list.rows(series, _prices(series, [scorer, steady])))

    assert rows[scorer.pk].points == 14
    assert rows[steady.pk].points == 8


def test_form_average_counts_only_the_rounds_the_player_played(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Пропущенный тур не считается нулём — иначе травма топила бы форму до её снятия.

    Спарклайн при этом пропуск показывает (`None` в позиции тура): витрине он нужен, среднему
    — нет. Ноль в спарклайне означал бы сыгранный тур без начислений, и это другое.
    """
    injured, played_both = _players(series_roster, 2)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=injured, points=8)
    # Второй тур попадает в окно формы только потому, что очки в нём есть хоть у кого-то
    # (`players.form_rounds`): не сыгранный никем тур не должен занимать место в спарклайне и
    # выглядеть провалом игрока.
    PlayerRoundPoints.objects.create(round=next_round, player=played_both, points=2)

    row = _rows_by_player(price_list.rows(series, _prices(series, [injured])))[injured.pk]

    assert row.form == [8, None]
    assert row.form_average == 8.0


def test_ties_keep_a_stable_order_in_every_sort(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Равные значения не должны переставляться между запросами — иначе список «дрожит».

    Проверяется на ТРЁХ игроках с одинаковыми очками: пара совпала бы и случайно, тройка на
    неустойчивой сортировке разъезжается.
    """
    tied = _players(series_roster, 3)
    for player in tied:
        PlayerRoundPoints.objects.create(round=fantasy_round, player=player, points=5)
    prices = _prices(series, tied)

    ascending = price_list.rows(series, prices, sort="points")
    descending = price_list.rows(series, prices, sort="-points")
    reversed_input = price_list.rows(series, list(reversed(prices)), sort="points")

    by_pk = sorted(price.pk for price in prices)
    assert [row.entry.pk for row in ascending] == by_pk
    assert [row.entry.pk for row in descending] == by_pk
    assert [row.entry.pk for row in reversed_input] == by_pk


def test_sorts_order_by_points_form_and_ownership(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Три порядка, которых в SQL нет, считает сервис — и считает по разным числам.

    Один игрок обязан выигрывать по очкам и проигрывать по форме: сортируй форму суммой, а не
    средним, и разница между порядками исчезла бы, а тест этого не заметил бы.
    """
    grinder, spark = _players(series_roster, 2)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=grinder, points=6)
    PlayerRoundPoints.objects.create(round=next_round, player=grinder, points=6)
    PlayerRoundPoints.objects.create(round=next_round, player=spark, points=10)
    for _ in range(SeriesOwnership.MIN_TEAMS):
        fantasy_team_factory(fantasy_round, (spark,))
    prices = _prices(series, [grinder, spark])

    by_points = price_list.rows(series, prices, sort="-points")
    by_form = price_list.rows(series, prices, sort="-form")
    by_ownership = price_list.rows(series, prices, sort="-ownership")

    assert [row.entry.player_id for row in by_points] == [grinder.pk, spark.pk]
    assert [row.entry.player_id for row in by_form] == [spark.pk, grinder.pk]
    assert [row.entry.player_id for row in by_ownership] == [spark.pk, grinder.pk]


def test_rows_without_the_sorted_value_go_last_in_both_directions(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Пустое поле — не «худшее» значение, а отсутствие сведений, и в хвосте оно в обе стороны.

    По возрастанию не выходивший на поле иначе встал бы ВПЕРЕДИ тех, кто играл и заработал
    меньше всех, — то есть витрина предложила бы его первым.
    """
    played, never = _players(series_roster, 2)
    PlayerRoundPoints.objects.create(round=fantasy_round, player=played, points=1)
    prices = _prices(series, [played, never])

    ascending = price_list.rows(series, prices, sort="points")
    descending = price_list.rows(series, prices, sort="-points")

    assert [row.entry.player_id for row in ascending] == [played.pk, never.pk]
    assert [row.entry.player_id for row in descending] == [played.pk, never.pk]


def test_availability_is_taken_for_the_round_the_squad_is_assembled_for(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Статус едет в строке вместе с тем, на чём он стоит: ручная отметка подписана `manual`."""
    injured, fit = _players(series_roster, 2)
    PlayerAvailability.objects.create(
        player=injured,
        manual_status=PlayerAvailability.Status.INJURED,
        manual_note="Соғылу",
    )

    rows = _rows_by_player(price_list.rows(series, _prices(series, [injured, fit])))

    status = rows[injured.pk].availability
    assert status is not None
    assert status.status == PlayerAvailability.Status.INJURED
    assert status.origin == Origin.MANUAL
    assert rows[fit.pk].availability is None


def test_no_open_round_leaves_the_status_empty_but_keeps_the_series_points(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
) -> None:
    """Серия доиграна: готовность утверждать не о чем, а сумма очков от тура не зависит.

    Дисквалификация выводится из календаря КОНКРЕТНОГО тура, и без открытого тура вопрос
    «пропускает ли игрок» не имеет адресата (решение kickoff этапа 5).
    """
    player = _players(series_roster, 1)[0]
    PlayerRoundPoints.objects.create(round=fantasy_round, player=player, points=7)
    PlayerAvailability.objects.create(
        player=player, manual_status=PlayerAvailability.Status.INJURED
    )
    FantasyRound.objects.filter(pk=fantasy_round.pk).update(status=FantasyRound.Status.FINAL)

    row = _rows_by_player(price_list.rows(series, _prices(series, [player])))[player.pk]

    assert row.availability is None
    assert row.points == 7
