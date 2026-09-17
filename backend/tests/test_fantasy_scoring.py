"""Критерии приёмки этапа 2 недели 4: начисление очков по событиям матча.

Каждое правило §4.2 разобрано отдельным тестом, а не одной проверкой «сумма сошлась»:
§1.3 ставит метрикой доверия ноль расхождений с ручным расчётом, и сумма, сложившаяся из
двух взаимно компенсирующих ошибок, эту метрику проходит, а пользователя теряет.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
)
from apps.fantasy.scoring import Award, award_round_points, match_awards
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.capabilities import RuleCode
from tests.conftest import Squad


def _rules(series: FantasySeries) -> dict[str, object]:
    return dict(series.scoring_rules.rules)


def _awards(match: Match, series: FantasySeries, squad: Squad) -> list[Award]:
    return match_awards(match, _rules(series), squad.positions)


def _points(awards: list[Award], player: Player, rule_code: str) -> int:
    return sum(a.points for a in awards if a.player_id == player.pk and a.rule_code == rule_code)


def _codes(awards: list[Award], player: Player) -> set[str]:
    return {a.rule_code for a in awards if a.player_id == player.pk}


@pytest.mark.django_db
def test_sixty_minutes_replace_appearance_and_do_not_add_to_it(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team, away_team: Team
) -> None:
    """§4.2 даёт 1 очко «до 60 мин» и 2 «за 60+» — это одна строка таблицы, а не две."""
    full = squad.add(home_team, Player.Position.MIDFIELDER)
    early = squad.add(home_team, Player.Position.MIDFIELDER)
    replacement = squad.add(home_team, Player.Position.MIDFIELDER, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=early,
        related_player=replacement,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=40,
    )

    awards = _awards(match, series, squad)

    assert _codes(awards, full) >= {RuleCode.PLAYED_60}
    assert RuleCode.APPEARANCE not in _codes(awards, full)
    assert _points(awards, full, RuleCode.PLAYED_60) == 2
    assert _codes(awards, early) == {RuleCode.APPEARANCE}
    assert _points(awards, early, RuleCode.APPEARANCE) == 1


@pytest.mark.django_db
def test_clean_sheet_costs_six_for_keeper_and_four_for_defender(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Решение заказчика 2026-08-30: вратарю 6 вместо сейвов, защитнику по-прежнему 4."""
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    defender = squad.add(home_team, Player.Position.DEFENDER)

    awards = _awards(match, series, squad)

    assert _points(awards, keeper, RuleCode.CLEAN_SHEET) == 6
    assert _points(awards, defender, RuleCode.CLEAN_SHEET) == 4


