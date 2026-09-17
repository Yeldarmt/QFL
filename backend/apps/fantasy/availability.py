"""Готовность игрока к туру: дисквалификация из карточек, сведения источника и правка админа.

Отдельный модуль, а не свойство модели (§11): статус собирается из трёх источников сразу, и
считать его нужно пачкой по всему прайс-листу — запрос на игрока превратил бы витрину выбора
в сотни запросов.

**Отсутствие статуса — это «сведений нет», а не «здоров».** Игрок без отметок и без удалений в
результате не появляется вовсе; витрина обязана показать прочерк. Источник КФФ травм не отдаёт
(`ProviderCapabilities.has_injuries`), и молчание, показанное как здоровье, стоило бы
пользователю очков тура.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import PlayerAvailability
from apps.fantasy.models import FantasyRound, FantasyRoundMatch, FantasySeries
from apps.matches.models import Match, MatchEvent
from apps.providers.factory import get_provider


class Origin(models.TextChoices):
    """Откуда взялся показанный статус.

    Пользователю разница видна: «источник сообщил о травме» и «администратор отметил травму
    вручную» — разные по надёжности утверждения, и §4.3 требует показывать, на чём стоит то,
    что система утверждает об игроке.

    `TextChoices`, а не три строковые константы, хотя полем модели `origin` не является:
    набор закрыт, и `choices` нужны контракту (`config/schema.py`). Перечисление в схеме —
    единственное, что заставляет клиент разбирать значение исчерпывающе: по строке он
    компилируется и с незнакомым кодом, и новый источник статуса всплыл бы у пользователя.
    """

    MANUAL = "manual", "Отметка администратора"
    DERIVED = "derived", "Выведено из протокола"
    SOURCE = "source", "Сведения источника"


@dataclass(frozen=True)
class Availability:
    """Готовность одного игрока к одному туру."""

    status: str
    origin: str
    # Заметка администратора или источника. Внутреннее поле: в публичный контракт не идёт
    # (см. `AvailabilitySerializer`) — это свободный текст о здоровье названного человека,
    # а прайс-лист открыт анонимному клиенту.
    note: str = ""
    # Значение источника, перекрытое ручной отметкой. Хранится и отдаётся рядом с ручным,
    # а не вместо него: администратор правит статус, когда источник ошибся или отстал, и
    # затёртое значение лишило бы разбор возможности показать, что именно он перекрыл.
    source_status: str = ""


def injuries_supported() -> bool:
    """Умеет ли активный источник отдавать травмы (§5.1).

    Витрина обязана спросить об этом прежде, чем показывать пустой статус: при `False`
    пустота означает «мы не знаем», а не «травм нет».
    """
    return get_provider().capabilities.has_injuries


def availability_for_round(
    fantasy_round: FantasyRound, player_ids: list[int] | None = None
) -> dict[int, Availability]:
    """Статусы готовности к туру: `player_id → Availability` — только те, о ком есть что сказать.

    Порядок старшинства — ручная отметка, дисквалификация, источник. Человек перекрывает всё:
    он единственный, кто видит решение КДК и звонит в клуб. Дисквалификация старше сведений
    источника о травме, потому что выводится из протокола матча, а не из чужого фида.

    Статус источника не показывается вовсе, если активный провайдер не объявляет
    `has_injuries`: переключение источника не должно оставлять на витрине отметку, которую
    больше некому подтвердить или снять.
    """
    marks = _marks(player_ids)
    suspended = suspended_player_ids(fantasy_round, player_ids)
    source_trusted = injuries_supported()
    deadline_date = timezone.localdate(fantasy_round.deadline_at)

    statuses: dict[int, Availability] = {}
    for mark in marks:
        if mark.manual_status and (mark.manual_until is None or mark.manual_until >= deadline_date):
            statuses[mark.player_id] = Availability(
                status=mark.manual_status,
                origin=Origin.MANUAL,
                note=mark.manual_note,
                source_status=mark.source_status,
            )
    for player_id in suspended:
        if player_id not in statuses:
            statuses[player_id] = Availability(
                status=PlayerAvailability.Status.SUSPENDED, origin=Origin.DERIVED
            )
    if source_trusted:
        for mark in marks:
            if mark.source_status and mark.player_id not in statuses:
                statuses[mark.player_id] = Availability(
                    status=mark.source_status, origin=Origin.SOURCE, note=mark.source_note
                )
    return statuses


def suspended_player_ids(
    fantasy_round: FantasyRound, player_ids: list[int] | None = None
) -> frozenset[int]:
    """Кто пропускает этот тур из-за удаления — выводится из `MatchEvent`, а не хранится.

    Дисквалификация не может разойтись с протоколом матча, пока считается из него: отменённое
    по VAR удаление (`is_voided`) снимает её тем же пересчётом, что и очки.

    Пропускается ПЕРВЫЙ матч клуба после удаления, а не «следующий тур»: клуб может в туре не
    играть вовсе, а перенесённый матч наказание не отбывает — потому `POSTPONED` из очереди
    исключён. Срок больше одного матча источник не отдаёт (его назначает КДК) и ставится
    ручной отметкой `PlayerAvailability.manual_status`.
    """
    round_match_ids = set(
        FantasyRoundMatch.objects.filter(round=fantasy_round).values_list("match_id", flat=True)
    )
    if not round_match_ids:
        return frozenset()

    series = fantasy_round.series
    cards = MatchEvent.objects.filter(
        event_type__in=MatchEvent.DISMISSAL_TYPES,
        is_voided=False,
        match__tournament_id=series.tournament_id,
        match__season=series.season,
        match__kickoff_at__lt=fantasy_round.deadline_at,
    )
    if player_ids is not None:
        cards = cards.filter(player_id__in=player_ids)

    # Последнее удаление каждого игрока: наказание отбывается за него, а не за первое в сезоне.
    last_card: dict[int, tuple[datetime, int]] = {}
    for player_id, team_id, kickoff in cards.order_by().values_list(
        "player_id", "team_id", "match__kickoff_at"
    ):
        if kickoff is None:
            continue
        if player_id not in last_card or kickoff > last_card[player_id][0]:
            last_card[player_id] = (kickoff, team_id)
    if not last_card:
        return frozenset()

    queue = _match_queue(
        series,
        team_ids={team_id for _, team_id in last_card.values()},
        earliest=min(kickoff for kickoff, _ in last_card.values()),
    )
    return frozenset(
        player_id
        for player_id, (card_kickoff, team_id) in last_card.items()
        if _first_match_after(queue.get(team_id, ()), card_kickoff) in round_match_ids
    )


def _marks(player_ids: list[int] | None) -> list[PlayerAvailability]:
    marks = PlayerAvailability.objects.all()
    if player_ids is not None:
        marks = marks.filter(player_id__in=player_ids)
    return list(marks)


def _match_queue(
    series: FantasySeries, team_ids: set[int], earliest: datetime
) -> dict[int, list[tuple[datetime, int]]]:
    """Очередь матчей каждого клуба после самого раннего из удалений, по времени начала.

    Одним запросом на всех: очередь на клуб означала бы запрос на игрока, ради отказа от
    которого весь модуль и написан.
    """
    queue: dict[int, list[tuple[datetime, int]]] = {}
    rows = (
        Match.objects.filter(
            tournament_id=series.tournament_id, season=series.season, kickoff_at__gt=earliest
        )
        .filter(Q(home_team_id__in=team_ids) | Q(away_team_id__in=team_ids))
        .exclude(status=Match.Status.POSTPONED)
        .order_by("kickoff_at")
        .values_list("id", "home_team_id", "away_team_id", "kickoff_at")
    )
    for match_id, home_id, away_id, kickoff in rows:
        if kickoff is None:
            continue
        for team_id in (home_id, away_id):
            if team_id in team_ids:
                queue.setdefault(team_id, []).append((kickoff, match_id))
    return queue


def _first_match_after(queue: Sequence[tuple[datetime, int]], moment: datetime) -> int | None:
    """Первый матч клуба после удаления — тот единственный, который игрок и пропускает."""
    for kickoff, match_id in queue:
        if kickoff > moment:
            return match_id
    return None
