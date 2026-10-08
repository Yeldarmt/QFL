"""Критерии приёмки этапа 3 недели 4: идемпотентный пересчёт и отмены после VAR.

§4.3 называет пересчёт самой важной технической частью продукта, и проверяется он здесь не
одним «сумма сошлась», а по свойствам: тот же результат на тех же данных, отмена события
уменьшает очки и оставляет объяснение, зафиксированный тур неприкосновенен.

Отменённых событий в базе нет ни одного из 2845 (аудит недели 4), поэтому VAR проверяется
синтетикой — иначе этот сценарий не проверяется вообще.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Player, Team
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
)
from apps.fantasy.recalculation import derive_status, recalculate_round
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.capabilities import RuleCode
from tests.conftest import Squad


def _goal(match: Match, team: Team, scorer: Player, minute: int, **extra: Any) -> MatchEvent:
    return MatchEvent.objects.create(
        match=match,
        team=team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=minute,
        **extra,
    )


def _snapshot(fantasy_round: FantasyRound) -> list[tuple[Any, ...]]:
    """Все начисления тура в устойчивом порядке — то, что обязано совпасть при повторе."""
    return list(
        FantasyPointsEntry.objects.filter(round=fantasy_round)
        .order_by("team_id", "player_id", "rule_code", "event_id")
        .values_list("team_id", "player_id", "rule_code", "points", "event_id", "is_voided")
    )


def _totals(fantasy_round: FantasyRound) -> list[tuple[Any, ...]]:
    """Итоги команд за тур — второе, что обязано совпасть при повторном пересчёте.

    Место входит в сравнение наравне с очками: оно пишется тем же апсертом (этап 5 недели
    5), а значит подчиняется тому же требованию §4.3 — повторный запуск ничего не меняет.
    """
    return list(
        FantasyRoundScore.objects.filter(round=fantasy_round)
        .order_by("team_id")
        .values_list("team_id", "points", "total", "rank")
    )


@pytest.mark.django_db
def test_three_runs_change_nothing(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.3: повторный запуск на тех же данных даёт тот же результат.

    Сравниваются не только суммы, но и сами строки: две компенсирующие ошибки дали бы
    прежнюю сумму при изменившейся расшифровке, а расшифровка — это то, что видит
    пользователь.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    keeper = squad.add(away_team, Player.Position.GOALKEEPER)
    _goal(match, home_team, scorer, 30)
    fantasy_team_factory(fantasy_round, (scorer,), (keeper,))

    first = recalculate_round(fantasy_round)
    rows = _snapshot(fantasy_round)
    totals = _totals(fantasy_round)

    for _ in range(2):
        again = recalculate_round(fantasy_round)
        assert again.entries == first.entries
        assert again.changed == {}
        assert _snapshot(fantasy_round) == rows
        assert _totals(fantasy_round) == totals


@pytest.mark.django_db
def test_voided_goal_lowers_points_of_scorer_and_assistant_and_keeps_the_line(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Отмена по VAR: очки автора и ассистента упали, а строки расшифровки остались."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    assistant = squad.add(home_team, Player.Position.MIDFIELDER)
    goal = _goal(match, home_team, scorer, 30, assist_player=assistant)
    team = fantasy_team_factory(fantasy_round, (scorer, assistant))

    before = recalculate_round(fantasy_round)
    goal.is_voided = True
    goal.voided_reason = "офсайд по VAR"
    goal.save(update_fields=["is_voided", "voided_reason"])
    after = recalculate_round(fantasy_round)

    goal_points = 4
    assist_points = 3
    assert after.changed == {team.pk: -(goal_points + assist_points)}
    assert before.entries == after.entries  # строки не исчезли, а поменяли пометку
    voided = FantasyPointsEntry.objects.filter(round=fantasy_round, is_voided=True)
    assert set(voided.values_list("player_id", "rule_code")) == {
        (scorer.pk, RuleCode.GOAL),
        (assistant.pk, RuleCode.ASSIST),
    }
    assert set(voided.values_list("points", flat=True)) == {goal_points, assist_points}
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=team).total == (
        before.changed[team.pk] - goal_points - assist_points
    )


@pytest.mark.django_db
def test_voiding_the_only_goal_restores_the_clean_sheet(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Отменённый гол возвращает сухой матч сопернику: минуты считаются по живым событиям."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    keeper = squad.add(away_team, Player.Position.GOALKEEPER)
    goal = _goal(match, home_team, scorer, 30)
    fantasy_team_factory(fantasy_round, (keeper,))

    recalculate_round(fantasy_round)
    assert not FantasyPointsEntry.objects.filter(
        round=fantasy_round, player=keeper, rule_code=RuleCode.CLEAN_SHEET
    ).exists()

    goal.is_voided = True
    goal.save(update_fields=["is_voided"])
    recalculate_round(fantasy_round)

    clean_sheet = FantasyPointsEntry.objects.get(
        round=fantasy_round, player=keeper, rule_code=RuleCode.CLEAN_SHEET
    )
    assert clean_sheet.points == 6
    assert clean_sheet.is_voided is False


@pytest.mark.django_db
def test_all_matches_played_makes_the_round_provisional_not_final(
    match: Match, fantasy_round: FantasyRound
) -> None:
    """§4.3: «все матчи сыграны» — это `provisional`; `final` ставит человек."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)

    assert recalculate_round(fantasy_round).status == FantasyRound.Status.PROVISIONAL
    fantasy_round.refresh_from_db()
    assert fantasy_round.status == FantasyRound.Status.PROVISIONAL


