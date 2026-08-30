"""Критерии приёмки этапа 4 недели 4: капитан, автозамены и заморозка состава (§4.1).

Составы здесь настоящие — одиннадцать по схеме и четыре на скамейке: автозамена проверяет
схему всей одиннадцатки, и на составе из двух игроков этот класс правил не проверяется вовсе.

Кто вышел на поле, задаётся заявкой на матч: игрок, добавленный со `starter=False`, остался
в запасе клуба и на поле не появился — именно это §4.1 называет «не сыграл ни минуты».
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.catalog.models import Player, Team
from apps.fantasy.lineup import (
    FormationError,
    RoundLockedError,
    assert_round_open,
    set_squad,
)
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
)
from apps.fantasy.recalculation import recalculate_round
from apps.matches.models import Match
from tests.conftest import Squad

# Схема стартовой одиннадцатки, законная по §4.1: 1 вратарь, 4 защитника, 4 полузащитника,
# 2 нападающих. Скамейка — по одному на линию, как в FPL.
STARTING_SCHEME = (
    Player.Position.GOALKEEPER,
    *(Player.Position.DEFENDER,) * 4,
    *(Player.Position.MIDFIELDER,) * 4,
    *(Player.Position.FORWARD,) * 2,
)
BENCH_SCHEME = (
    Player.Position.GOALKEEPER,
    Player.Position.DEFENDER,
    Player.Position.MIDFIELDER,
    Player.Position.FORWARD,
)


def _fifteen(
    squad: Squad,
    team: Team,
    *,
    absent_starters: tuple[int, ...] = (),
    absent_bench: tuple[int, ...] = (),
) -> tuple[list[Player], list[Player]]:
    """Пятнадцать игроков состава; индексы в `absent_*` на поле не выходят."""
    starters = [
        squad.add(team, position, starter=index not in absent_starters)
        for index, position in enumerate(STARTING_SCHEME)
    ]
    bench = [
        squad.add(team, position, starter=index not in absent_bench)
        for index, position in enumerate(BENCH_SCHEME)
    ]
    return starters, bench


def _points_of(fantasy_round: FantasyRound, team: Any, player: Player) -> int:
    from apps.fantasy.models import FantasyPointsEntry

    return sum(
        FantasyPointsEntry.objects.filter(
            round=fantasy_round, team=team, player=player, is_voided=False
        ).values_list("points", flat=True)
    )


@pytest.mark.django_db
def test_captain_points_are_doubled(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: очки капитана идут в итог дважды, а `points` остаются заработанным."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team)
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert score.total == score.points + _points_of(fantasy_round, team, starters[5])


@pytest.mark.django_db
def test_vice_captain_takes_over_when_captain_did_not_play(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: капитан не вышел на поле — удвоение перешло вице-капитану."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(5,))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    vice_points = _points_of(fantasy_round, team, starters[6])
    assert vice_points > 0
    assert score.total == score.points + vice_points


@pytest.mark.django_db
def test_no_doubling_when_neither_captain_nor_vice_played(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Оба с повязкой остались вне поля — удваивать нечего, а не «удвоить кого-нибудь»."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(5, 6))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert score.total == score.points


@pytest.mark.django_db
def test_absent_starter_is_replaced_by_the_first_suitable_bench_player(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: не вышедшего заменяет первый подходящий со скамейки в порядке пользователя.

    Первый на скамейке — вратарь, и он не подходит: одиннадцатка осталась бы с двумя
    вратарями. Выходит второй, защитник, — и его очки идут в зачёт, а очки несыгравшего нет.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(1,))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[0], vice_captain=starters[6]
    )

    result = recalculate_round(fantasy_round)

    assert result.substitutions == 1  # число автозамен доезжает до лога задачи
    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    counted = sum(
        _points_of(fantasy_round, team, player) for player in [*starters[2:], starters[0], bench[1]]
    )
    assert score.points == counted
    assert _points_of(fantasy_round, team, bench[1]) > 0
    assert _points_of(fantasy_round, team, starters[1]) == 0


@pytest.mark.django_db
def test_autosub_that_breaks_the_formation_is_not_made(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Замена, ломающая схему, не делается: вратаря заменяет только вратарь.

    Стартовый вратарь не вышел, вратарь скамейки — тоже. Полевой на его место встать не
    может: одиннадцатка осталась бы без вратаря вовсе, а §4.1 требует ровно одного.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(0,), absent_bench=(0,))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    recalculate_round(fantasy_round)

    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    # Защитник скамейки очки заработал, но в зачёт не попал: выйти ему некуда.
    assert _points_of(fantasy_round, team, bench[1]) > 0
    assert score.points == sum(_points_of(fantasy_round, team, player) for player in starters)


@pytest.mark.django_db
def test_live_round_keeps_the_squad_as_it_was_set(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Пока тур идёт, автозамен нет: игрок ещё может выйти на замену (решение kickoff)."""
    match.status = Match.Status.LIVE
    match.minute = 70
    match.save(update_fields=["status", "minute"])
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(1,))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    result = recalculate_round(fantasy_round)

    assert result.status == FantasyRound.Status.LIVE
    score = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
    assert _points_of(fantasy_round, team, bench[1]) > 0  # очки скамейке начислены
    assert score.points == sum(_points_of(fantasy_round, team, player) for player in starters)


