"""Критерии приёмки этапа 4 недели 4: дедлайны туров и раскладка серии (§4.1).

Все сценарии здесь — с живого календаря сезона-2026, а не выдуманные. Тур с матчем,
сыгранным за четыре месяца до остальных (тур 25), тур, который идёт прямо сейчас (тур 24),
и тур, играющийся позже следующих по номеру (тур 23), — это три случая, на которых
буквальное чтение §4.1 ломается, и каждый из них проверяется отдельно.
"""

from datetime import datetime, timedelta
from typing import Any

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundMatch,
    FantasySeries,
    FantasySquad,
)
from apps.fantasy.schedule import DEADLINE_LEAD, lock_due_rounds, setup_series_rounds
from apps.matches.models import Match
from tests.conftest import Squad


def _match(
    tournament: Tournament,
    *,
    round_number: int,
    kickoff: datetime,
    status: str = Match.Status.SCHEDULED,
) -> Match:
    """Матч со своей парой клубов: пара «клуб — клуб» в одном туре уникальна в базе."""
    clubs = [
        Team.objects.create(
            name_kk=f"Клуб {index}", name_ru=f"Клуб {index}", name_en=f"Club {index}"
        )
        for index in (Team.objects.count() + 1, Team.objects.count() + 2)
    ]
    return Match.objects.create(
        tournament=tournament,
        season=2026,
        round=round_number,
        home_team=clubs[0],
        away_team=clubs[1],
        kickoff_at=kickoff,
        status=status,
    )


@pytest.mark.django_db
def test_deadline_is_an_hour_before_the_first_unplayed_match(
    tournament: Tournament, series: FantasySeries
) -> None:
    """§4.1 на данных тура 25: матч, сыгранный в апреле, дедлайн сентябрьского тура не двигает."""
    now = timezone.now()
    _match(
        tournament,
        round_number=25,
        kickoff=now - timedelta(days=140),
        status=Match.Status.FINISHED,
    )
    first_kickoff = now + timedelta(days=6)
    _match(tournament, round_number=25, kickoff=first_kickoff)
    _match(tournament, round_number=25, kickoff=now + timedelta(days=7))

    schedule = setup_series_rounds(series, now)

    created = FantasyRound.objects.get(series=series, round=25)
    assert created.deadline_at == first_kickoff - DEADLINE_LEAD
    assert created.deadline_at > now
    assert [plan.round for plan in schedule.rounds] == [25]