@pytest.mark.django_db
def test_finalized_round_is_left_alone(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Зафиксированный тур пересчёт не трогает: поздняя правка не перепишет закрытые очки."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer, 30)
    fantasy_team_factory(fantasy_round, (scorer,))
    recalculate_round(fantasy_round)
    rows = _snapshot(fantasy_round)

    FantasyRound.objects.filter(pk=fantasy_round.pk).update(status=FantasyRound.Status.FINAL)
    fantasy_round.refresh_from_db()
    _goal(match, home_team, scorer, 80)
    result = recalculate_round(fantasy_round)

    assert result.skipped is True
    assert result.status == FantasyRound.Status.FINAL
    assert _snapshot(fantasy_round) == rows


@pytest.mark.django_db
def test_a_match_two_months_away_does_not_hold_the_round_live(
    match: Match, fantasy_round: FantasyRound, tournament: Any, home_team: Team, away_team: Team
) -> None:
    """Перенос не держит тур: у 10 туров из 30 разрыв внутри тура больше 19 дней."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    postponed = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=away_team,
        away_team=home_team,
        kickoff_at=timezone.now() + timedelta(days=82),
        status=Match.Status.SCHEDULED,
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=postponed)

    assert derive_status(fantasy_round) == FantasyRound.Status.PROVISIONAL


@pytest.mark.django_db
def test_a_match_tomorrow_keeps_the_round_live(
    match: Match, fantasy_round: FantasyRound, tournament: Any, home_team: Team, away_team: Team
) -> None:
    """Воскресный матч держит тур живым: очки за субботу не должны на ночь становиться
    предварительными, а наутро снова живыми."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    tomorrow = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=away_team,
        away_team=home_team,
        kickoff_at=timezone.now() + timedelta(days=1),
        status=Match.Status.SCHEDULED,
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=tomorrow)

    assert derive_status(fantasy_round) == FantasyRound.Status.LIVE


@pytest.mark.django_db
def test_gap_threshold_is_a_setting_not_a_number_in_code(
    match: Match,
    fantasy_round: FantasyRound,
    tournament: Any,
    home_team: Team,
    away_team: Team,
    settings: SettingsWrapper,
) -> None:
    """Зазор — свойство календаря лиги: в сезоне с другим расписанием он меняется настройкой."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    later = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=away_team,
        away_team=home_team,
        kickoff_at=timezone.now() + timedelta(days=10),
        status=Match.Status.SCHEDULED,
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=later)

    assert derive_status(fantasy_round) == FantasyRound.Status.PROVISIONAL
    settings.QFL_FANTASY_POSTPONED_GAP_DAYS = 30
    assert derive_status(fantasy_round) == FantasyRound.Status.LIVE


@pytest.mark.django_db
def test_round_before_the_first_match_keeps_its_status(
    match: Match, fantasy_round: FantasyRound
) -> None:
    """До первого сыгранного матча туром распоряжается дедлайн (этап 4), а не пересчёт."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    Match.objects.filter(pk=match.pk).update(
        status=Match.Status.SCHEDULED, kickoff_at=timezone.now() + timedelta(hours=2)
    )

    assert derive_status(fantasy_round) == FantasyRound.Status.UPCOMING


