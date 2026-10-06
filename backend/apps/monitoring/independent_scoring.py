"""Независимый счёт фэнтези-очков по §4.2 — свой код, ничего не берущий из движка.

Родился в `scripts/verify_fantasy_round.py` как среднее звено сверки недели 4: «руки →
независимый счёт → движок». С этапа 4 недели 13 тот же счёт нужен и на бою — мониторинг
сверяет им каждый тур (`apps/monitoring/fantasy_audit.py`, метрика доверия §11: 0
расхождений), поэтому код переехал сюда, а сверка импортирует его отсюда. Копия одна: две
копии «независимого» счёта разошлись бы между собой, и сверка проверяла бы не то, что
проверяет мониторинг.

**Независимость — свойство этого модуля, а не пожелание.** Из `apps.fantasy` и
`apps.ingest.aggregation` не импортируется ничего: ни правила, ни минуты, ни интервалы на поле.
Справочники ниже — намеренный дубль констант рантайма. Движок, проверенный собственным кодом,
показал бы совпадение и при общей ошибке.
"""

from dataclasses import dataclass
from typing import Any

# --- Своя копия справочников. Намеренный дубль констант рантайма ради независимости. ---

FULL_TIME = 90
CLEAN_SHEET_FROM = 60
CONCEDED_STEP = 2

STATUS_FINISHED = "finished"
STATUS_TECHNICAL_DEFEAT = "technical_defeat"
STATUSES_LIVE = ("live", "halftime")

TYPE_GOAL = "goal"
TYPE_PENALTY_GOAL = "penalty_goal"
TYPE_OWN_GOAL = "own_goal"
TYPE_SUBSTITUTION = "substitution"
TYPES_SCORING = (TYPE_GOAL, TYPE_PENALTY_GOAL)
TYPES_SENT_OFF = ("red_card", "second_yellow")

# Событие матча → правило, которое оно включает. Замена очков не приносит: она нужна
# только для вывода минут, и своего правила у неё нет.
RULE_OF_EVENT = {
    TYPE_OWN_GOAL: "own_goal",
    "penalty_missed": "penalty_missed",
    "yellow_card": "yellow_card",
    "second_yellow": "second_yellow",
    "red_card": "red_card",
}

RULE_APPEARANCE = "appearance"
RULE_PLAYED_60 = "played_60"
RULE_GOAL = "goal"
RULE_ASSIST = "assist"
RULE_CLEAN_SHEET = "clean_sheet"
RULE_CONCEDED = "goals_conceded"


# --- Данные матча, отвязанные от моделей ----------------------------------------------
#
# Счёт идёт по этим структурам, а не по объектам Django: так независимая реализация
# проверяется тестом на выдуманных данных и не может нечаянно позвать метод модели,
# в котором живёт логика движка.


@dataclass(frozen=True, slots=True)
class Slot:
    """Строка заявки на матч."""

    player_id: int
    team_id: int
    is_starter: bool


@dataclass(frozen=True, slots=True)
class Event:
    """Событие матча. У замены `related_player_id` — тот, кто вышел на поле."""

    pk: int
    minute: int
    event_type: str
    team_id: int
    player_id: int
    related_player_id: int | None
    assist_player_id: int | None
    is_voided: bool


@dataclass(frozen=True, slots=True)
class MatchData:
    pk: int
    label: str
    status: str
    minute: int | None
    slots: tuple[Slot, ...]
    events: tuple[Event, ...]


# Ключ начисления: игрок, правило, отменено ли. Значение — сумма очков по этому ключу.
Points = dict[tuple[int, str, bool], int]


def coefficient(rules: dict[str, Any], code: str, position: str) -> int:
    """Сколько стоит правило [code] игроку позиции [position].

    Своя копия чтения набора: значение бывает числом (одинаково для всех) или словарём по
    позициям. Правила, которого в наборе нет, не существует — оно стоит ноль.
    """
    value = rules.get(code)
    if isinstance(value, dict):
        value = value.get(position)
    return value if isinstance(value, int) else 0


def played_to(match: MatchData) -> int | None:
    """До какой минуты матч отыгран; `None` — очков он не приносит."""
    if match.status == STATUS_FINISHED:
        return FULL_TIME
    if match.status in STATUSES_LIVE:
        return match.minute or 0
    return None


def time_on_pitch(match: MatchData, until: int) -> dict[int, tuple[int, int]]:
    """Кто с какой по какую минуту был на поле: игрок → (вышел, ушёл).

    Стартовый начинает с нулевой минуты, вышедший на замену — с минуты своего выхода.
    Уходит с поля по своей замене, по красной или по второй жёлтой, иначе играет до
    [until]. Не вышедший на поле в результат не попадает вовсе: §4.2 платит за выход, а
    не за место в заявке.

    Отменённые события в расчёт не идут: отменённая замена не укорачивает игроку минуты.
    """
    ordered = sorted(
        (event for event in match.events if not event.is_voided),
        key=lambda event: (event.minute, event.pk),
    )
    came_on: dict[int, int] = {}
    went_off: dict[int, int] = {}
    for event in ordered:
        if event.event_type == TYPE_SUBSTITUTION:
            went_off[event.player_id] = event.minute
            if event.related_player_id is not None:
                came_on[event.related_player_id] = event.minute
        elif event.event_type in TYPES_SENT_OFF:
            went_off[event.player_id] = event.minute

    on_pitch: dict[int, tuple[int, int]] = {}
    for slot in match.slots:
        if slot.is_starter:
            start = 0
        elif slot.player_id in came_on:
            start = came_on[slot.player_id]
        else:
            continue
        on_pitch[slot.player_id] = (start, min(went_off.get(slot.player_id, until), until))
    return on_pitch


