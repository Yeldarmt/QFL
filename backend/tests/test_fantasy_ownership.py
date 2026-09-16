"""Критерий приёмки этапа 4 недели 8: доля команд, держащих игрока.

Отдельный файл от тестов состава: там проверяются правила §4.1 о ОДНОЙ команде, здесь —
сведение всех команд серии в одно число. Смешай их — и падение «доля считается не по тому
туру» читалось бы как поломка валидации состава.
"""

from datetime import UTC, datetime
from typing import Any

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Player
from apps.fantasy.models import FantasyRound, FantasySeries, FantasySquad, FantasyTeam
from apps.fantasy.ownership import ownership

pytestmark = pytest.mark.django_db


@pytest.fixture
def next_round(series: FantasySeries) -> FantasyRound:
    """Следующий тур серии — тот, на который состав ещё не переносился."""
    return FantasyRound.objects.create(
        series=series, round=24, deadline_at=datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    )


def _players(series_roster: dict[str, list[Player]], count: int) -> list[Player]:
    return [player for line in series_roster.values() for player in line][:count]


def test_share_is_counted_from_the_last_known_squad(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Состав прошлого тура считается, пока новый не выставлен.

    Главное свойство: `lineup.carry_over_squads` переносит составы в момент ЗАМОРОЗКИ, и до
    неё строк нового тура у большинства команд нет вовсе. Считай долю по ним — и она
    показала бы почти ноль у каждого игрока лиги ровно в те дни, когда пользователь собирает
    состав и на неё смотрит.
    """
    held, spare = _players(series_roster, 2)
    fantasy_team_factory(fantasy_round, (held,))

    assert ownership(series).teams_total == 1
    assert ownership(series).holders == {held.pk: 1}
    assert ownership(series).share(held.pk) == 100.0
    assert ownership(series).share(spare.pk) == 0.0


def test_edit_of_the_open_round_replaces_the_previous_squad(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    next_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Правка открытого тура учитывается сразу, а прошлый состав перестаёт считаться.

    Иначе трансфер, сделанный до дедлайна, доезжал бы до витрины только после заморозки —
    через сутки после того, как его увидел сам игрок.
    """
    sold, kept, bought = _players(series_roster, 3)
    team = fantasy_team_factory(fantasy_round, (sold, kept))
    for player in (kept, bought):
        FantasySquad.objects.create(team=team, round=next_round, player=player, is_starter=True)

    assert ownership(series).holders == {kept.pk: 1, bought.pk: 1}


def test_denominator_counts_only_teams_that_assembled_a_squad(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
) -> None:
    """Зарегистрировавшийся и не собравший состав долю не размывает (решение kickoff)."""
    held = _players(series_roster, 1)[0]
    fantasy_team_factory(fantasy_round, (held,))
    FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="idle", password="x"),
        series=series,
        name="Жиналмаған",
    )

    assert ownership(series).teams_total == 1
    assert ownership(series).share(held.pk) == 100.0


def test_share_is_undefined_while_nobody_assembled_a_squad(
    series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Пустой знаменатель — `None`, а не ноль: «0 %» утверждало бы выбор, которого не делали."""
    held = _players(series_roster, 1)[0]

    assert ownership(series).teams_total == 0
    assert ownership(series).share(held.pk) is None


def test_ownership_does_not_cost_a_query_per_player(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    fantasy_team_factory: Any,
    django_assert_max_num_queries: Any,
) -> None:
    """Цена не растёт ни по числу игроков, ни по числу команд — иначе витрина выбора встанет.

    Проверяется на двух разных размерах: одинаковое число запросов при 5 и при 22 игроках и
    при одной и при трёх командах — это и есть «доля не требует запроса на игрока».
    """
    roster = _players(series_roster, 22)
    fantasy_team_factory(fantasy_round, tuple(roster[:5]))
    with django_assert_max_num_queries(2):
        ownership(series)

    for start in (5, 10):
        fantasy_team_factory(fantasy_round, tuple(roster[start : start + 12]))
    with django_assert_max_num_queries(2):
        result = ownership(series)
    assert result.teams_total == 3
