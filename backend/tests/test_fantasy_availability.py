"""Критерии приёмки этапа 4 недели 8: статус готовности игрока к туру.

Здесь проверяется ровно то, чем статус отличается от очков: он собирается из трёх источников
сразу — протокола матча, фида и решения человека, — и молчание всех трёх обязано остаться
молчанием, а не превратиться в «здоров».
"""

from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any

import pytest
from django.db.utils import IntegrityError

from apps.catalog.models import Player, PlayerAvailability, Team, Tournament
from apps.fantasy.availability import (
    Origin,
    availability_for_round,
    injuries_supported,
    suspended_player_ids,
)
from apps.fantasy.models import FantasyRound, FantasyRoundMatch, FantasySeries
from apps.matches.models import Match, MatchEvent
from apps.providers.capabilities import ALL_CAPABILITIES

pytestmark = pytest.mark.django_db

Status = PlayerAvailability.Status


@pytest.fixture
def next_round(series: FantasySeries) -> FantasyRound:
    return FantasyRound.objects.create(
        series=series, round=24, deadline_at=datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
    )


@pytest.fixture
def next_match(tournament: Tournament, home_team: Team, next_round: FantasyRound) -> Match:
    """Следующий матч клуба — тот единственный, который дисквалифицированный и пропускает."""
    match = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=24,
        home_team=home_team,
        away_team=Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol"),
        kickoff_at=datetime(2026, 9, 5, 13, 0, tzinfo=UTC),
        status=Match.Status.SCHEDULED,
    )
    FantasyRoundMatch.objects.create(round=next_round, match=match)
    return match


@pytest.fixture
def player(home_team: Team) -> Player:
    return Player.objects.create(
        first_name="Ойва",
        last_name="Юккола",
        position=Player.Position.DEFENDER,
        jersey_number=4,
        team=home_team,
    )


def _sending_off(
    match: Match, team: Team, player: Player, event_type: str, *, voided: bool = False
) -> MatchEvent:
    return MatchEvent.objects.create(
        match=match,
        team=team,
        player=player,
        event_type=event_type,
        minute=62,
        is_voided=voided,
    )


@pytest.mark.parametrize(
    "event_type", [MatchEvent.EventType.RED_CARD, MatchEvent.EventType.SECOND_YELLOW]
)
def test_sending_off_makes_the_player_miss_the_next_round(
    match: Match,
    home_team: Team,
    player: Player,
    next_round: FantasyRound,
    next_match: Match,
    event_type: str,
) -> None:
    """Удалённый в прошлом туре помечен пропускающим следующий.

    Вторая жёлтая проверяется наравне с красной: источник отдаёт её отдельным событием, а не
    парой «жёлтая + красная» (аудит недели 2), и набор из одной красной пропустил бы
    четырнадцать дисквалификаций за сезон молча.
    """
    _sending_off(match, home_team, player, event_type)

    assert suspended_player_ids(next_round) == frozenset({player.pk})
    status = availability_for_round(next_round)[player.pk]
    assert (status.status, status.origin) == (Status.SUSPENDED, Origin.DERIVED)


def test_voided_sending_off_does_not_suspend(
    match: Match, home_team: Team, player: Player, next_round: FantasyRound, next_match: Match
) -> None:
    """Отменённое по VAR удаление снимает и дисквалификацию — тем же признаком, что и очки."""
    _sending_off(match, home_team, player, MatchEvent.EventType.RED_CARD, voided=True)

    assert suspended_player_ids(next_round) == frozenset()
    assert availability_for_round(next_round) == {}


def test_postponed_match_does_not_serve_the_suspension(
    tournament: Tournament,
    match: Match,
    home_team: Team,
    away_team: Team,
    player: Player,
    next_round: FantasyRound,
    next_match: Match,
) -> None:
    """Перенесённый матч наказание не отбывает: игрок пропускает следующий СЫГРАННЫЙ.

    Без этого дисквалификация исчезала бы сама собой — матч, который не состоялся, «засчитал»
    бы пропуск, и игрок вышел бы на поле с непогашенным наказанием.
    """
    Match.objects.create(
        tournament=tournament,
        season=2026,
        round=24,
        home_team=home_team,
        away_team=away_team,
        kickoff_at=datetime(2026, 9, 1, 13, 0, tzinfo=UTC),
        status=Match.Status.POSTPONED,
    )
    _sending_off(match, home_team, player, MatchEvent.EventType.RED_CARD)

    assert suspended_player_ids(next_round) == frozenset({player.pk})


def test_player_without_marks_and_cards_has_no_status(
    player: Player, next_round: FantasyRound, next_match: Match
) -> None:
    """Ни отметок, ни удалений — статуса нет вовсе, и это не «здоров».

    Строки в ответе нет по той же причине, по какой её нет у не игравшего в `points_by_player`:
    витрина обязана показать прочерк, а не утверждение, которого никто не делал.
    """
    assert availability_for_round(next_round) == {}


