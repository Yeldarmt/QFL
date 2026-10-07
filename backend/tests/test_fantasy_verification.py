"""Критерии приёмки этапа 6 недели 4: независимый счёт сверки не расходится с движком.

`scripts/verify_fantasy_round.py` применяет правила §4.2 своим кодом, чтобы сверка на живом
туре не проверяла движок им же самим. Ценность такой независимости держится ровно до тех
пор, пока обе реализации отвечают одинаково, а расходятся они молча. Реальные туры фикстуры
(их гоняет `test_fantasy_hand_anchor.py`) покрывают только те сочетания правил, что в них
случились.

Поэтому здесь они сталкиваются на синтетическом матче, где сработали почти все правила разом.
Тест не решает, кто из них прав, — это делает ручная таблица `HAND_ANCHORS`
(`test_fantasy_hand_anchor.py`); он ловит момент, когда они перестали отвечать одинаково,
и цепочка «руки → независимый счёт → движок» разорвалась.
"""

from typing import Any

import pytest

from apps.catalog.models import Player, Team
from apps.fantasy.models import FantasySeries
from apps.fantasy.scoring import match_awards
from apps.matches.models import Match, MatchEvent
from apps.monitoring.independent_scoring import load_match, match_points
from tests.conftest import Squad

GK = Player.Position.GOALKEEPER
DEF = Player.Position.DEFENDER
MID = Player.Position.MIDFIELDER
FWD = Player.Position.FORWARD


def _engine(match: Match, series: FantasySeries, squad: Squad) -> dict[tuple[int, str, bool], int]:
    """Начисления движка в том же виде, в каком их отдаёт независимый счёт."""
    points: dict[tuple[int, str, bool], int] = {}
    rules: dict[str, Any] = dict(series.scoring_rules.rules)
    for award in match_awards(match, rules, squad.positions):
        key = (award.player_id, award.rule_code, award.is_voided)
        points[key] = points.get(key, 0) + award.points
    return points


def _independent(
    match: Match, series: FantasySeries, squad: Squad
) -> dict[tuple[int, str, bool], int]:
    rules: dict[str, Any] = dict(series.scoring_rules.rules)
    return match_points(load_match(match), rules, squad.positions)


@pytest.fixture
def crowded_match(match: Match, squad: Squad, home_team: Team, away_team: Team) -> Match:
    """Матч, в котором сработали почти все правила §4.2 разом.

    Один тест на богатом матче ловит больше, чем несколько на бедных: расходятся
    реализации обычно не на правиле, а на их сочетании — замена, отменившая сухой матч,
    автогол, попавший в пропущенные своему же защитнику, удаление, оборвавшее минуты.
    """
    home_gk = squad.add(home_team, GK)
    home_def = squad.add(home_team, DEF)
    home_mid = squad.add(home_team, MID)
    squad.add(home_team, FWD)
    home_bench = squad.add(home_team, MID, starter=False)
    away_gk = squad.add(away_team, GK)
    away_def = squad.add(away_team, DEF)
    away_fwd = squad.add(away_team, FWD)
    squad.add(away_team, FWD, starter=False)

    def event(minute: int, kind: str, team: Team, player: Player, **extra: Any) -> None:
        MatchEvent.objects.create(
            match=match, team=team, player=player, event_type=kind, minute=minute, **extra
        )

    event(25, MatchEvent.EventType.PENALTY_MISSED, away_team, away_fwd)
    event(30, MatchEvent.EventType.GOAL, away_team, away_fwd, assist_player=away_def)
    event(
        55,
        MatchEvent.EventType.SUBSTITUTION,
        home_team,
        home_mid,
        related_player=home_bench,
    )
    event(70, MatchEvent.EventType.YELLOW_CARD, home_team, home_def)
    event(75, MatchEvent.EventType.OWN_GOAL, home_team, home_def)
    event(80, MatchEvent.EventType.PENALTY_GOAL, home_team, home_gk)
    event(85, MatchEvent.EventType.RED_CARD, away_team, away_def)
    event(88, MatchEvent.EventType.SECOND_YELLOW, away_team, away_gk)
    return match


@pytest.mark.django_db
def test_independent_count_matches_engine_on_finished_match(
    crowded_match: Match, series: FantasySeries, squad: Squad
) -> None:
    """Сыгранный матч со всеми правилами сразу: обе реализации отвечают одинаково."""
    engine = _engine(crowded_match, series, squad)

    assert engine, "матч обязан приносить начисления — иначе сравнение пустое"
    assert engine == _independent(crowded_match, series, squad)