def _was_on_pitch(start: int, end: int, minute: int) -> bool:
    """Был ли игрок на поле в эту минуту.

    Доигравшему до конца принадлежит и добавленное время: источник отдаёт его как 90+, и
    гол на 93-й минуте забит при тех, кто оставался на поле.
    """
    if minute < start:
        return False
    return True if end >= FULL_TIME else minute < end


def conceded_by(match: MatchData, slot: Slot, start: int, end: int) -> int:
    """Сколько мячей пропущено, пока игрок был на поле.

    Пропущенным считается гол соперника и автогол своей команды — то есть мяч, побывавший
    в воротах игрока, независимо от того, кто его туда отправил.
    """
    conceded = 0
    for event in match.events:
        if event.is_voided or not _was_on_pitch(start, end, event.minute):
            continue
        opponent_scored = event.event_type in TYPES_SCORING and event.team_id != slot.team_id
        scored_at_own = event.event_type == TYPE_OWN_GOAL and event.team_id == slot.team_id
        if opponent_scored or scored_at_own:
            conceded += 1
    return conceded


def match_points(match: MatchData, rules: dict[str, Any], positions: dict[int, str]) -> Points:
    """Все начисления одного матча по §4.2 — независимо от движка.

    Матч, присуждённый технически, не приносит очков никому: события в нём настоящие, но
    заявок нет, и минуты, сухой матч и пропущенные считать не из чего (решение этапа 2).
    Игрок без позиции в серии очков не получает — купить его нельзя.
    """
    if match.status == STATUS_TECHNICAL_DEFEAT:
        return {}
    until = played_to(match)
    if until is None:
        return {}

    points: Points = {}

    def add(player_id: int, rule: str, value: int, *, voided: bool = False) -> None:
        # Ноль в расшифровку не пишется: строка «сухой матч нападающего: 0» ничего не
        # объясняет (решение этапа 2).
        if value:
            points[(player_id, rule, voided)] = points.get((player_id, rule, voided), 0) + value

    slots = {slot.player_id: slot for slot in match.slots}
    for player_id, (start, end) in time_on_pitch(match, until).items():
        position = positions.get(player_id)
        if position is None:
            continue
        minutes = max(end - start, 0)
        full_shift = minutes >= CLEAN_SHEET_FROM
        # §4.2 даёт либо 1 очко за выход, либо 2 за час на поле, а не 1 + 2.
        appearance = RULE_PLAYED_60 if full_shift else RULE_APPEARANCE
        add(player_id, appearance, coefficient(rules, appearance, position))

        conceded = conceded_by(match, slots[player_id], start, end)
        if full_shift and conceded == 0:
            add(player_id, RULE_CLEAN_SHEET, coefficient(rules, RULE_CLEAN_SHEET, position))
        pairs = conceded // CONCEDED_STEP
        if pairs:
            add(player_id, RULE_CONCEDED, coefficient(rules, RULE_CONCEDED, position) * pairs)

    # Событийные награды считаются и по отменённым событиям: за отменённое начисляется
    # помеченная награда, которая в итог не входит, но остаётся строкой расшифровки (§4.3).
    for event in match.events:
        scorer_position = positions.get(event.player_id)
        if event.event_type in TYPES_SCORING:
            if scorer_position is not None:
                add(
                    event.player_id,
                    RULE_GOAL,
                    coefficient(rules, RULE_GOAL, scorer_position),
                    voided=event.is_voided,
                )
            assist_id = event.assist_player_id
            assist_position = positions.get(assist_id) if assist_id is not None else None
            if assist_id is not None and assist_position is not None:
                add(
                    assist_id,
                    RULE_ASSIST,
                    coefficient(rules, RULE_ASSIST, assist_position),
                    voided=event.is_voided,
                )
            continue
        rule = RULE_OF_EVENT.get(event.event_type)
        if rule is not None and scorer_position is not None:
            add(
                event.player_id,
                rule,
                coefficient(rules, rule, scorer_position),
                voided=event.is_voided,
            )
    return points


def round_points(
    matches: list[MatchData], rules: dict[str, Any], positions: dict[int, str]
) -> Points:
    """Начисления всего тура."""
    total: Points = {}
    for match in matches:
        for key, value in match_points(match, rules, positions).items():
            total[key] = total.get(key, 0) + value
    return total


def live_points_by_player(points: Points) -> dict[int, int]:
    """Сколько заработал каждый игрок без отменённых начислений."""
    earned: dict[int, int] = {}
    for (player_id, _, voided), value in points.items():
        if not voided:
            earned[player_id] = earned.get(player_id, 0) + value
    return earned


def appeared_in(matches: list[MatchData]) -> set[int]:
    """Кто выходил на поле в турe — по всем его матчам."""
    appeared: set[int] = set()
    for match in matches:
        until = played_to(match)
        if until is None or match.status == STATUS_TECHNICAL_DEFEAT:
            continue
        appeared |= set(time_on_pitch(match, until))
    return appeared


# --- Загрузка живых данных ------------------------------------------------------------


def load_match(match: Any) -> MatchData:
    """Матч из базы в структуры сверки. Единственное место, где сверка знает о моделях."""
    return MatchData(
        pk=match.pk,
        label=f"{match.home_team.name_ru} — {match.away_team.name_ru}",
        status=match.status,
        minute=match.minute,
        slots=tuple(
            Slot(player_id=row.player_id, team_id=row.team_id, is_starter=row.is_starter)
            for row in match.lineups.all()
        ),
        events=tuple(
            Event(
                pk=row.pk,
                minute=row.minute,
                event_type=row.event_type,
                team_id=row.team_id,
                player_id=row.player_id,
                related_player_id=row.related_player_id,
                assist_player_id=row.assist_player_id,
                is_voided=row.is_voided,
            )
            for row in match.events.all()
        ),
    )
