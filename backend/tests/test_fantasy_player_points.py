"""Критерии приёмки этапа 3 недели 8: очки игрока за тур, независимые от фэнтези-команд.

Отдельный файл от `test_fantasy_scoring.py`: там проверяется арифметика §4.2 по правилам,
здесь — что посчитанное доезжает до игрока, которого не держит никто, и переживает повторный
пересчёт и отмену по VAR. Смешай их — и падение «форма собралась не из тех туров» читалось бы
как поломка начисления.
"""

from datetime import UTC, datetime

import pytest
from django.db.utils import IntegrityError

from apps.catalog.models import Player, Team
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasySeries,
    PlayerRoundPoints,
)
from apps.fantasy.players import player_form, points_by_player
from apps.fantasy.scoring import award_round_points
from apps.matches.models import Lineup, Match, MatchEvent
from tests.conftest import Squad


def _goal(match: Match, team: Team, player: Player, minute: int = 10) -> MatchEvent:
    return MatchEvent.objects.create(
        match=match,
        team=team,
        player=player,
        event_type=MatchEvent.EventType.GOAL,
        minute=minute,
    )


def _finished_match(template: Match, home: Team, away: Team, round_number: int, day: int) -> Match:
    """Ещё один сыгранный матч того же турнира — для двойного тура и для второго тура."""
    return Match.objects.create(
        tournament=template.tournament,
        season=2026,
        round=round_number,
        home_team=home,
        away_team=away,
        kickoff_at=datetime(2026, 9, day, 13, 0, tzinfo=UTC),
        status=Match.Status.FINISHED,
        home_score=0,
        away_score=0,
    )


def _start(match: Match, team: Team, player: Player) -> Lineup:
    """Тот же игрок в заявке на другой матч: заявка своя у каждого матча."""
    assert player.jersey_number is not None, "игроки фикстуры заводятся с номером"
    return Lineup.objects.create(
        match=match,
        team=team,
        player=player,
        jersey_number=player.jersey_number,
        position=player.position,
        is_starter=True,
    )


@pytest.mark.django_db
def test_points_are_counted_for_a_player_no_team_holds(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Главное этапа: у игрока без единого владельца очки за тур всё равно есть.

    До этапа награды такого игрока считались и выбрасывались фан-аутом по владельцам в
    `award_round_points` — строк `FantasyPointsEntry` у него ноль по определению.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer)

    written = award_round_points(fantasy_round)

    assert written.entries == 0, "команд в серии нет — командных начислений быть не должно"
    assert FantasyPointsEntry.objects.filter(round=fantasy_round).count() == 0
    assert points_by_player(fantasy_round)[scorer.pk] > 0


