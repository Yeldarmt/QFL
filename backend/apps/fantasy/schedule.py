"""Дедлайны туров серии и привязка к ним матчей (§4.1).

§4.1 назначает дедлайн «за 60 минут до старта первого матча тура». Буквально это читать
нельзя: у 10 туров из 30 в сезоне-2026 разброс дат внутри тура больше двух недель, а у тура
25 один матч сыгран 18 апреля при остальных семи 5–6 сентября. Минимум по всем матчам
заморозил бы состав за четыре с половиной месяца до игры. Дедлайн поэтому считается от
первого **ещё не начавшегося** матча тура (решение kickoff этапа 4) — такой в прошлом не
окажется по построению.

Из того же свойства календаря следует и второе: туры серии идут не по номерам. В сезоне-2026
тур 23 играется 16 октября, между турами 28 и 29. Порядок туров здесь и дальше — по
дедлайну, номер остаётся именем тура, а не его местом в серии.

Здесь же живёт заморозка (`lock_due_rounds`, §6.4 — задача раз в минуту): дедлайн и то, что
он закрывает, — одно правило, и разносить их по модулям значило бы дать им разойтись.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.fantasy.leagues import freeze_fan_clubs
from apps.fantasy.lineup import carry_over_squads
from apps.fantasy.models import FantasyRound, FantasyRoundMatch, FantasySeries
from apps.fantasy.recalculation import postponed_gap
from apps.fantasy.transfers import refresh_free_transfers
from apps.matches.models import Match

# За сколько до первого матча закрывается состав (§4.1). Константа, а не настройка: это
# правило игры из ТЗ, как и шаг «каждые два пропущенных» в движке начисления. Настройкой
# живёт то, что описывает календарь лиги, — порог переноса (`postponed_gap`).
DEADLINE_LEAD = timedelta(minutes=60)


@dataclass(frozen=True, slots=True)
class RoundPlan:
    """Что расписание решило по одному календарному туру."""

    round: int
    deadline_at: datetime | None = None
    matches: int = 0
    created: bool = False
    # Сдвинулся ли дедлайн на этом запуске. Отдельно от `created`, потому что администратору
    # важно разное: «тур появился», «дедлайн уехал за переносом» и «ничего не изменилось» —
    # одна метка на три случая читалась бы как сдвиг там, где его не было.
    deadline_moved: bool = False
    skipped: str = ""


@dataclass(frozen=True, slots=True)
class SeriesSchedule:
    """Итог раскладки серии по турам — то, что команда показывает администратору."""

    plans: list[RoundPlan] = field(default_factory=list)
    foreign_matches: list[Match] = field(default_factory=list)

    @property
    def rounds(self) -> list[RoundPlan]:
        """Туры, вошедшие в серию, в порядке игры — по дедлайну, а не по номеру."""
        scheduled = [(plan.deadline_at, plan) for plan in self.plans if plan.deadline_at]
        return [plan for _, plan in sorted(scheduled, key=lambda pair: pair[0])]


def round_deadline(series: FantasySeries, round_number: int, now: datetime) -> datetime | None:
    """Дедлайн календарного тура: 60 минут до первого ещё не начавшегося матча.

    `None` означает, что тур в серию не годится, и причин две. Либо начавшихся матчей нет,
    но нет и будущих — играть в туре нечего. Либо тур уже идёт: его матчи начались недавно,
    и составы на него выставлять поздно — очки за сыгранное достались бы одиннадцатке,
    выбранной после результата.

    «Недавно» отмеряется тем же порогом переноса, что и статус тура (этап 3): матч тура 24,
    сыгранный вчера, означает идущий тур, а матч тура 25, сыгранный в апреле при остальных
    семи в сентябре, — давно закрытый эпизод, который туру играть не мешает.
    """
    # Начавшимся матч считается по времени, а не по статусу: статус у источника отстаёт.
    # Проверено на живом календаре 2026-08-30 — три матча тура 24 стояли `scheduled` через
    # пять часов после стартового свистка. По статусу такой матч выглядел бы будущим, и
    # дедлайн тура встал бы позади него.
    kickoffs = _round_kickoffs(series, round_number)
    upcoming = [kickoff for kickoff in kickoffs if kickoff > now]
    if not upcoming:
        return None

    deadline = min(upcoming) - DEADLINE_LEAD
    started = [kickoff for kickoff in kickoffs if kickoff <= now]
    if started and max(started) > deadline - postponed_gap():
        return None
    return deadline


@transaction.atomic
def setup_series_rounds(series: FantasySeries, now: datetime | None = None) -> SeriesSchedule:
    """Создать туры серии с дедлайнами и привязать к ним матчи. Идемпотентно.

    Повторный запуск обновляет дедлайны туров, которые ещё впереди: календарь переносят, и
    дедлайн обязан ехать за ним. Замороженный, идущий и зафиксированный тур не трогается —
    его дедлайн уже сработал, и сдвигать его задним числом значило бы менять правила
    сыгранного.

    Привязка матчей — по календарному номеру тура (решение этапа 1) и только та, которой
    ещё нет: перенос матча в другой тур серии делает администратор руками, и повторный
    запуск команды не должен его отменять. Матчи, начинающиеся до дедлайна, не привязываются
    вовсе — их результат известен раньше, чем закрывается состав.
    """
    moment = timezone.now() if now is None else now
    plans = [
        _plan_round(series, round_number, moment)
        for round_number in range(series.start_round, series.end_round + 1)
    ]
    return SeriesSchedule(plans=plans, foreign_matches=_foreign_matches(series, plans))


@dataclass(frozen=True, slots=True)
class RoundLock:
    """Что заморозка сделала с туром: сдвинула дедлайн, закрыла составы, перенесла команды."""

    round_id: int
    deadline_at: datetime
    locked: bool
    carried_over: int = 0
    fans_frozen: int = 0


def lock_due_rounds(now: datetime | None = None) -> list[RoundLock]:
    """Закрыть составы туров, чей дедлайн наступил (§6.4, задача раз в минуту).

    Заодно двигает дедлайн туров, которые ещё впереди: лига переносит матчи, и дедлайн
    обязан ехать за календарём. Пересчитывается он только пока не сработал — после этого
    дедлайн становится фактом, а не расчётом: сдвинуть его вперёд задним числом значило бы
    открыть состав тура, в котором уже начались матчи.
    """
    moment = timezone.now() if now is None else now
    locks: list[RoundLock] = []
    rounds = FantasyRound.objects.select_related("series").filter(
        status=FantasyRound.Status.UPCOMING
    )
    for fantasy_round in rounds:
        if fantasy_round.deadline_at > moment:
            deadline = round_deadline(fantasy_round.series, fantasy_round.round, moment)
            if deadline is not None and deadline != fantasy_round.deadline_at:
                fantasy_round.deadline_at = deadline
                fantasy_round.save(update_fields=["deadline_at", "updated_at"])
        if fantasy_round.deadline_at > moment:
            locks.append(RoundLock(fantasy_round.pk, fantasy_round.deadline_at, locked=False))
            continue
        locks.append(_lock_round(fantasy_round))
    return locks


@transaction.atomic
def _lock_round(fantasy_round: FantasyRound) -> RoundLock:
    """Перенести составы, закрыть тур и обновить остаток трансферов — одним решением.

    Перенос и смена статуса обязаны быть неделимы: между ними тур выглядит открытым и без
    составов, и пересчёт, попавший в это окно, записал бы командам нули.

    Снимок остатка бесплатных трансферов обновляется здесь же и под следующий тур: остаток
    меняется у всех команд серии одновременно, в том числе у тех, кто в приложение не
    заходил, — а экран «Моя команда» показывает его всегда (§8).

    Здесь же замораживается и клуб болельщика (`freeze_fan_clubs`): дедлайн — единственный
    момент, в который состав болельщиков клуба ещё не зависит от того, как пошёл тур.
    """
    locked = FantasyRound.objects.select_for_update().get(pk=fantasy_round.pk)
    carried = carry_over_squads(locked)
    fans = freeze_fan_clubs(locked)
    locked.status = FantasyRound.Status.LOCKED
    locked.save(update_fields=["status", "updated_at"])

    following = (
        FantasyRound.objects.filter(series_id=locked.series_id, deadline_at__gt=locked.deadline_at)
        .order_by("deadline_at")
        .first()
    )
    if following is not None:
        refresh_free_transfers(following)
    return RoundLock(
        locked.pk, locked.deadline_at, locked=True, carried_over=carried, fans_frozen=fans
    )


def _plan_round(series: FantasySeries, round_number: int, now: datetime) -> RoundPlan:
    existing = FantasyRound.objects.filter(series=series, round=round_number).first()
    if existing is not None and existing.status != FantasyRound.Status.UPCOMING:
        return RoundPlan(
            round=round_number,
            deadline_at=existing.deadline_at,
            matches=existing.matches.count(),
            skipped="состав уже заморожен, дедлайн не пересчитывается",
        )

    deadline = round_deadline(series, round_number, now)
    if deadline is None:
        return RoundPlan(round=round_number, skipped=_skip_reason(series, round_number, now))

    moved = False
    if existing is None:
        fantasy_round = FantasyRound.objects.create(
            series=series, round=round_number, deadline_at=deadline
        )
    else:
        fantasy_round = existing
        moved = fantasy_round.deadline_at != deadline
        if moved:
            fantasy_round.deadline_at = deadline
            fantasy_round.save(update_fields=["deadline_at", "updated_at"])

    return RoundPlan(
        round=round_number,
        deadline_at=deadline,
        matches=_bind_matches(series, fantasy_round, deadline),
        created=existing is None,
        deadline_moved=moved,
    )


def _bind_matches(series: FantasySeries, fantasy_round: FantasyRound, deadline: datetime) -> int:
    """Привязать к туру его матчи и вернуть общее число привязанных."""
    bound = set(FantasyRoundMatch.objects.filter(series=series).values_list("match_id", flat=True))
    fresh = [
        FantasyRoundMatch(series=series, round=fantasy_round, match=match)
        for match in _round_matches(series, fantasy_round.round).filter(kickoff_at__gt=deadline)
        if match.pk not in bound
    ]
    FantasyRoundMatch.objects.bulk_create(fresh)
    return FantasyRoundMatch.objects.filter(round=fantasy_round).count()


def _skip_reason(series: FantasySeries, round_number: int, now: datetime) -> str:
    kickoffs = _round_kickoffs(series, round_number)
    if not [kickoff for kickoff in kickoffs if kickoff > now]:
        return "все матчи тура сыграны или без даты"
    return "тур уже идёт: его матчи начались до дедлайна"


def _round_matches(series: FantasySeries, round_number: int) -> QuerySet[Match]:
    return Match.objects.filter(
        tournament_id=series.tournament_id, season=series.season, round=round_number
    )


def _round_kickoffs(series: FantasySeries, round_number: int) -> list[datetime]:
    """Даты матчей календарного тура. Матч без даты в расчёт дедлайна не входит.

    Пустой `kickoff_at` у источника означает «когда сыграют, неизвестно» — то же самое, что
    дата через два месяца (этап 3, вывод статуса тура). Считать от него дедлайн не из чего.
    """
    kickoffs = _round_matches(series, round_number).values_list("kickoff_at", flat=True)
    return [kickoff for kickoff in kickoffs if kickoff is not None]


def _foreign_matches(series: FantasySeries, plans: list[RoundPlan]) -> list[Match]:
    """Матчи внутри окна серии, не привязанные ни к одному её туру.

    Очков они не приносят: привязка идёт по календарному номеру тура (решение этапа 1), а
    их номер в серию не входит. В сезоне-2026 таких четыре — доигровки туров 6, 21, 18 и 14
    внутри окна осенней серии, — и молчать о них нельзя (§11): игрок забьёт, владелец не
    получит ничего, а причина будет видна только в базе. Администратор переносит такой матч
    в тур серии из админки, если считает нужным.

    Отбор идёт по факту привязки, а не по номеру тура и не по статусу матча, и это два
    разных умолчания, которые здесь запрещены. Матч, уже перенесённый администратором в тур
    серии, из предупреждения уходит — иначе команда продолжала бы требовать сделанного.
    Сыгранный матч, наоборот, остаётся: как раз в этот момент потеря очков перестаёт быть
    гипотезой, и молчать о ней хуже всего.
    """
    deadlines = [plan.deadline_at for plan in plans if plan.deadline_at is not None]
    if not deadlines:
        return []

    rounds = [plan.round for plan in plans if plan.deadline_at is not None]
    last_kickoff = (
        Match.objects.filter(
            tournament_id=series.tournament_id, season=series.season, round__in=rounds
        )
        .order_by("-kickoff_at")
        .values_list("kickoff_at", flat=True)
        .first()
    )
    if last_kickoff is None:
        return []

    return list(
        Match.objects.filter(
            tournament_id=series.tournament_id,
            season=series.season,
            kickoff_at__gte=min(deadlines),
            kickoff_at__lte=last_kickoff,
        )
        .exclude(pk__in=FantasyRoundMatch.objects.filter(series=series).values("match_id"))
        .select_related("home_team", "away_team")
        .order_by("kickoff_at")
    )