def test_source_status_is_not_shown_while_the_provider_cannot_supply_injuries(
    player: Player, next_round: FantasyRound, next_match: Match
) -> None:
    """Источник не объявляет травмы — его отметка не показывается, и пустота не значит «здоров».

    Активный источник КФФ травм не отдаёт (`has_injuries=False`), поэтому оставшаяся от
    другого провайдера отметка на витрине — обещание, которое некому ни подтвердить, ни снять.
    """
    PlayerAvailability.objects.create(player=player, source_status=Status.INJURED)

    assert injuries_supported() is False
    assert availability_for_round(next_round) == {}


def test_source_status_is_shown_when_the_provider_declares_injuries(
    player: Player, next_round: FantasyRound, next_match: Match, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Шов под будущий источник травм: объявил возможность — отметка доезжает до витрины.

    Провайдер подменяется, потому что ни один существующий травм не отдаёт: приём — отдельная
    работа, когда источник назван (решение kickoff этапа 4).
    """
    PlayerAvailability.objects.create(
        player=player, source_status=Status.INJURED, source_note="Голеностоп"
    )
    _with_injury_source(monkeypatch)

    status = availability_for_round(next_round)[player.pk]
    assert (status.status, status.origin, status.note) == (
        Status.INJURED,
        Origin.SOURCE,
        "Голеностоп",
    )


def test_manual_mark_overrides_the_source_and_keeps_it(
    player: Player, next_round: FantasyRound, next_match: Match, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Перекрытое значение источника сохранено рядом с ручным, а не затёрто им."""
    PlayerAvailability.objects.create(
        player=player,
        source_status=Status.INJURED,
        manual_status=Status.FIT,
        manual_note="Клуб подтвердил, что играет",
    )
    _with_injury_source(monkeypatch)

    status = availability_for_round(next_round)[player.pk]
    assert (status.status, status.origin) == (Status.FIT, Origin.MANUAL)
    assert status.source_status == Status.INJURED


def test_manual_mark_outranks_the_derived_suspension(
    match: Match, home_team: Team, player: Player, next_round: FantasyRound, next_match: Match
) -> None:
    """Человек перекрывает вывод из карточек: он один видит решение КДК."""
    _sending_off(match, home_team, player, MatchEvent.EventType.RED_CARD)
    PlayerAvailability.objects.create(player=player, manual_status=Status.FIT)

    status = availability_for_round(next_round)[player.pk]
    assert (status.status, status.origin) == (Status.FIT, Origin.MANUAL)


def test_manual_mark_expires_with_its_own_date(
    series: FantasySeries, player: Player, next_round: FantasyRound, next_match: Match
) -> None:
    """Срок бана длиннее одного матча ставится датой и сам кончается.

    Источник отдаёт факт удаления, но не решение КДК: трёхматчевый бан без ручного срока
    показался бы пропуском одного тура, и пользователь собрал бы состав на игрока, которого
    на поле не будет.
    """
    PlayerAvailability.objects.create(
        player=player, manual_status=Status.SUSPENDED, manual_until=date(2026, 9, 5)
    )
    after = FantasyRound.objects.create(
        series=series, round=25, deadline_at=datetime(2026, 9, 12, 12, 0, tzinfo=UTC)
    )

    assert availability_for_round(next_round)[player.pk].status == Status.SUSPENDED
    assert availability_for_round(after) == {}


def test_manual_deadline_without_status_is_rejected(player: Player) -> None:
    """Срок без отметки — висящая дата: она обещает конец тому, чего нет."""
    with pytest.raises(IntegrityError):
        PlayerAvailability.objects.create(player=player, manual_until=date(2026, 9, 5))


def test_availability_does_not_cost_a_query_per_player(
    match: Match,
    home_team: Team,
    next_round: FantasyRound,
    next_match: Match,
    series_roster: dict[str, list[Player]],
    django_assert_max_num_queries: Any,
) -> None:
    """Цена не растёт по числу игроков — иначе прайс-лист превратится в сотни запросов.

    Тур перечитывается из базы, а не берётся из фикстуры: у фикстуры серия уже в кеше связей,
    и бюджет вышел бы на один запрос меньше, чем у витрины, которая тур тоже читает запросом.
    """
    roster = [player for line in series_roster.values() for player in line]
    for carded in roster[:6]:
        _sending_off(match, home_team, carded, MatchEvent.EventType.RED_CARD)
    for marked in roster[6:12]:
        PlayerAvailability.objects.create(player=marked, manual_status=Status.INJURED)

    fresh_round = FantasyRound.objects.get(pk=next_round.pk)
    with django_assert_max_num_queries(5):
        statuses = availability_for_round(fresh_round)
    assert len(statuses) == 12


def _with_injury_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Активный провайдер, объявляющий травмы: такого источника у проекта пока нет."""

    class _Stub:
        capabilities = replace(ALL_CAPABILITIES, has_injuries=True)

    monkeypatch.setattr("apps.fantasy.availability.get_provider", lambda: _Stub())