@pytest.mark.django_db
def test_forward_clean_sheet_is_not_stored_at_all(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Нулевые начисления не сохраняются: строка «сухой матч: 0» ничего не объясняет."""
    forward = squad.add(home_team, Player.Position.FORWARD)

    assert RuleCode.CLEAN_SHEET not in _codes(_awards(match, series, squad), forward)


@pytest.mark.django_db
def test_clean_sheet_needs_sixty_minutes(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """§4.2: сухой матч засчитывается только при 60+ минутах на поле."""
    defender = squad.add(home_team, Player.Position.DEFENDER)
    replacement = squad.add(home_team, Player.Position.DEFENDER, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=defender,
        related_player=replacement,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=59,
    )

    assert RuleCode.CLEAN_SHEET not in _codes(_awards(match, series, squad), defender)


@pytest.mark.django_db
def test_three_conceded_cost_one_full_pair(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team, away_team: Team
) -> None:
    """§4.2 снимает −1 за каждые два пропущенных, а не за каждый мяч: три — это одна пара."""
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    scorer = squad.add(away_team, Player.Position.FORWARD)
    for minute in (10, 20, 30):
        MatchEvent.objects.create(
            match=match,
            team=away_team,
            player=scorer,
            event_type=MatchEvent.EventType.GOAL,
            minute=minute,
        )

    awards = _awards(match, series, squad)

    assert _points(awards, keeper, RuleCode.GOALS_CONCEDED) == -1
    assert RuleCode.CLEAN_SHEET not in _codes(awards, keeper)


@pytest.mark.django_db
def test_conceded_counted_only_while_on_pitch(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team, away_team: Team
) -> None:
    """Пропущенное после замены — не его: интервал присутствия считает `aggregation`."""
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    substitute = squad.add(home_team, Player.Position.GOALKEEPER, starter=False)
    scorer = squad.add(away_team, Player.Position.FORWARD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=keeper,
        related_player=substitute,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=75,
    )
    for minute in (80, 85):
        MatchEvent.objects.create(
            match=match,
            team=away_team,
            player=scorer,
            event_type=MatchEvent.EventType.GOAL,
            minute=minute,
        )

    awards = _awards(match, series, squad)

    assert _points(awards, keeper, RuleCode.CLEAN_SHEET) == 6
    assert RuleCode.GOALS_CONCEDED not in _codes(awards, keeper)
    assert _points(awards, substitute, RuleCode.GOALS_CONCEDED) == -1


@pytest.mark.django_db
def test_second_yellow_costs_as_much_as_red(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Источник отдаёт вторую жёлтую отдельным событием; заказчик приравнял её к красной."""
    dismissed = squad.add(home_team, Player.Position.MIDFIELDER)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=dismissed,
        event_type=MatchEvent.EventType.SECOND_YELLOW,
        minute=70,
    )

    assert _points(_awards(match, series, squad), dismissed, RuleCode.SECOND_YELLOW) == -3


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("event_type", "rule_code", "points"),
    [
        (MatchEvent.EventType.PENALTY_MISSED, RuleCode.PENALTY_MISSED, -2),
        (MatchEvent.EventType.OWN_GOAL, RuleCode.OWN_GOAL, -2),
        (MatchEvent.EventType.YELLOW_CARD, RuleCode.YELLOW_CARD, -1),
        (MatchEvent.EventType.RED_CARD, RuleCode.RED_CARD, -3),
    ],
)
def test_punitive_rules_cost_what_the_table_promises(
    match: Match,
    series: FantasySeries,
    squad: Squad,
    home_team: Team,
    event_type: str,
    rule_code: str,
    points: int,
) -> None:
    """Каждое штрафное правило §4.2 — своей строкой, как того требует CLAUDE.md.

    Путь «событие → правило» у всех четырёх общий с уже проверенной второй жёлтой, и
    соблазн считать их покрытыми заодно с ней велик. Но пользователь читает не путь, а
    число: цена автогола и цена красной — два разных обещания, и перепутать их местами
    можно, не сломав ни одного другого теста.
    """
    punished = squad.add(home_team, Player.Position.MIDFIELDER)
    MatchEvent.objects.create(
        match=match, team=home_team, player=punished, event_type=event_type, minute=70
    )

    assert _points(_awards(match, series, squad), punished, rule_code) == points


