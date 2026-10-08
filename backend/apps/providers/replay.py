"""Проигрыватель туров: повтор протоколов туров 1–2 с множителем скорости.

Нужен закрытому тесту на устройствах: протоколы есть только у сыгранных туров 1–2, а
тестерам нужен тур, который идёт у них на глазах — дедлайн, live, голы, автозамены. Проигрыватель
отдаёт те же фикстуры, что `MockProvider`, но в состоянии на «виртуальную минуту»: матч
до начала — `scheduled` без счёта, по ходу — `live` с событиями нарастающим итогом, в перерыве —
`halftime`, после — `finished` с итоговым счётом протокола.

Живёт целиком за `DataProvider`: ingest, движок очков и клиент не знают, что матчи ненастоящие.
Конфигурация — строка `ReplaySettings` в БД (см. `apps/providers/models.py`).
"""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from apps.providers.base import ProviderFormatError
from apps.providers.capabilities import MOCK_CAPABILITIES, ProviderCapabilities
from apps.providers.dto import MatchDetailsDTO, MatchDTO, MatchEventDTO, StandingDTO
from apps.providers.fixtures.loader import standings_from_matches
from apps.providers.mock import MockProvider
from apps.providers.models import ReplaySettings

# Туры, у которых в фикстурах есть протоколы. Остальные туры только сдвигаются по времени.
REPLAYED_ROUNDS = (1, 2)

# Длительности — в виртуальных минутах. Тайм не короче регламента, но и не короче последнего
# события: минуты добавленного времени фикстура хранит абсолютными (до 49′ и 99′).
FIRST_HALF_MINUTES = 45
FULL_TIME_MINUTES = 90
HALFTIME_BREAK_MINUTES = 15
# Составы клубы публикуют примерно за час до начала — столько же и здесь.
LINEUP_LEAD_MINUTES = 60

# Фаза непуста во всех состояниях после начала: ingest не затирает известное пустотой
# (`ingest/mappers.py`, `_apply_updates`), и пустая фаза 2-го тайма оставила бы в базе
# `halftime` до конца матча. По той же причине у перерыва и финала есть минута и тайм —
# последние сыгранные, а не пустые.
PHASE_FIRST_HALF = "first_half"
PHASE_HALFTIME = "halftime"
PHASE_SECOND_HALF = "second_half"
PHASE_FULL_TIME = "full_time"
# Туры после 2-го — не раньше суток после последнего слота тура 2: при большом шаге слота
# сдвиг «дельтой тура 2» поставил бы тур 3 внутрь тура 2, и ingest запросил бы протокол,
# которого нет.
LATER_ROUNDS_GAP = timedelta(days=1)

GOAL_EVENTS = frozenset({"goal", "penalty_goal"})
OWN_GOAL_EVENT = "own_goal"


@dataclass(frozen=True, slots=True)
class SpeedChange:
    since: datetime
    speed: float


@dataclass(frozen=True, slots=True)
class ReplayConfig:
    """Разобранные и проверенные настройки проигрывателя."""

    round_starts: dict[int, datetime | None]
    slot_gap: timedelta
    # По возрастанию `since`; скорость до первой смены равна скорости первой записи.
    speed_history: tuple[SpeedChange, ...]

    def __post_init__(self) -> None:
        if self.round_starts.get(1) is None:
            raise ImproperlyConfigured("Проигрыватель туров: не задан старт тура 1")
        round_1, round_2 = self.round_starts[1], self.round_starts.get(2)
        if round_1 is not None and round_2 is not None and round_2 <= round_1:
            raise ImproperlyConfigured(
                f"Проигрыватель туров: старт тура 2 ({round_2}) не позже старта тура 1 ({round_1})"
            )
        if self.slot_gap < timedelta(0):
            raise ImproperlyConfigured(
                f"Проигрыватель туров: отрицательный шаг слота {self.slot_gap}"
            )
        if not self.speed_history:
            raise ImproperlyConfigured("Проигрыватель туров: история множителя пуста")
        for change in self.speed_history:
            if change.speed <= 0:
                raise ImproperlyConfigured(
                    f"Проигрыватель туров: множитель {change.speed} — должен быть больше нуля"
                )

    def virtual_minutes(self, start: datetime, end: datetime) -> float:
        """Сколько виртуальных минут прошло между двумя реальными моментами.

        Интеграл скорости, а не `(end − start) × текущий множитель`: смена множителя посреди
        матча не должна переписывать уже сыгранное время. Отрицательно, если `end` раньше `start`.
        """
        if end < start:
            return -self.virtual_minutes(end, start)
        total = 0.0
        history = self.speed_history
        for index, change in enumerate(history):
            low = start if index == 0 else max(start, change.since)
            high = end if index + 1 == len(history) else min(end, history[index + 1].since)
            if high > low:
                total += (high - low).total_seconds() / 60 * change.speed
        return total


