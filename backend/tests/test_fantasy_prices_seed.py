"""Критерии приёмки этапа 4a недели 6: цены игроков серии по статистике сезона.

Отдельным файлом, а не внутри тестов начисления: команда — инструмент разработки, и её
поведение (идемпотентность, заморозка позиции, громкая пустота) проверяется независимо от
арифметики §4.2, которую она у движка только заимствует.

Главное свойство здесь не «цена посчиталась», а **бюджет остаётся ограничением**: разъедься
границы линий так, чтобы в 100 помещался любой состав, — и выбор игроков, ради которого
неделя 6 и пишется, обессмыслится, а ни один тест начисления этого не заметит.
"""

from decimal import Decimal

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.catalog.models import Player, Team
from apps.fantasy.management.commands.seed_fantasy_prices import PRICE_BANDS
from apps.fantasy.models import FantasySeries, PlayerPrice, ScoringRules
from apps.matches.models import Lineup, Match, MatchEvent

# Схема §4.1: сколько игроков каждой линии обязан содержать состав из пятнадцати.
SQUAD_SCHEME = {
    Player.Position.GOALKEEPER: 2,
    Player.Position.DEFENDER: 5,
    Player.Position.MIDFIELDER: 5,
    Player.Position.FORWARD: 3,
}


def add_player(match: Match, team: Team, position: str, number: int) -> Player:
    """Игрок клуба, вышедший в старте сыгранного матча. Цены у него нет — её и заводит команда."""
    player = Player.objects.create(
        first_name="Игрок",
        last_name=f"Номер{number}",
        position=position,
        jersey_number=number,
        team=team,
    )
    Lineup.objects.create(
        match=match,
        team=team,
        player=player,
        jersey_number=number,
        position=position,
        is_starter=True,
    )
    return player


def price_of(series: FantasySeries, player: Player) -> Decimal:
    return PlayerPrice.objects.get(series=series, player=player).price