@pytest.mark.django_db
def test_third_recalculation_equals_the_first(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Пересчёт остаётся функцией от данных: третий запуск равен первому."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer)

    award_round_points(fantasy_round)
    first = points_by_player(fantasy_round)
    award_round_points(fantasy_round)
    award_round_points(fantasy_round)

    assert points_by_player(fantasy_round) == first
    assert PlayerRoundPoints.objects.filter(round=fantasy_round, player=scorer).count() == 1


@pytest.mark.django_db
def test_goal_voided_by_var_lowers_player_points(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Отменённый гол уходит из очков игрока так же, как из очков команды.

    Командный итог фильтрует `is_voided=False`; разойдись эти два места — очки игрока в шите
    и очки того же игрока в составе показали бы разные числа, а §4.3 ставит метрикой доверия
    ноль расхождений.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    goal = _goal(match, home_team, scorer)

    award_round_points(fantasy_round)
    with_goal = points_by_player(fantasy_round)[scorer.pk]

    goal.is_voided = True
    goal.save(update_fields=["is_voided"])
    award_round_points(fantasy_round)

    assert points_by_player(fantasy_round)[scorer.pk] < with_goal


@pytest.mark.django_db
def test_player_who_stayed_on_the_bench_has_no_row(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Не вышел на поле — строки нет вовсе, а не ноль.

    Ноль означает «сыграл и ничего не заработал»: подменять им «не играл» значит врать в
    форме, где эти два случая выглядят одинаково и читаются по-разному.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    played = squad.add(home_team, Player.Position.MIDFIELDER)
    benched = squad.add(home_team, Player.Position.MIDFIELDER, starter=False)

    award_round_points(fantasy_round)

    points = points_by_player(fantasy_round)
    assert played.pk in points
    assert benched.pk not in points


@pytest.mark.django_db
def test_two_matches_of_one_round_add_up(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Двойной тур складывается в одно число: форму интересует тур целиком.

    `FantasyPointsEntry` несёт матч в ключе именно ради этого случая; итогу игрока за тур он
    не нужен — разделять половины двойного тура в шите выбора нечем и незачем.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer)

    award_round_points(fantasy_round)
    single = points_by_player(fantasy_round)[scorer.pk]

    # Второй матч тура — с ДРУГИМ соперником: пара «турнир, сезон, тур, хозяева, гости»
    # уникальна, и двойной тур в жизни тоже означает двух разных соперников, а не одного
    # дважды.
    second = _finished_match(match, home_team, Squad.own_club(99), round_number=23, day=2)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=second)
    _start(second, home_team, scorer)
    _goal(second, home_team, scorer, minute=20)

    award_round_points(fantasy_round)

    # Матчи одинаковы вплоть до минуты гола, поэтому сумма ровно удваивается.
    assert points_by_player(fantasy_round)[scorer.pk] == 2 * single
    assert PlayerRoundPoints.objects.filter(round=fantasy_round, player=scorer).count() == 1


@pytest.mark.django_db
def test_form_depth_comes_from_the_series_setting(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
) -> None:
    """Глубина формы — настройка серии, а не константа кода (§11: меняется без релиза)."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer)
    award_round_points(fantasy_round)

    later_round = FantasyRound.objects.create(
        series=series, round=24, deadline_at=datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    )
    later_match = _finished_match(match, home_team, away_team, round_number=24, day=6)
    FantasyRoundMatch.objects.create(round=later_round, match=later_match)
    _start(later_match, home_team, scorer)
    award_round_points(later_round)

    assert len(player_form(series)[scorer.pk]) == 2

    series.form_rounds = 1
    series.save(update_fields=["form_rounds"])

    assert len(player_form(series)[scorer.pk]) == 1


@pytest.mark.django_db
def test_form_marks_a_round_without_the_player_as_gap(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
) -> None:
    """Пропущенный тур в форме — `None`, а не ноль: длина списка одна у всех игроков.

    Ноль на месте пропуска сделал бы спарклайны несравнимыми: игрок, сыгравший один тур из
    пяти, выглядел бы стабильно слабым вместо того, чтобы выглядеть редко играющим.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer)
    award_round_points(fantasy_round)

    later_round = FantasyRound.objects.create(
        series=series, round=24, deadline_at=datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    )
    later_match = _finished_match(match, home_team, away_team, round_number=24, day=6)
    FantasyRoundMatch.objects.create(round=later_round, match=later_match)
    other = squad.add(home_team, Player.Position.MIDFIELDER)
    _start(later_match, home_team, other)
    award_round_points(later_round)

    form = player_form(series, [scorer.pk, other.pk])

    assert form[scorer.pk][0] is not None
    assert form[scorer.pk][1] is None
    assert form[other.pk][0] is None
    assert form[other.pk][1] is not None


@pytest.mark.django_db
def test_zero_form_depth_is_refused(series: FantasySeries) -> None:
    """Нулевая глубина формы не сохраняется: это не настройка, а тихая пропажа.

    С нулём форма исчезла бы у всех игроков серии разом, и на экране это выглядело бы как
    «никто не играл» — то есть как данные, а не как ошибка настройки.
    """
    series.form_rounds = 0
    with pytest.raises(IntegrityError):
        series.save(update_fields=["form_rounds"])
