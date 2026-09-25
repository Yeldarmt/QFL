"""Критерии приёмки этапа 1 недели 12: клуб болельщика замораживается в итоге тура.

Снимок клуба — основание всей битвы клубов, и проверяется он поэтому не «строка завелась», а
по свойству, ради которого заводился: сыгранный тур остаётся за тем клубом, за который
человек болел В ТОМ туре, что бы он ни выбрал потом.

Момент снимка — дедлайн (решение kickoff этапа 1, уточнённое на stage-check), и это здесь
проверяется прямо: до дедлайна не заморожено ничего, после — не меняется ничего. Заморозка
живёт в `_lock_round` рядом с переносом составов именно потому, что строки итога на дедлайне
ещё не существует: она появляется от начислений, то есть часом позже, уже по ходу матчей.
"""

from datetime import timedelta
from typing import Any

import pytest
from django.utils import timezone

from apps.catalog.models import Team
from apps.fantasy.models import FantasyRound, FantasyRoundFan, FantasySeries
from apps.fantasy.schedule import lock_due_rounds


@pytest.fixture
def due_round(series: FantasySeries) -> FantasyRound:
    """Тур впереди: дедлайн ему двигает сам тест, уже после того, как заведены команды.

    Порядок здесь не косметика. Снимок берёт команды, существовавшие на дедлайне, поэтому
    команда, заведённая в тесте раньше дедлайна, — это и есть нормальный болельщик, а
    заведённая позже — тот самый опоздавший, которого в туре быть не должно.
    """
    return FantasyRound.objects.create(
        series=series, round=26, deadline_at=timezone.now() + timedelta(days=1)
    )


def _deadline_passes(fantasy_round: FantasyRound) -> None:
    fantasy_round.deadline_at = timezone.now()
    fantasy_round.save(update_fields=["deadline_at"])


def _club_of(team: Any, fantasy_round: FantasyRound) -> Any:
    return FantasyRoundFan.objects.get(team=team, round=fantasy_round).club_id


@pytest.mark.django_db
def test_the_deadline_remembers_who_supported_whom(
    due_round: FantasyRound, home_team: Team, away_team: Team, fantasy_team_factory: Any
) -> None:
    """WHEN дедлайн прошёл THEN у каждой команды серии записан клуб её владельца."""
    first = fantasy_team_factory(due_round, ())
    first.user.favorite_team = home_team
    first.user.save(update_fields=["favorite_team"])
    second = fantasy_team_factory(due_round, ())
    second.user.favorite_team = away_team
    second.user.save(update_fields=["favorite_team"])
    _deadline_passes(due_round)

    locks = lock_due_rounds()

    assert locks[0].fans_frozen == 2
    assert _club_of(first, due_round) == home_team.pk
    assert _club_of(second, due_round) == away_team.pk


@pytest.mark.django_db
def test_changing_the_favorite_club_leaves_the_locked_round_alone(
    due_round: FantasyRound, home_team: Team, away_team: Team, fantasy_team_factory: Any
) -> None:
    """WHEN человек сменил клуб после дедлайна THEN тур остался за прежним клубом.

    Второй проход заморозки прогоняется намеренно: снимок обязан пережить повторный запуск
    задачи, иначе он перестал бы быть снимком на первом же перезапуске воркера.
    """
    fan = fantasy_team_factory(due_round, ())
    fan.user.favorite_team = home_team
    fan.user.save(update_fields=["favorite_team"])
    _deadline_passes(due_round)
    lock_due_rounds()

    fan.user.favorite_team = away_team
    fan.user.save(update_fields=["favorite_team"])
    lock_due_rounds()

    assert _club_of(fan, due_round) == home_team.pk
    assert FantasyRoundFan.objects.filter(team=fan, round=due_round).count() == 1


@pytest.mark.django_db
def test_a_fan_without_a_club_is_frozen_without_one(
    due_round: FantasyRound, home_team: Team, fantasy_team_factory: Any
) -> None:
    """WHEN любимого клуба нет THEN снимок записывается без клуба, и это не отказ.

    Выбранный позже клуб в этот тур уже не попадает — иначе «без клуба» было бы не решением,
    а отложенной записью, и человек задним числом приносил бы очки клубу, за который в туре
    не болел.
    """
    fan = fantasy_team_factory(due_round, ())
    _deadline_passes(due_round)

    lock_due_rounds()

    assert _club_of(fan, due_round) is None

    fan.user.favorite_team = home_team
    fan.user.save(update_fields=["favorite_team"])
    lock_due_rounds()

    assert _club_of(fan, due_round) is None


@pytest.mark.django_db
def test_nothing_is_frozen_before_the_deadline(
    series: FantasySeries, home_team: Team, fantasy_team_factory: Any
) -> None:
    """До дедлайна состав болельщиков клуба ещё вправе меняться — снимка не существует."""
    upcoming = FantasyRound.objects.create(
        series=series, round=27, deadline_at=timezone.now() + timedelta(days=1)
    )
    fan = fantasy_team_factory(upcoming, ())
    fan.user.favorite_team = home_team
    fan.user.save(update_fields=["favorite_team"])

    lock_due_rounds()

    assert not FantasyRoundFan.objects.filter(round=upcoming).exists()


@pytest.mark.django_db
def test_a_team_created_after_the_deadline_is_not_in_the_round(
    due_round: FantasyRound, home_team: Team, fantasy_team_factory: Any
) -> None:
    """Команда, заведённая после дедлайна, в туре не играет — и в битве клубов её нет.

    Команда заводится ДО прохода заморозки, а не после: завести её можно в любую секунду
    (`teams.create_team` с дедлайном не связан), а проход задачи может и опоздать на минуту,
    и на перезапуск воркера. Снимок обязан зависеть от дедлайна, а не от того, когда задача
    успела пробежать, — иначе опоздавший попал бы в счёт болельщиков клуба за тур, в котором
    ему даже состав не записать.

    Отсутствие строки и пустой клуб в строке — разные вещи: первое означает «этой команды
    в туре не было», второе — «болельщиком себя не объявил».
    """
    early = fantasy_team_factory(due_round, ())
    early.user.favorite_team = home_team
    early.user.save(update_fields=["favorite_team"])
    _deadline_passes(due_round)

    late = fantasy_team_factory(due_round, ())
    late.user.favorite_team = home_team
    late.user.save(update_fields=["favorite_team"])
    lock_due_rounds()

    assert _club_of(early, due_round) == home_team.pk
    assert not FantasyRoundFan.objects.filter(team=late).exists()