def load_replay_config() -> ReplayConfig:
    """Настройки из БД. Нет строки или она противоречива — громкая ошибка, а не тихий мок.

    Тихий фолбэк показал бы тестерам сыгранные туры вместо идущих — и тест прошёл бы впустую.
    """
    row = ReplaySettings.objects.first()
    if row is None:
        raise ImproperlyConfigured(
            "QFL_DATA_PROVIDER=replay, но настройки проигрывателя туров не заведены — "
            "создайте их в админке"
        )
    history = tuple(
        SpeedChange(since=datetime.fromisoformat(item["since"]), speed=float(item["speed"]))
        for item in row.speed_history
    )
    # История пишется в `ReplaySettings.save`; `queryset.update` её обходит — и тогда
    # время матчей шло бы со скоростью, которой нет в настройках.
    if not history or Decimal(row.speed_history[-1]["speed"]) != Decimal(row.speed):
        raise ImproperlyConfigured(
            "Проигрыватель туров: история множителя не совпадает с текущим множителем — "
            "сохраните настройки через админку"
        )
    return ReplayConfig(
        round_starts={1: row.round_1_start, 2: row.round_2_start},
        slot_gap=timedelta(minutes=row.slot_gap_minutes),
        speed_history=history,
    )


class ReplayProvider(MockProvider):
    code = "replay"
    # Идентификаторы те же, что у мока: повтор идёт по тем же фикстурам, и стенд, засеянный
    # `seed_mock`, сопоставляется без переливки ключей.
    source_key = MockProvider.source_key
    capabilities: ProviderCapabilities = MOCK_CAPABILITIES

    def __init__(
        self,
        config: ReplayConfig | None = None,
        now: Callable[[], datetime] = timezone.now,
    ) -> None:
        """Конфигурация читается при создании: `get_provider()` зовётся на каждый проход
        задачи, поэтому правка в админке подхватывается без рестарта."""
        super().__init__()
        self._config = config if config is not None else load_replay_config()
        self._now = now
        self._kickoffs = replay_kickoffs(self._matches, self._config)

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        now = self._now()
        return [
            self._replay(match, now).match
            for match in super().get_matches(tournament, season, round)
        ]

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        # Матчи без протокола (туры после 2-го) родитель отклоняет `ProviderPageMissingError`.
        return self._replay(super().get_match_details(external_id), self._now())

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        """Таблица на текущий момент повтора, а не итоговая таблица фикстуры.

        Родитель отдаёт таблицу после тура 2 — с ней тестеры видели бы результат матчей до
        их начала. В расчёт идут только завершённые матчи: источник обновляет таблицу по
        финальному свистку, а не по ходу игры.
        """
        super().get_standings(tournament, season)  # тот же отказ для чужого турнира
        finished = [
            match for match in self.get_matches(tournament, season) if match.status == "finished"
        ]
        return standings_from_matches(self._teams, finished)

    def _replay(self, item: MatchDTO | MatchDetailsDTO, now: datetime) -> MatchDetailsDTO:
        details = item if isinstance(item, MatchDetailsDTO) else self._details_or_bare(item)
        match = details.match
        kickoff = self._kickoffs.get(match.external_id, match.kickoff_at)
        if match.round not in REPLAYED_ROUNDS:
            return replace(details, match=replace(match, kickoff_at=kickoff))
        if kickoff is None:
            # Старт тура 2 ещё не назначен: матч есть, времени нет — как предварительный
            # календарь у источника. В live он не уйдёт, пока время не появится.
            return _state(details, status="scheduled", kickoff=None, events=(), lineups=False)
        return replay_state(details, kickoff, self._config.virtual_minutes(kickoff, now))

    def _details_or_bare(self, match: MatchDTO) -> MatchDetailsDTO:
        details = self._details.get(match.external_id)
        return details if details is not None else MatchDetailsDTO(match=match)


def replay_kickoffs(
    matches: Iterable[MatchDTO], config: ReplayConfig
) -> dict[str, datetime | None]:
    """Время начала каждого матча при повторе.

    Внутри тура — слоты: различные оригинальные времена начала по порядку, слот i стартует в
    `старт тура + i × шаг`. Ночной разрыв между днями тура выпадает, порядок матчей остаётся.
    Туры после 2-го сдвигаются целиком той же дельтой, что тур 2 (до назначения его старта —
    дельтой тура 1), но не ближе `LATER_ROUNDS_GAP` к последнему слоту повтора: иначе они
    остались бы на датах сезона, и ingest полез бы за протоколами, которых нет.
    """
    matches = list(matches)
    kickoffs: dict[str, datetime | None] = {}
    deltas: dict[int, timedelta] = {}
    for round_number in REPLAYED_ROUNDS:
        in_round = [match for match in matches if match.round == round_number]
        originals = sorted({_original_kickoff(match) for match in in_round})
        start = config.round_starts.get(round_number)
        if start is not None and originals:
            deltas[round_number] = start - originals[0]
        for match in in_round:
            slot = originals.index(_original_kickoff(match))
            kickoffs[match.external_id] = None if start is None else start + slot * config.slot_gap

    later = [
        match
        for match in matches
        if match.round not in REPLAYED_ROUNDS and match.kickoff_at is not None
    ]
    later_delta = deltas.get(2, deltas.get(1, timedelta(0)))
    replayed = [kickoff for kickoff in kickoffs.values() if kickoff is not None]
    if later and replayed:
        earliest = min(_original_kickoff(match) for match in later) + later_delta
        floor = max(replayed) + LATER_ROUNDS_GAP
        later_delta += max(floor - earliest, timedelta(0))
    for match in later:
        kickoffs[match.external_id] = _original_kickoff(match) + later_delta
    return kickoffs


