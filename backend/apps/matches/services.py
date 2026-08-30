"""Календарь сезона: текущий сезон, текущий тур, сводка по турам.

Вынесено из вьюх по §11 («никакой бизнес-логики во вьюхах DRF — сервисы и репозитории»).
Причина не только формальная: логика была продублирована в трёх местах и уже разошлась —
`/standings/` определял сезон по таблице, а `/matches/` и `/config/` по матчам. Задачи
`sync_matches` и `sync_standings` идут независимо, поэтому на границе сезона таблица могла
показать прошлый сезон. Источник правды один — календарь матчей.
"""

from datetime import timedelta
from typing import Any, TypedDict

from django.db.models import Count, Max, Min, Q, QuerySet
from django.utils import timezone

from apps.catalog.models import Player
from apps.matches.models import Match

# Тур считается начавшимся, если его первые матчи уже стартовали или стартуют в этом окне.
CURRENT_ROUND_WINDOW = timedelta(days=3)


class RoundSummary(TypedDict):
    """Сводка по туру для §2.1 («список туров, по умолчанию текущий»)."""

    round: int
    matches: int
    first_kickoff_at: Any
    last_kickoff_at: Any
    finished: int
    is_current: bool


def live_matches() -> QuerySet[Match]:
    """Идущие матчи в порядке начала.

    Одна выборка и для `/matches/live/`, и для `sync_live_matches`: пока их было две,
    расхождение означало бы, что API показывает матч идущим, а синхронизация его не
    забирает (dedup-pass W2).
    """
    return Match.objects.filter(status__in=Match.LIVE_STATUSES).order_by("kickoff_at")


def match_participants(match: Match) -> QuerySet[Player]:
    """Игроки, которых упоминает матч: заявки обеих команд плюс участники событий.

    Событие ссылается на игрока идентификатором, и подписать таймлайн именами клиенту
    иначе нечем. Составом здесь ограничиться нельзя: `resolve_event_player`
    (`apps/ingest/mappers.py`) ищет игрока сначала по идентификатору источника во всём
    справочнике и только потом в заявке матча, поэтому «игрок события всегда в заявке» —
    наблюдаемое совпадение (на сверке тура 22 нарушений не было), а не гарантия. Матч,
    где оно однажды не сработает, покажет событие без имени — ровно тот молчаливый отказ,
    который §11 запрещает.
    """
    return (
        Player.objects.filter(
            Q(lineups__match=match)
            | Q(events__match=match)
            | Q(assists__match=match)
            | Q(related_events__match=match)
        )
        .distinct()
        .order_by("pk")
    )


def current_season() -> int | None:
    """Последний сезон, о котором вообще есть матчи."""
    season: int | None = Match.objects.order_by("-season").values_list("season", flat=True).first()
    return season


def rounds_total(season: int | None) -> int | None:
    if season is None:
        return None
    total: int | None = (
        Match.objects.filter(season=season)
        .order_by("-round")
        .values_list("round", flat=True)
        .first()
    )
    return total


def rounds_summary(season: int | None) -> list[RoundSummary]:
    """Туры сезона с признаком текущего."""
    if season is None:
        return []

    rows = list(
        Match.objects.filter(season=season)
        .values("round")
        .annotate(
            matches=Count("pk"),
            first_kickoff_at=Min("kickoff_at"),
            last_kickoff_at=Max("kickoff_at"),
            finished=Count("pk", filter=Q(status=Match.Status.FINISHED)),
        )
        .order_by("round")
    )
    current = current_round(season)
    return [
        RoundSummary(
            round=int(row["round"]),
            matches=int(row["matches"]),
            first_kickoff_at=row["first_kickoff_at"],
            last_kickoff_at=row["last_kickoff_at"],
            finished=int(row["finished"]),
            is_current=row["round"] == current,
        )
        for row in rows
    ]


def current_round(season: int | None) -> int | None:
    """Самый поздний тур, который уже начался (или начнётся в ближайшие три дня).

    Прежнее правило — «первый тур, где остались несыгранные матчи» — застревало на
    переносах: в сезоне-2026 четыре матча туров 6, 14, 18 и 21 доигрываются осенью
    (сыграно 172 матча из 176). Из-за одного незакрытого тура приложение открывало бы
    его вместо текущего двадцать пятого. Максимум по уже начавшимся турам к переносам
    устойчив: доигровка старого тура не тянет календарь назад.
    """
    if season is None:
        return None

    started = (
        Match.objects.filter(season=season, kickoff_at__lte=timezone.now() + CURRENT_ROUND_WINDOW)
        .order_by("-round")
        .values_list("round", flat=True)
        .first()
    )
    if started is not None:
        return int(started)

    # Сезон ещё не начался — текущим считается первый тур календаря.
    upcoming: int | None = (
        Match.objects.filter(season=season)
        .order_by("round")
        .values_list("round", flat=True)
        .first()
    )
    return int(upcoming) if upcoming is not None else None