@pytest.mark.django_db
def test_round_that_has_already_started_does_not_enter_the_series(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Тур 24: половина матчей сыграна вчера, остальные завтра — состав на него уже поздно."""
    now = timezone.now()
    _match(
        tournament,
        round_number=24,
        kickoff=now - timedelta(days=1),
        status=Match.Status.FINISHED,
    )
    _match(tournament, round_number=24, kickoff=now + timedelta(days=1))

    schedule = setup_series_rounds(series, now)

    assert not FantasyRound.objects.filter(series=series, round=24).exists()
    skipped = next(plan for plan in schedule.plans if plan.round == 24)
    assert "уже идёт" in skipped.skipped


@pytest.mark.django_db
def test_rounds_are_ordered_by_deadline_not_by_number(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Тур 23 играется 16 октября, между турами 28 и 29: порядок серии — по дедлайну."""
    now = timezone.now()
    _match(tournament, round_number=23, kickoff=now + timedelta(days=40))
    _match(tournament, round_number=26, kickoff=now + timedelta(days=10))
    _match(tournament, round_number=28, kickoff=now + timedelta(days=30))

    schedule = setup_series_rounds(series, now)

    assert [plan.round for plan in schedule.rounds] == [26, 28, 23]


@pytest.mark.django_db
def test_match_starting_before_the_deadline_is_not_bound_to_the_round(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Сыгранный до дедлайна матч очков тура не приносит: его результат известен заранее."""
    now = timezone.now()
    old = _match(
        tournament,
        round_number=25,
        kickoff=now - timedelta(days=140),
        status=Match.Status.FINISHED,
    )
    fresh = _match(tournament, round_number=25, kickoff=now + timedelta(days=6))

    setup_series_rounds(series, now)

    bound = set(FantasyRoundMatch.objects.values_list("match_id", flat=True))
    assert bound == {fresh.pk}
    assert old.pk not in bound


@pytest.mark.django_db
def test_setup_is_idempotent_and_keeps_manual_binding(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Повторный запуск не плодит дублей и не отменяет перенос матча администратором."""
    now = timezone.now()
    _match(tournament, round_number=26, kickoff=now + timedelta(days=10))
    moved = _match(tournament, round_number=27, kickoff=now + timedelta(days=17))

    setup_series_rounds(series, now)
    target = FantasyRound.objects.get(series=series, round=26)
    link = FantasyRoundMatch.objects.get(match=moved)
    link.round = target
    link.save()

    setup_series_rounds(series, now)

    assert FantasyRoundMatch.objects.count() == 2
    assert FantasyRoundMatch.objects.get(match=moved).round_id == target.pk


@pytest.mark.django_db
def test_matches_of_foreign_rounds_inside_the_window_are_reported(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Доигровка чужого тура внутри окна серии очков не приносит — о ней сказано вслух (§11)."""
    now = timezone.now()
    _match(tournament, round_number=26, kickoff=now + timedelta(days=10))
    _match(tournament, round_number=28, kickoff=now + timedelta(days=30))
    postponed = _match(tournament, round_number=14, kickoff=now + timedelta(days=20))

    schedule = setup_series_rounds(series, now)

    assert [match.pk for match in schedule.foreign_matches] == [postponed.pk]
    assert not FantasyRoundMatch.objects.filter(match=postponed).exists()

    # Матч сыгран, а привязки так и нет: именно теперь очки потеряны по-настоящему, и
    # предупреждение обязано остаться. По статусу оно исчезло бы ровно в этот момент.
    postponed.status = Match.Status.FINISHED
    postponed.save(update_fields=["status"])
    assert [match.pk for match in setup_series_rounds(series, now).foreign_matches] == [
        postponed.pk
    ]

    # Администратор перенёс матч в тур серии — требовать сделанного команда перестаёт.
    FantasyRoundMatch.objects.create(
        round=FantasyRound.objects.get(series=series, round=26), match=postponed
    )
    assert setup_series_rounds(series, now).foreign_matches == []


@pytest.mark.django_db
def test_one_match_cannot_be_bound_to_two_rounds_of_one_series(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Матч, посчитанный дважды, удвоил бы очки владельцу: это ловит база, а не сервис."""
    now = timezone.now()
    match = _match(tournament, round_number=26, kickoff=now + timedelta(days=10))
    setup_series_rounds(series, now)
    other = FantasyRound.objects.create(
        series=series, round=29, deadline_at=now + timedelta(days=20)
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        FantasyRoundMatch.objects.create(round=other, match=match)


@pytest.mark.django_db
def test_deadline_follows_the_calendar_until_the_round_locks(
    tournament: Tournament, series: FantasySeries
) -> None:
    """Матч перенесли — дедлайн уехал за ним. После заморозки дедлайн уже не пересчитывается."""
    now = timezone.now()
    match = _match(tournament, round_number=26, kickoff=now + timedelta(days=3))
    setup_series_rounds(series, now)

    moved_kickoff = now + timedelta(days=5)
    match.kickoff_at = moved_kickoff
    match.save(update_fields=["kickoff_at"])
    lock_due_rounds(now)

    fantasy_round = FantasyRound.objects.get(series=series, round=26)
    assert fantasy_round.deadline_at == moved_kickoff - DEADLINE_LEAD
    assert fantasy_round.status == FantasyRound.Status.UPCOMING

    lock_due_rounds(fantasy_round.deadline_at + timedelta(minutes=1))

    fantasy_round.refresh_from_db()
    assert fantasy_round.status == FantasyRound.Status.LOCKED


@pytest.mark.django_db
def test_lock_carries_the_previous_squad_over_and_keeps_a_fresh_one(
    tournament: Tournament,
    series: FantasySeries,
    squad: Squad,
    match: Match,
    home_team: Team,
    away_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Пользователь, не менявший состав, играет прежним; выставленный вручную не затирается."""
    now = timezone.now()
    played = FantasyRound.objects.create(
        series=series,
        round=25,
        deadline_at=now - timedelta(days=7),
        status=FantasyRound.Status.PROVISIONAL,
    )
    upcoming = FantasyRound.objects.create(
        series=series, round=26, deadline_at=now - timedelta(minutes=1)
    )
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    striker = squad.add(away_team, Player.Position.FORWARD)
    lazy = fantasy_team_factory(played, (keeper,), (striker,), name="Ұйқыдағы")
    active = fantasy_team_factory(played, (keeper,), (striker,), name="Белсенді")
    FantasySquad.objects.create(team=active, round=upcoming, player=striker, is_starter=True)

    locks = lock_due_rounds(now)

    assert [lock.locked for lock in locks] == [True]
    assert locks[0].carried_over == 1
    assert set(
        FantasySquad.objects.filter(round=upcoming, team=lazy).values_list("player_id", flat=True)
    ) == {keeper.pk, striker.pk}
    assert list(
        FantasySquad.objects.filter(round=upcoming, team=active).values_list("player_id", flat=True)
    ) == [striker.pk]