def replay_state(details: MatchDetailsDTO, kickoff: datetime, elapsed: float) -> MatchDetailsDTO:
    """Протокол матча в состоянии на `elapsed` виртуальных минут от начала."""
    first_half_end = max(
        (event.minute for event in details.events if _half(event) == 1),
        default=FIRST_HALF_MINUTES,
    )
    first_half_end = max(first_half_end, FIRST_HALF_MINUTES)
    full_time = max(
        (event.minute for event in details.events if _half(event) == 2),
        default=FULL_TIME_MINUTES,
    )
    full_time = max(full_time, FULL_TIME_MINUTES)
    lineups = elapsed >= -LINEUP_LEAD_MINUTES

    if elapsed < 0:
        return _state(details, status="scheduled", kickoff=kickoff, events=(), lineups=lineups)
    if elapsed < first_half_end:
        minute = math.floor(elapsed) + 1
        return _state(
            details,
            status="live",
            kickoff=kickoff,
            events=_events_until(details.events, half=1, minute=minute),
            lineups=True,
            half=1,
            minute=minute,
            live_phase=PHASE_FIRST_HALF,
        )
    if elapsed < first_half_end + HALFTIME_BREAK_MINUTES:
        return _state(
            details,
            status="halftime",
            kickoff=kickoff,
            events=_events_until(details.events, half=1, minute=first_half_end),
            lineups=True,
            half=1,
            minute=first_half_end,
            live_phase=PHASE_HALFTIME,
        )
    second_half = elapsed - first_half_end - HALFTIME_BREAK_MINUTES
    minute = FIRST_HALF_MINUTES + 1 + math.floor(second_half)
    if minute <= full_time:
        return _state(
            details,
            status="live",
            kickoff=kickoff,
            events=_events_until(details.events, half=2, minute=minute),
            lineups=True,
            half=2,
            minute=minute,
            live_phase=PHASE_SECOND_HALF,
        )
    return _state(
        details,
        status="finished",
        kickoff=kickoff,
        events=details.events,
        lineups=True,
        half=2,
        minute=full_time,
        live_phase=PHASE_FULL_TIME,
    )


def _state(
    details: MatchDetailsDTO,
    *,
    status: str,
    kickoff: datetime | None,
    events: tuple[MatchEventDTO, ...],
    lineups: bool,
    half: int | None = None,
    minute: int | None = None,
    live_phase: str = "",
) -> MatchDetailsDTO:
    match = details.match
    started = status != "scheduled"
    home_score, away_score = _score(match, events) if started else (None, None)
    return replace(
        details,
        match=replace(
            match,
            status=status,
            kickoff_at=kickoff,
            is_schedule_tentative=kickoff is None,
            home_score=home_score,
            away_score=away_score,
            minute=minute,
            half=half,
            live_phase=live_phase,
            # Посещаемость известна только по итогам матча.
            attendance=match.attendance if status == "finished" else None,
        ),
        lineups=details.lineups if lineups else (),
        events=events,
        # Расстановка, тренеры и цвета формы приходят вместе с составом: раньше окна составов
        # они выдали бы то, что клубы ещё не объявили.
        home_formation=details.home_formation if lineups else "",
        away_formation=details.away_formation if lineups else "",
        home_coach=details.home_coach if lineups else "",
        away_coach=details.away_coach if lineups else "",
        home_kit_color=details.home_kit_color if lineups else "",
        away_kit_color=details.away_kit_color if lineups else "",
    )


def _events_until(
    events: tuple[MatchEventDTO, ...], *, half: int, minute: int
) -> tuple[MatchEventDTO, ...]:
    return tuple(event for event in events if (_half(event), event.minute) <= (half, minute))


def _score(match: MatchDTO, events: Iterable[MatchEventDTO]) -> tuple[int, int]:
    """Счёт из событий: голы и реализованные пенальти — своей команде, автогол — сопернику."""
    home = away = 0
    for event in events:
        is_home = event.team_external_id == match.home_team_external_id
        if event.event_type in GOAL_EVENTS:
            home, away = (home + 1, away) if is_home else (home, away + 1)
        elif event.event_type == OWN_GOAL_EVENT:
            home, away = (home, away + 1) if is_home else (home + 1, away)
    return home, away


def _half(event: MatchEventDTO) -> int:
    # Без тайма событие нельзя поставить на шкалу: молча угадать по минуте значило бы
    # показать гол добавленного времени 1-го тайма во 2-м.
    if event.half is None:
        raise ProviderFormatError(f"событие {event.event_type} на {event.minute}′ без тайма")
    return event.half


def _original_kickoff(match: MatchDTO) -> datetime:
    if match.kickoff_at is None:
        raise ProviderFormatError(f"матч {match.external_id} тура {match.round} без времени начала")
    return match.kickoff_at