@pytest.mark.django_db
def test_live_match_makes_the_round_live(match: Match, fantasy_round: FantasyRound) -> None:
    """Идущий матч — тур `live`, каким бы ни был его прошлый статус."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    Match.objects.filter(pk=match.pk).update(status=Match.Status.HALFTIME)
    FantasyRound.objects.filter(pk=fantasy_round.pk).update(status=FantasyRound.Status.PROVISIONAL)
    fantasy_round.refresh_from_db()

    assert derive_status(fantasy_round) == FantasyRound.Status.LIVE


@pytest.mark.django_db
def test_technical_defeat_round_recalculates_without_awards(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Матч, присуждённый технически, несёт события без единой заявки (матч 195, тур 21).

    Пересчёт обязан пройти по нему и не начислить ничего, а не упасть на отсутствии
    состава: очки такого матча аннулированы решением (решение kickoff этапа 2). Команда с
    составом тур при этом сыграла — строка итога у неё есть, с нулём (`AC-3.5` закрытого
    теста), а не пропадает из итогов тура.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer, 30)
    team = fantasy_team_factory(fantasy_round, (scorer,))
    Match.objects.filter(pk=match.pk).update(status=Match.Status.TECHNICAL_DEFEAT)

    result = recalculate_round(fantasy_round)

    assert result.entries == 0
    assert result.status == FantasyRound.Status.PROVISIONAL
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=team).total == 0


@pytest.mark.django_db
def test_live_match_awards_only_the_minutes_actually_played(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Матч на 20-й минуте не должен давать «60+» и сухой матч.

    Заявка публикуется до свистка, а интервал присутствия по умолчанию закрывается 90-й
    минутой — без учёта текущей минуты каждый стартовый выглядел бы отыгравшим весь матч.
    Очки, появившиеся и исчезнувшие через пять минут, §4.3 стоят дороже опоздавших.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    fantasy_team_factory(fantasy_round, (keeper,))
    Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE, minute=20)

    recalculate_round(fantasy_round)

    codes = set(
        FantasyPointsEntry.objects.filter(round=fantasy_round, player=keeper).values_list(
            "rule_code", flat=True
        )
    )
    assert codes == {RuleCode.APPEARANCE}


@pytest.mark.django_db
def test_match_that_has_not_started_brings_no_points(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Назначенный матч с готовой заявкой очков не приносит — играть ещё не начали."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    fantasy_team_factory(fantasy_round, (keeper,))
    Match.objects.filter(pk=match.pk).update(
        status=Match.Status.SCHEDULED, kickoff_at=timezone.now() + timedelta(hours=1)
    )

    result = recalculate_round(fantasy_round)

    assert result.entries == 0


@pytest.mark.django_db
def test_live_match_without_a_minute_from_the_source_awards_no_time_points(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Идёт матч, минуты источник не отдал: «вышел на поле» есть, «60+» и сухого — нет."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    defender = squad.add(home_team, Player.Position.DEFENDER)
    fantasy_team_factory(fantasy_round, (defender,))
    Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE, minute=None)

    recalculate_round(fantasy_round)

    codes = set(
        FantasyPointsEntry.objects.filter(round=fantasy_round, player=defender).values_list(
            "rule_code", flat=True
        )
    )
    assert codes == {RuleCode.APPEARANCE}


@pytest.mark.django_db
def test_writing_totals_does_not_grow_with_the_number_of_teams(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
    django_assert_max_num_queries: Any,
) -> None:
    """Цена пересчёта не должна расти по числу команд: задача ходит по турам раз в 5 минут.

    Бюджет проверяется дважды, на двенадцати командах и на двадцати четырёх: свойство, ради
    которого тест написан, — независимость от числа команд, а не конкретное число запросов.
    В бюджет входят два запроса этапа 4 — позиции серии и составы тура, без которых
    автозамены и капитана не посчитать, — два запроса этапа 5 (фишки команд этого тура и
    штрафы за трансферы) и один запрос этапа 6 недели 5: сумма ручных корректировок. Все
    пять читаются один раз на тур, а не на команду; корректировки — агрегатом, а не строкой
    на команду, именно поэтому потолок под них поднимать не пришлось.

    Потолок поднят с 24 до 26 на этапе 3 недели 8: очки игрока за тур пишутся удалением и
    одной групповой вставкой. Оба запроса — на тур, и свойство, ради которого тест написан,
    они не трогают: на двенадцати командах и на двадцати четырёх их по-прежнему два.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    player = squad.add(home_team, Player.Position.MIDFIELDER)
    for _ in range(12):
        fantasy_team_factory(fantasy_round, (player,))

    with django_assert_max_num_queries(26):
        recalculate_round(fantasy_round)

    assert FantasyRoundScore.objects.filter(round=fantasy_round).count() == 12

    for _ in range(12):
        fantasy_team_factory(fantasy_round, (player,))

    with django_assert_max_num_queries(26):
        recalculate_round(fantasy_round)

    assert FantasyRoundScore.objects.filter(round=fantasy_round).count() == 24