@pytest.mark.django_db
def test_assist_goes_to_the_assistant_not_the_scorer(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Ассист — очки пасовавшему; автору гола идёт только гол."""
    scorer = squad.add(home_team, Player.Position.FORWARD)
    assistant = squad.add(home_team, Player.Position.MIDFIELDER)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        assist_player=assistant,
        event_type=MatchEvent.EventType.GOAL,
        minute=50,
    )

    awards = _awards(match, series, squad)

    assert _points(awards, scorer, RuleCode.GOAL) == 4
    assert RuleCode.ASSIST not in _codes(awards, scorer)
    assert _points(awards, assistant, RuleCode.ASSIST) == 3


@pytest.mark.django_db
def test_position_is_taken_from_the_series_not_from_the_lineup(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Гейт R3: вратарь, заявленный нападающим, остаётся вратарём для начисления.

    Случай не выдуман: в турах 23+ живой базы такая заявка есть. По позиции из заявки
    сухой матч стоил бы ему ноль вместо шести.
    """
    keeper = squad.add(
        home_team, Player.Position.GOALKEEPER, lineup_position=Player.Position.FORWARD
    )

    assert _points(_awards(match, series, squad), keeper, RuleCode.CLEAN_SHEET) == 6


@pytest.mark.django_db
def test_technically_awarded_match_brings_no_points(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Решение заказчика: присуждённый матч не приносит очков никому.

    События в нём настоящие, а заявок нет — начислить одни голы значило бы дать
    нападающему очки за аннулированный матч, а его вратарю ноль.
    """
    scorer = squad.add(home_team, Player.Position.FORWARD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=50,
    )
    match.status = Match.Status.TECHNICAL_DEFEAT
    match.save(update_fields=["status"])

    assert _awards(match, series, squad) == []


@pytest.mark.django_db
def test_voided_event_is_awarded_but_marked(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Отменённый гол даёт помеченную награду, а не исчезает (решение kickoff этапа 3).

    В итог тура она не войдёт, но останется строкой расшифровки: пользователь должен
    увидеть зачёркнутый гол, а не необъяснимо уменьшившееся число (§4.3).
    """
    scorer = squad.add(home_team, Player.Position.FORWARD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=50,
        is_voided=True,
        voided_reason="офсайд по VAR",
    )

    awards = _awards(match, series, squad)
    goal = next(a for a in awards if a.rule_code == RuleCode.GOAL and a.player_id == scorer.pk)

    assert goal.is_voided is True
    assert goal.points == 4
    assert all(not a.is_voided for a in awards if a.rule_code == RuleCode.PLAYED_60)


@pytest.mark.django_db
def test_player_outside_the_series_gets_nothing(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Игрока без цены в серии купить нельзя — считать ему очки не для кого."""
    outsider = Player.objects.create(
        first_name="Вне", last_name="Серии", position=Player.Position.FORWARD, team=home_team
    )
    Lineup.objects.create(
        match=match,
        team=home_team,
        player=outsider,
        jersey_number=99,
        position="FWD",
        is_starter=True,
    )
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=outsider,
        event_type=MatchEvent.EventType.GOAL,
        minute=50,
    )

    assert _awards(match, series, squad) == []


@pytest.mark.django_db
def test_event_rules_reference_the_event_and_time_rules_do_not(
    match: Match, series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """§4.3: строка расшифровки ссылается на событие там, где событие есть, и только там."""
    scorer = squad.add(home_team, Player.Position.FORWARD)
    goal = MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=50,
    )

    awards = _awards(match, series, squad)
    by_code = {a.rule_code: a for a in awards if a.player_id == scorer.pk}

    assert by_code[RuleCode.GOAL].event_id == goal.pk
    assert by_code[RuleCode.PLAYED_60].event_id is None


@pytest.mark.django_db
def test_round_points_are_written_for_every_owner_including_the_bench(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Начисления получают все игроки состава — иначе автозамена этапа 4 выглядит как
    очки из ниоткуда."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starter = squad.add(home_team, Player.Position.MIDFIELDER)
    benched = squad.add(home_team, Player.Position.DEFENDER)
    users = get_user_model().objects
    for index, name in enumerate(("Бірінші", "Екінші")):
        team = FantasyTeam.objects.create(
            user=users.create_user(username=f"fan{index}", password="x"),
            series=series,
            name=name,
        )
        FantasySquad.objects.create(team=team, round=fantasy_round, player=starter, is_starter=True)
        FantasySquad.objects.create(
            team=team, round=fantasy_round, player=benched, is_starter=False, bench_order=1
        )

    written = award_round_points(fantasy_round)

    assert written.entries == FantasyPointsEntry.objects.filter(round=fantasy_round).count()
    for player in (starter, benched):
        assert (
            FantasyPointsEntry.objects.filter(round=fantasy_round, player=player)
            .values("team")
            .distinct()
            .count()
            == 2
        )


@pytest.mark.django_db
def test_second_run_does_not_duplicate_awards(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Повторный запуск не должен ни удваивать очки, ни упираться в ограничение §6.2."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    player = squad.add(home_team, Player.Position.DEFENDER)
    team = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="fan", password="x"),
        series=series,
        name="Құрам",
    )
    FantasySquad.objects.create(team=team, round=fantasy_round, player=player, is_starter=True)

    first = award_round_points(fantasy_round)
    second = award_round_points(fantasy_round)

    assert first == second
    assert FantasyPointsEntry.objects.filter(round=fantasy_round).count() == first.entries


@pytest.mark.django_db
def test_round_takes_matches_from_the_explicit_link(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
) -> None:
    """Матч, не привязанный к туру серии, очков не приносит, даже совпав по номеру тура."""
    player = squad.add(home_team, Player.Position.DEFENDER)
    team = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="fan", password="x"),
        series=series,
        name="Құрам",
    )
    FantasySquad.objects.create(team=team, round=fantasy_round, player=player, is_starter=True)

    assert award_round_points(fantasy_round).entries == 0


@pytest.mark.django_db
def test_double_round_awards_the_player_for_both_matches(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    tournament: Tournament,
) -> None:
    """Двойной тур: клуб играет дважды, и «вышел на поле» причитается за каждый матч.

    Случай не гипотетический — ради него этап 1 и завёл явную привязку матча к туру серии:
    перенесённый матч чужого календарного тура попадает в окно серии, и администратор
    привязывает его руками. До появления матча в ключе уникальности второе начисление
    упиралось в ограничение, пересчёт падал `IntegrityError`, а `recalculate_active_rounds`
    идёт по турам циклом — вставший тур останавливал начисление всем остальным.
    """
    player = squad.add(home_team, Player.Position.DEFENDER)
    postponed = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=14,
        home_team=away_team,
        away_team=home_team,
        kickoff_at=timezone.now() - timedelta(days=1),
        status=Match.Status.FINISHED,
        home_score=0,
        away_score=0,
    )
    Lineup.objects.create(
        match=postponed,
        team=home_team,
        player=player,
        jersey_number=1,
        position=Player.Position.DEFENDER,
        is_starter=True,
    )
    for played in (match, postponed):
        FantasyRoundMatch.objects.create(round=fantasy_round, match=played, series=series)
    team = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="double", password="x"),
        series=series,
        name="Құрам",
    )
    FantasySquad.objects.create(team=team, round=fantasy_round, player=player, is_starter=True)

    awarded = award_round_points(fantasy_round)

    entries = FantasyPointsEntry.objects.filter(round=fantasy_round, player=player)
    assert awarded.entries == entries.count()
    # По два начисления с каждого матча — час на поле и сухой матч, и матчи различимы.
    assert entries.filter(rule_code=RuleCode.PLAYED_60).count() == 2
    assert {entry.match_id for entry in entries} == {match.pk, postponed.pk}
    assert sum(entry.points for entry in entries) == 12


@pytest.mark.django_db
def test_goals_conceded_in_stoppage_time_break_the_clean_sheet(
    match: Match,
    series: FantasySeries,
    squad: Squad,
    home_team: Team,
    away_team: Team,
) -> None:
    """Пропущенное после 90-й минуты отнимает сухой матч у доигравшего до конца.

    Минута влияет на начисление только через интервал присутствия: гол автору засчитывается
    по позиции в серии независимо от времени, а вот сухой матч и пропущенные считает
    `OnPitch.contains`. Его ветка «доиграл до конца» (`apps/ingest/aggregation.py:60`) и
    держит добавленное время: без неё интервал вратаря заканчивался бы 90-й минутой, голы на
    94-й и 96-й не попали бы ни в чей интервал, и вратарь получил бы сухой матч за пропущенные
    два мяча — расхождение с ручным расчётом, которых §1.3 не прощает.

    Сезонную статистику та же ветка закрывает отдельно
    (`tests/test_ingest_aggregation.py::test_stoppage_time_goal_counts_for_player_who_finished_match`);
    здесь проверяется путь начисления очков, который идёт через `fantasy/scoring.py`.
    """
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    scorer = squad.add(away_team, Player.Position.FORWARD)
    for minute in (94, 96):
        MatchEvent.objects.create(
            match=match,
            team=away_team,
            player=scorer,
            event_type=MatchEvent.EventType.GOAL,
            minute=minute,
        )

    awards = _awards(match, series, squad)

    assert RuleCode.CLEAN_SHEET not in _codes(awards, keeper)
    assert _points(awards, keeper, RuleCode.GOALS_CONCEDED) == -1
