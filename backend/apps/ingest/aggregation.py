"""Сезонная статистика игроков — агрегацией из событий и заявок.

Источник её не отдаёт вовсе (docs/data-audit.md, раздел 3), поэтому считаем сами.
Нужна для выставления цен игроков на старте серии (§4.1) и для карточки игрока (§2.3).

**Минуты на поле выводятся из замен**, потому что напрямую источник их не даёт
(аудит, поле 3). Правило: игрок стартового состава играет с 0-й минуты, вышедший
на замену — с минуты своего выхода; уходит с поля по своей замене, по красной
карточке или по второй жёлтой, иначе играет до конца матча. Добавленное время
источник не отдаёт, поэтому конец матча — 90-я минута.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from django.db import transaction

from apps.catalog.models import Player
from apps.matches.models import Lineup, Match, MatchEvent
from apps.standings.models import PlayerSeasonStats

FULL_TIME_MINUTE = 90
CLEAN_SHEET_MINUTES = 60

GOAL_TYPES = (MatchEvent.EventType.GOAL, MatchEvent.EventType.PENALTY_GOAL)
DISMISSAL_TYPES = (MatchEvent.EventType.RED_CARD, MatchEvent.EventType.SECOND_YELLOW)
DEFENSIVE_POSITIONS = (Player.Position.GOALKEEPER, Player.Position.DEFENDER)


@dataclass
class PlayerTotals:
    """Накопитель по игроку за сезон."""

    appearances: int = 0
    starts: int = 0
    minutes_played: int = 0
    goals: int = 0
    assists: int = 0
    penalties_scored: int = 0
    yellow_cards: int = 0
    red_cards: int = 0
    clean_sheets: int = 0
    goals_conceded: int = 0
    teams: set[int] = field(default_factory=set)


@dataclass(frozen=True, slots=True)
class OnPitch:
    """Интервал присутствия игрока на поле в минутах матча.

    Интервал полуоткрытый: минута замены принадлежит вышедшему игроку, а не ушедшему.
    Иначе гол в ту же минуту засчитывался бы обоим сразу — и в пропущенные уходящему,
    и вышедшему, искажая статистику, на которой стоят цены игроков (§4.1).
    """

    start: int
    end: int

    @property
    def minutes(self) -> int:
        return max(self.end - self.start, 0)

    def contains(self, minute: int) -> bool:
        if minute < self.start:
            return False
        if self.end >= FULL_TIME_MINUTE:
            # Доиграл до конца: добавленное время источник отдаёт как 90+ (видели 97-ю
            # минуту), и такие события тоже его.
            return True
        return minute < self.end


def live_events(match: Match) -> list[MatchEvent]:
    """События матча без отменённых, одним запросом.

    Раньше каждый вызов дёргал `match.events.filter(...)` мимо prefetch-кеша, и на полном
    сезоне это давало запрос на каждого защитника в каждом матче.

    Публичная, потому что движок начисления очков (`fantasy/scoring.py`) обязан отбрасывать
    отменённые события ровно так же, как сезонная статистика: иначе после отмены гола по VAR
    очки и статистика разошлись бы, а §4.3 ставит метрикой доверия ноль расхождений.
    """
    return [event for event in match.events.all() if not event.is_voided]


def on_pitch_intervals(
    match: Match, events: list[MatchEvent] | None = None, until: int = FULL_TIME_MINUTE
) -> dict[int, OnPitch]:
    """Кто и с какой по какую минуту был на поле.

    Игрок, попавший в заявку, но не вышедший на поле, в результат не попадает: по §4.2
    «вышел на поле» — отдельное событие, и ноль минут не должен выглядеть как участие.

    [until] — минута, до которой матч отыгран. По умолчанию это финальный свисток, и для
    сезонной статистики иначе не бывает: она считается по завершённым матчам. Живому матчу
    движок фэнтези передаёт текущую минуту, иначе на 20-й минуте каждый стартовый выглядел
    бы отыгравшим все девяносто и получал бы «60+» и сухой матч, которые потом исчезли бы.
    """
    ordered = sorted(
        events if events is not None else live_events(match), key=lambda e: (e.minute, e.pk)
    )
    entered: dict[int, int] = {}
    left: dict[int, int] = {}

    for event in ordered:
        if event.event_type == MatchEvent.EventType.SUBSTITUTION:
            left[event.player_id] = event.minute
            if event.related_player_id:
                entered[event.related_player_id] = event.minute
        elif event.event_type in DISMISSAL_TYPES:
            left[event.player_id] = event.minute

    intervals: dict[int, OnPitch] = {}
    for slot in match.lineups.all():
        if slot.is_starter:
            start = 0
        elif slot.player_id in entered:
            start = entered[slot.player_id]
        else:
            continue  # остался на скамейке
        intervals[slot.player_id] = OnPitch(start, min(left.get(slot.player_id, until), until))
    return intervals


def conceded_while_on_pitch(events: list[MatchEvent], slot: Lineup, interval: OnPitch) -> int:
    """Пропущенные мячи, пока игрок был на поле — считаются только соперничьи голы.

    Публичная по той же причине, что и `live_events`: на этом числе стоят сразу два правила
    §4.2 — сухой матч и «каждые два пропущенных», и считать его движок обязан той же
    формулой, что и сезонная статистика.
    """
    conceded = 0
    for event in events:
        if not interval.contains(event.minute):
            continue
        opponent_goal = event.event_type in GOAL_TYPES and event.team_id != slot.team_id
        own_goal = (
            event.event_type == MatchEvent.EventType.OWN_GOAL and event.team_id == slot.team_id
        )
        if opponent_goal or own_goal:
            conceded += 1
    return conceded


def _team_conceded(match: Match, team_id: int) -> int:
    if match.home_team_id == team_id:
        return match.away_score or 0
    return match.home_score or 0


def collect_season_totals(tournament_id: int, season: int) -> dict[int, PlayerTotals]:
    """Пройти по сыгранным матчам сезона и собрать итоги по каждому игроку."""
    totals: dict[int, PlayerTotals] = {}
    matches = (
        Match.objects.filter(
            tournament_id=tournament_id,
            season=season,
            status__in=(Match.Status.FINISHED, Match.Status.TECHNICAL_DEFEAT),
        )
        .prefetch_related("events", "lineups")
        .order_by("round", "pk")
    )

    for match in matches:
        events = live_events(match)
        intervals = on_pitch_intervals(match, events)
        slots = {slot.player_id: slot for slot in match.lineups.all()}

        for player_id, interval in intervals.items():
            slot = slots[player_id]
            entry = totals.setdefault(player_id, PlayerTotals())
            entry.appearances += 1
            entry.starts += int(slot.is_starter)
            entry.minutes_played += interval.minutes
            entry.teams.add(slot.team_id)

            if slot.position in DEFENSIVE_POSITIONS:
                conceded = conceded_while_on_pitch(events, slot, interval)
                entry.goals_conceded += conceded
                if (
                    interval.minutes >= CLEAN_SHEET_MINUTES
                    and _team_conceded(match, slot.team_id) == 0
                ):
                    entry.clean_sheets += 1

        for event in events:
            entry = totals.setdefault(event.player_id, PlayerTotals())
            if event.event_type in GOAL_TYPES:
                entry.goals += 1
                if event.event_type == MatchEvent.EventType.PENALTY_GOAL:
                    entry.penalties_scored += 1
            elif event.event_type == MatchEvent.EventType.YELLOW_CARD:
                entry.yellow_cards += 1
            elif event.event_type in DISMISSAL_TYPES:
                # Вторая жёлтая — тоже удаление. Сколько за него снимать очков, решает
                # заказчик (гейт недели 4); в статистике это красная карточка.
                entry.red_cards += 1
            if event.assist_player_id:
                totals.setdefault(event.assist_player_id, PlayerTotals()).assists += 1

    return totals


@transaction.atomic
def rebuild_player_season_stats(tournament_id: int, season: int) -> int:
    """Перестроить `PlayerSeasonStats` за сезон. Идемпотентно: результат не зависит от
    числа прогонов, потому что считается заново из событий."""
    totals = collect_season_totals(tournament_id, season)
    computed_at = datetime.now(tz=UTC)

    for player_id, entry in totals.items():
        PlayerSeasonStats.objects.update_or_create(
            player_id=player_id,
            tournament_id=tournament_id,
            season=season,
            defaults={
                "team_id": next(iter(entry.teams), None),
                "appearances": entry.appearances,
                "starts": entry.starts,
                "minutes_played": entry.minutes_played,
                "goals": entry.goals,
                "assists": entry.assists,
                "penalties_scored": entry.penalties_scored,
                "yellow_cards": entry.yellow_cards,
                "red_cards": entry.red_cards,
                "clean_sheets": entry.clean_sheets,
                "goals_conceded": entry.goals_conceded,
                "computed_at": computed_at,
            },
        )
    return len(totals)