@pytest.mark.django_db
def test_independent_count_matches_engine_on_live_match(
    crowded_match: Match, series: FantasySeries, squad: Squad
) -> None:
    """Идущий матч: обе реализации обязаны одинаково обрезать минуты текущей."""
    crowded_match.status = Match.Status.LIVE
    crowded_match.minute = 60
    crowded_match.save(update_fields=["status", "minute"])

    engine = _engine(crowded_match, series, squad)

    assert engine
    assert engine == _independent(crowded_match, series, squad)


@pytest.mark.django_db
def test_independent_count_matches_engine_after_var_cancellation(
    crowded_match: Match, series: FantasySeries, squad: Squad
) -> None:
    """Отменённый гол: помеченные начисления обязаны совпасть вместе с живыми.

    Отмена меняет не только строку гола: у обороны соперника пересчитываются пропущенные
    и сухой матч, и именно на этом две реализации расходятся легче всего.
    """
    goal = crowded_match.events.get(event_type=MatchEvent.EventType.GOAL)
    goal.is_voided = True
    goal.save(update_fields=["is_voided"])

    engine = _engine(crowded_match, series, squad)

    assert any(voided for _, _, voided in engine), "отменённые начисления должны быть в выборке"
    assert engine == _independent(crowded_match, series, squad)


@pytest.mark.django_db
def test_independent_count_matches_engine_on_technical_defeat(
    crowded_match: Match, series: FantasySeries, squad: Squad
) -> None:
    """Присуждённый матч не приносит очков никому — у обеих реализаций одинаково."""
    crowded_match.status = Match.Status.TECHNICAL_DEFEAT
    crowded_match.save(update_fields=["status"])

    assert _engine(crowded_match, series, squad) == {}
    assert _independent(crowded_match, series, squad) == {}


@pytest.mark.django_db
def test_independent_count_matches_engine_on_match_not_started(
    crowded_match: Match, series: FantasySeries, squad: Squad
) -> None:
    """Матч, который не начинался: заявка уже есть, очков ещё нет."""
    crowded_match.status = Match.Status.SCHEDULED
    crowded_match.save(update_fields=["status"])

    assert _engine(crowded_match, series, squad) == {}
    assert _independent(crowded_match, series, squad) == {}


@pytest.mark.django_db
def test_independent_count_matches_engine_on_goalless_match(
    match: Match, squad: Squad, series: FantasySeries, home_team: Team, away_team: Team
) -> None:
    """Матч без голов — отдельным тестом ради сухого матча.

    В богатом матче забивают обе команды, и правило сухого матча в нём не срабатывает ни
    разу: сравнение прошло бы, даже если бы реализации по нему расходились.
    """
    keeper = squad.add(home_team, GK)
    defender = squad.add(home_team, DEF)
    early = squad.add(home_team, MID, starter=False)
    squad.add(away_team, GK)
    squad.add(away_team, FWD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=defender,
        related_player=early,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=50,
    )

    engine = _engine(match, series, squad)

    assert (keeper.pk, "clean_sheet", False) in engine, "сухой матч обязан сработать"
    assert engine == _independent(match, series, squad)


@pytest.mark.django_db
def test_independent_count_matches_engine_in_added_time(
    match: Match, squad: Squad, series: FantasySeries, home_team: Team, away_team: Team
) -> None:
    """Добавленное время: гол на 93-й минуте при защитнике, ушедшем на 91-й.

    Источник отдаёт добавленное время как 90+, и обе реализации обязаны одинаково решить,
    кому этот гол пропущен. Правило «доигравшему принадлежит и добавленное время» видно
    только здесь: в матче, уложившемся в девяносто минут, оно ни на что не влияет.
    """
    keeper = squad.add(home_team, GK)
    left_late = squad.add(home_team, DEF)
    came_late = squad.add(home_team, DEF, starter=False)
    squad.add(away_team, GK)
    scorer = squad.add(away_team, FWD)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=left_late,
        related_player=came_late,
        event_type=MatchEvent.EventType.SUBSTITUTION,
        minute=91,
    )
    MatchEvent.objects.create(
        match=match,
        team=away_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=93,
    )

    engine = _engine(match, series, squad)

    assert (keeper.pk, "clean_sheet", False) not in engine, "гол в добавленное время засчитан"
    assert engine == _independent(match, series, squad)