@pytest.mark.django_db
def test_round_total_counts_starters_only(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Очки скамейки начисляются, но в итог тура не входят — до автозамен этапа 4."""
    starter = squad.add(home_team, Player.Position.MIDFIELDER)
    benched = squad.add(home_team, Player.Position.MIDFIELDER)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    _goal(match, home_team, benched, 30)
    team = fantasy_team_factory(fantasy_round, (starter,), (benched,))

    recalculate_round(fantasy_round)

    assert FantasyPointsEntry.objects.filter(round=fantasy_round, player=benched).exists()
    starter_points = 2 + 1  # 60+ минут и сухой матч полузащитника
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=team).total == starter_points


@pytest.mark.django_db
def test_totals_of_one_team_do_not_leak_into_another(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Итог считается по своим стартовым игрокам, а не по всем начислениям команды.

    Соединение с составом идёт по паре (команда, игрок) одним `filter`: разложенное на
    несколько, оно означало бы «в команде есть хоть какой-нибудь стартовый игрок» и отдало
    бы владельцу скамейки чужие очки.
    """
    scorer = squad.add(home_team, Player.Position.FORWARD)
    spare = squad.add(home_team, Player.Position.MIDFIELDER)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    _goal(match, home_team, scorer, 30)
    with_scorer = fantasy_team_factory(fantasy_round, (scorer,), (spare,))
    with_bench = fantasy_team_factory(fantasy_round, (spare,), (scorer,))

    recalculate_round(fantasy_round)

    forward_with_goal = 4 + 2  # гол и 60+ минут; сухой матч нападающему не идёт
    midfielder_without_goal = 2 + 1  # 60+ минут и сухой матч полузащитника
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=with_scorer).total == (
        forward_with_goal
    )
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=with_bench).total == (
        midfielder_without_goal
    )


@pytest.mark.django_db
def test_deadline_and_kickoff_stay_in_almaty_timezone(fantasy_round: FantasyRound) -> None:
    """Дедлайн хранится в UTC, но сравнивается с `timezone.now()` — не с наивной датой."""
    assert fantasy_round.deadline_at == datetime(2026, 8, 29, 12, 0, tzinfo=UTC)
    assert timezone.is_aware(fantasy_round.deadline_at)