@pytest.mark.django_db
def test_seed_prices_every_player_of_the_tournament(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    keeper = add_player(match, home_team, Player.Position.GOALKEEPER, 1)
    forward = add_player(match, home_team, Player.Position.FORWARD, 9)

    call_command("seed_fantasy_prices", series.pk)

    assert PlayerPrice.objects.filter(series=series).count() == 2
    stored = PlayerPrice.objects.get(series=series, player=keeper)
    assert stored.position == Player.Position.GOALKEEPER
    # Клуб — снимок на всю серию: на нём стоит лимит «не больше трёх из одного» (§4.1).
    assert stored.club_id == home_team.pk
    assert price_of(series, forward) > 0


@pytest.mark.django_db
def test_second_run_creates_no_duplicates_and_leaves_prices_alone(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Идемпотентность — то же требование, что у `setup_scoring_rules` и `setup_fantasy_rounds`."""
    player = add_player(match, home_team, Player.Position.MIDFIELDER, 8)
    call_command("seed_fantasy_prices", series.pk)

    hand_tuned = Decimal("7.3")
    PlayerPrice.objects.filter(series=series, player=player).update(price=hand_tuned)
    call_command("seed_fantasy_prices", series.pk)

    assert PlayerPrice.objects.filter(series=series).count() == 1
    # Правленная рукой цена уцелела: боевые цены принадлежат администратору (§12).
    assert price_of(series, player) == hand_tuned


@pytest.mark.django_db
def test_overwrite_recomputes_price_but_keeps_frozen_position_and_club(
    series: FantasySeries, match: Match, home_team: Team, away_team: Team
) -> None:
    player = add_player(match, home_team, Player.Position.MIDFIELDER, 8)
    call_command("seed_fantasy_prices", series.pk)
    computed = price_of(series, player)

    stored = PlayerPrice.objects.get(series=series, player=player)
    stored.price = Decimal("7.3")
    stored.position = Player.Position.FORWARD
    stored.club = away_team
    stored.save()

    call_command("seed_fantasy_prices", series.pk, "--overwrite")

    stored.refresh_from_db()
    assert stored.price == computed
    # Позицию и клуб замораживает серия: пересчёт цены на них не покушается — иначе уже
    # собранный состав получил бы `club_limit` без единого действия хозяина.
    assert stored.position == Player.Position.FORWARD
    assert stored.club_id == away_team.pk


@pytest.mark.django_db
def test_player_without_season_points_costs_the_floor_of_the_line(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Не выходивший на поле стоит по полу — и в ряд сыгравших не встаёт."""
    benched = Player.objects.create(
        first_name="Игрок",
        last_name="Незаявленный",
        position=Player.Position.FORWARD,
        team=home_team,
    )

    call_command("seed_fantasy_prices", series.pk)

    assert price_of(series, benched) == PRICE_BANDS[Player.Position.FORWARD][0]


@pytest.mark.django_db
def test_more_season_points_costs_more(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    scorer = add_player(match, home_team, Player.Position.FORWARD, 9)
    quiet = add_player(match, home_team, Player.Position.FORWARD, 10)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=30,
    )

    call_command("seed_fantasy_prices", series.pk)

    assert price_of(series, scorer) > price_of(series, quiet)


@pytest.mark.django_db
def test_equal_season_points_cost_the_same(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Одинаковая статистика — одинаковая цена.

    Первая версия команды раздавала место в ряду по одному на игрока, и двое с равными
    очками расходились в цене на всю ширину линии: дороже оказывался тот, у кого больше
    идентификатор строки. Объяснить это пользователю нечем.
    """
    first = add_player(match, home_team, Player.Position.DEFENDER, 2)
    second = add_player(match, home_team, Player.Position.DEFENDER, 3)

    call_command("seed_fantasy_prices", series.pk)

    assert price_of(series, first) == price_of(series, second)


@pytest.mark.django_db
def test_award_voided_by_var_does_not_raise_the_price(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Отменённый гол не входит в итог тура (§4.3) — значит, и в цену входить не должен."""
    cancelled = add_player(match, home_team, Player.Position.FORWARD, 9)
    quiet = add_player(match, home_team, Player.Position.FORWARD, 10)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=cancelled,
        event_type=MatchEvent.EventType.GOAL,
        minute=30,
        is_voided=True,
        voided_reason="VAR: офсайд",
    )

    call_command("seed_fantasy_prices", series.pk)

    assert price_of(series, cancelled) == price_of(series, quiet)


@pytest.mark.django_db
def test_budget_stays_a_constraint(series: FantasySeries) -> None:
    """Самый дешёвый законный состав помещается в бюджет, самый дорогой — нет.

    Обе половины обязательны. Не помещайся дешёвый — собрать команду было бы нельзя вовсе;
    помещайся дорогой — бюджет §4.1 перестал бы что-либо решать, и экран выбора игроков
    свёлся бы к «возьми пятнадцать лучших».
    """
    cheapest = sum(PRICE_BANDS[position][0] * count for position, count in SQUAD_SCHEME.items())
    dearest = sum(PRICE_BANDS[position][1] * count for position, count in SQUAD_SCHEME.items())

    assert cheapest < series.budget
    assert dearest > series.budget


@pytest.mark.django_db
def test_series_without_scoring_rules_refuses_with_a_hint(
    series: FantasySeries, match: Match, home_team: Team
) -> None:
    """Цены выводятся из набора правил серии — без него считать не по чему."""
    add_player(match, home_team, Player.Position.MIDFIELDER, 8)
    ScoringRules.objects.filter(series=series).delete()

    with pytest.raises(CommandError, match="setup_scoring_rules"):
        call_command("seed_fantasy_prices", series.pk)


@pytest.mark.django_db
def test_tournament_without_players_is_loud(series: FantasySeries) -> None:
    """§11: пустые данные обязаны падать громко, а не заводить пустой прайс-лист молча."""
    with pytest.raises(CommandError, match="seed-mock"):
        call_command("seed_fantasy_prices", series.pk)


@pytest.mark.django_db
def test_missing_series_refuses(db: None) -> None:
    with pytest.raises(CommandError, match="нет"):
        call_command("seed_fantasy_prices", 404)