@pytest.mark.django_db
def test_three_runs_with_autosubs_change_nothing(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.3: автозамены и капитан не должны накапливаться от запуска к запуску."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters, bench = _fifteen(squad, home_team, absent_starters=(1, 9))
    team = fantasy_team_factory(
        fantasy_round, tuple(starters), tuple(bench), captain=starters[5], vice_captain=starters[6]
    )

    recalculate_round(fantasy_round)
    first = FantasyRoundScore.objects.get(round=fantasy_round, team=team)

    for _ in range(2):
        assert recalculate_round(fantasy_round).changed == {}
        again = FantasyRoundScore.objects.get(round=fantasy_round, team=team)
        assert (again.points, again.total) == (first.points, first.total)


@pytest.mark.django_db
def test_squad_is_frozen_after_the_deadline(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: после дедлайна правки состава отклоняются бэкендом, а не клиентом."""
    starters, bench = _fifteen(squad, home_team)
    team = fantasy_team_factory(fantasy_round, tuple(starters), tuple(bench))
    picks: dict[str, Any] = {
        "starters": [player.pk for player in starters],
        "bench": [player.pk for player in bench],
        "captain_id": starters[5].pk,
        "vice_captain_id": starters[6].pk,
    }

    fantasy_round.deadline_at = timezone.now() + timedelta(hours=1)
    fantasy_round.save(update_fields=["deadline_at"])
    set_squad(team, fantasy_round, **picks)

    fantasy_round.deadline_at = timezone.now() - timedelta(minutes=1)
    fantasy_round.save(update_fields=["deadline_at"])
    with pytest.raises(RoundLockedError):
        set_squad(team, fantasy_round, **picks)


@pytest.mark.django_db
def test_locked_round_rejects_edits_even_before_its_deadline(
    fantasy_round: FantasyRound,
) -> None:
    """Статус тоже закрывает состав: тур заморожен администратором раньше дедлайна."""
    fantasy_round.deadline_at = timezone.now() + timedelta(days=1)
    fantasy_round.status = FantasyRound.Status.LOCKED
    fantasy_round.save(update_fields=["deadline_at", "status"])

    with pytest.raises(RoundLockedError):
        assert_round_open(fantasy_round)


@pytest.mark.django_db
def test_starting_eleven_that_breaks_the_scheme_is_rejected(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Валидация схемы на бэкенде: два вратаря в старте — не состав (§4.1, §11)."""
    starters, bench = _fifteen(squad, home_team)
    team = fantasy_team_factory(fantasy_round, tuple(starters), tuple(bench))
    fantasy_round.deadline_at = timezone.now() + timedelta(hours=1)
    fantasy_round.save(update_fields=["deadline_at"])

    with pytest.raises(FormationError):
        set_squad(
            team,
            fantasy_round,
            # Вратарь скамейки встаёт на место защитника: вратарей двое, защитников трое.
            starters=[starters[0].pk, bench[0].pk, *[player.pk for player in starters[2:]]],
            bench=[starters[1].pk, *[player.pk for player in bench[1:]]],
            captain_id=starters[5].pk,
            vice_captain_id=starters[6].pk,
        )


@pytest.mark.django_db
def test_captain_must_be_in_the_starting_eleven(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Повязка на игроке скамейки — та же ошибка состава, что и лишний вратарь."""
    starters, bench = _fifteen(squad, home_team)
    team = fantasy_team_factory(fantasy_round, tuple(starters), tuple(bench))
    fantasy_round.deadline_at = timezone.now() + timedelta(hours=1)
    fantasy_round.save(update_fields=["deadline_at"])

    with pytest.raises(FormationError):
        set_squad(
            team,
            fantasy_round,
            starters=[player.pk for player in starters],
            bench=[player.pk for player in bench],
            captain_id=bench[0].pk,
            vice_captain_id=starters[6].pk,
        )


@pytest.mark.django_db
def test_set_squad_writes_bench_order_in_the_given_order(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Порядок скамейки — тот, что прислал пользователь: от него зависит автозамена."""
    starters, bench = _fifteen(squad, home_team)
    team = fantasy_team_factory(fantasy_round, tuple(starters), tuple(bench))
    fantasy_round.deadline_at = timezone.now() + timedelta(hours=1)
    fantasy_round.save(update_fields=["deadline_at"])
    order = [bench[2], bench[0], bench[3], bench[1]]

    set_squad(
        team,
        fantasy_round,
        starters=[player.pk for player in starters],
        bench=[player.pk for player in order],
        captain_id=starters[5].pk,
        vice_captain_id=starters[6].pk,
    )

    rows = FantasySquad.objects.filter(team=team, round=fantasy_round, is_starter=False)
    assert {row.player_id: row.bench_order for row in rows} == {
        player.pk: index for index, player in enumerate(order, start=1)
    }


@pytest.mark.django_db
def test_deadline_datetime_is_stored_in_utc(fantasy_round: FantasyRound) -> None:
    """Дедлайн хранится с таймзоной: Asia/Almaty — часовой пояс показа, а не хранения."""
    assert fantasy_round.deadline_at.tzinfo is not None
    assert fantasy_round.deadline_at == datetime(2026, 8, 29, 12, 0, tzinfo=UTC)