@pytest.mark.django_db
def test_round_rank_is_shared_on_a_tie_and_the_next_place_is_skipped(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Место за тур: равные суммы делят место, следующее пропускается — 1, 1, 3.

    Решение kickoff этапа 5 недели 5, спортивная конвенция и поведение FPL. Проверяется
    именно на ничьей: порядок «без пропусков» (1, 1, 2) отличается от принятого только на
    ней, и тест из трёх разных сумм не отличил бы их вовсе.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    idler = squad.add(home_team, Player.Position.FORWARD)
    _goal(match, home_team, scorer, 30)
    first = fantasy_team_factory(fantasy_round, (scorer,))
    second = fantasy_team_factory(fantasy_round, (scorer,))
    third = fantasy_team_factory(fantasy_round, (idler,))

    recalculate_round(fantasy_round)

    places = dict(
        FantasyRoundScore.objects.filter(round=fantasy_round).values_list("team_id", "rank")
    )
    assert places[first.pk] == places[second.pk] == 1
    assert places[third.pk] == 3


@pytest.mark.django_db
def test_round_rank_follows_the_totals_after_a_void(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Место — функция от данных, как и очки: отмена гола по VAR меняет и его.

    Держит главное свойство §4.3 применительно к новому полю: место не накапливается между
    запусками, а выводится заново, — иначе таблица лиги показывала бы порядок, которого в
    очках уже нет.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    # Оба нападающие: сухой матч (§4.2) стоит полузащитнику очко, а нападающему ноль, и
    # разница между голом и передачей ровно на это очко и сошлась бы в ничью.
    scorer = squad.add(home_team, Player.Position.FORWARD)
    assistant = squad.add(home_team, Player.Position.FORWARD)
    goal = _goal(match, home_team, scorer, 30, assist_player=assistant)
    leader = fantasy_team_factory(fantasy_round, (scorer,))
    outsider = fantasy_team_factory(fantasy_round, (assistant,))

    recalculate_round(fantasy_round)
    places = dict(
        FantasyRoundScore.objects.filter(round=fantasy_round).values_list("team_id", "rank")
    )
    assert (places[leader.pk], places[outsider.pk]) == (1, 2)

    goal.is_voided = True
    goal.save(update_fields=["is_voided"])
    recalculate_round(fantasy_round)

    places = dict(
        FantasyRoundScore.objects.filter(round=fantasy_round).values_list("team_id", "rank")
    )
    assert places[leader.pk] == places[outsider.pk] == 1


@pytest.mark.django_db
def test_the_reckoning_records_who_was_counted_and_whose_points_doubled(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Расклад зачёта сохраняется вместе с итогом (решение kickoff этапа 6 недели 6).

    Без него расшифровка §4.3 недостижима: начисления приходят всем пятнадцати игрокам, а в
    итог идут очки одиннадцати, и вывести на клиенте, какие это одиннадцать, нельзя — их
    решают правила игры, которые §11 держит на сервере.
    """
    starters = squad.eleven(home_team)
    benched = squad.add(home_team, Player.Position.MIDFIELDER)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), (benched,), captain=starters[0], vice_captain=starters[1]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert score.counted_ids == sorted(player.pk for player in starters)
    assert score.captain_id == starters[0].pk
    assert score.captain_multiplier == 2
    assert score.substitutions == []
    # Скамейка своё заработала, но в зачёт не попала: расшифровка обязана показать и то, и
    # другое — иначе очки игрока выглядели бы потерянными.
    assert FantasyPointsEntry.objects.filter(round=fantasy_round, player=benched).exists()


@pytest.mark.django_db
def test_the_reckoning_names_the_autosub_and_the_stand_in_captain(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Вышедший по автозамене виден вышедшим, а повязка ушла вице-капитану (§4.1).

    Критерий приёмки этапа 6: очки игрока, который на поле не выходил, в расшифровке не
    должны выглядеть просто пропавшими — расклад называет и того, кто их не принёс, и того,
    кто занял его место.
    """
    starters = squad.eleven(home_team)
    absent = starters[-1]
    stand_in = squad.add(home_team, Player.Position.FORWARD)
    # В заявке на матч его нет вовсе — то есть на поле он не выходил.
    Lineup.objects.filter(match=match, player=absent).delete()
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), (stand_in,), captain=absent, vice_captain=starters[0]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert score.substitutions == [{"player_out": absent.pk, "player_in": stand_in.pk}]
    assert absent.pk not in score.counted_ids
    assert stand_in.pk in score.counted_ids
    # Капитан на поле не вышел — удваивается вице-капитан, и расклад называет именно его.
    assert score.captain_id == starters[0].pk


@pytest.mark.django_db
def test_the_reckoning_is_rewritten_on_every_run_not_accumulated(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Расклад — выход пересчёта, а не его память.

    Инвариант `lineup`: эффективный состав вычисляется каждый раз заново. Сохранённый
    расклад его не нарушает ровно потому, что переписывается на каждом тике вместе с
    очками, а обратно во вход пересчёта не читается. Проверяется тем же способом, что и
    идемпотентность начислений: повтор на изменившихся данных даёт новый ответ, а не сумму
    старого с новым.
    """
    starters = squad.eleven(home_team)
    stand_in = squad.add(home_team, Player.Position.FORWARD)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    team = fantasy_team_factory(fantasy_round, tuple(starters), (stand_in,), captain=starters[0])

    recalculate_round(fantasy_round)
    assert FantasyRoundScore.objects.get(round=fantasy_round, team=team).substitutions == []

    # Источник прислал правку заявки: игрок, считавшийся сыгравшим, на поле не выходил.
    Lineup.objects.filter(match=match, player=starters[-1]).delete()
    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert score.substitutions == [{"player_out": starters[-1].pk, "player_in": stand_in.pk}]
