"""Пересчёт очков тура: начисления, итог команды, жизненный цикл статусов (§4.3).

§4.3 называет эту часть самой важной технически, и требование к ней ровно одно:
**повторный запуск на тех же данных даёт тот же результат**. Здесь это обеспечено
конструкцией, а не аккуратностью — пересчёт целиком является функцией от данных матчей и
составов. Ничего «накопленного» между запусками нет: начисления тура удаляются и
считаются заново, включая начисления за отменённые после VAR события (`Award.is_voided`),
поэтому третий запуск не может отличаться от первого.

Статус тура выводится из матчей, а не хранится как результат последовательности событий:
`live → provisional`, а `final` ставит только администратор. Вывод из данных переживает
пропущенный запуск задачи и перезапуск воркера, накопление статуса переходами — нет.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.fantasy.lineup import effective_squad
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundScore,
    FantasySquad,
)
from apps.fantasy.scoring import award_round_points, series_positions
from apps.fantasy.transfers import chips_of_round, transfer_costs
from apps.matches.models import Match

# Матч, после которого в туре уже нечего ждать.
TERMINAL_MATCH_STATUSES = (Match.Status.FINISHED, Match.Status.TECHNICAL_DEFEAT)

# Статусы, в которых тур считается доигранным: матчей, которые ещё принесут очки, в нём не
# осталось. Только в этот момент применяются автозамены и подмена капитана (§4.1).
SETTLED_STATUSES = (FantasyRound.Status.PROVISIONAL, FantasyRound.Status.FINAL)


def postponed_gap() -> timedelta:
    """Через сколько несыгранный матч перестаёт держать тур живым.

    Статуса «перенесён» в данных нет: источник отдаёт перенос обычным `scheduled` с
    далёкой датой (тур 14 сезона-2026 — семь матчей сыграно, восьмой назначен на 14
    октября). Поэтому перенос отличается от «матч будет завтра» не статусом, а разрывом в
    календаре, и порог взят из распределения: у 18 туров из 30 максимальный разрыв внутри
    тура не больше трёх дней, у остальных десяти — от 19 дней и выше. Между тремя и
    девятнадцатью нет ни одного тура, так что порог стоит в середине пустого зазора.

    Настройкой, а не константой: зазор — свойство календаря лиги, а не кода, и в сезоне с
    другим расписанием он поедет.
    """
    return timedelta(days=settings.QFL_FANTASY_POSTPONED_GAP_DAYS)


@dataclass(frozen=True, slots=True)
class RoundRecalculation:
    """Что пересчёт сделал с туром.

    `changed` — команды, у которых итог за тур изменился, и на сколько. Возвращается,
    чтобы корректирующий пуш (§4.3) неделя 7 подключила к готовому результату, а не
    вычисляла разницу второй раз своим кодом.
    """

    status: str
    entries: int
    changed: dict[int, int] = field(default_factory=dict)
    skipped: bool = False
    # Сколько автозамен пришлось сделать за всех владельцев. Операционный признак: всплеск
    # означает не разгул травм, а скорее незагруженные заявки — начисления в такой момент
    # считаются по неполным данным, и знать об этом нужно раньше пользователя.
    substitutions: int = 0


@transaction.atomic
def recalculate_round(fantasy_round: FantasyRound) -> RoundRecalculation:
    """Пересчитать начисления, итоги и статус одного тура.

    Зафиксированный тур не трогается вовсе: `final` означает, что очки закрыты
    администратором (§4.3), и поздний правочный ответ источника не должен переписать то,
    на чём уже построена таблица лиги.

    Тур читается под блокировкой: проверка статуса и запись начислений обязаны быть одним
    решением. Иначе администратор, фиксирующий тур ровно между ними, получил бы `final` и
    дописанные поверх начисления — то есть ровно то, от чего фиксация защищает.
    """
    locked = FantasyRound.objects.select_for_update().get(pk=fantasy_round.pk)
    if locked.status == FantasyRound.Status.FINAL:
        return RoundRecalculation(
            status=locked.status,
            entries=FantasyPointsEntry.objects.filter(round=locked).count(),
            skipped=True,
        )

    before = _totals(locked)
    # Позиции серии спрашиваются один раз на пересчёт и передаются обоим слоям: начислению
    # и итогу команды. Справочник на тик один и тот же, а лишний проход по нему стоил бы
    # запроса на каждый тик регулярного пересчёта.
    positions = series_positions(locked.series_id)
    awarded = award_round_points(locked, positions)
    status = _apply_status(locked)
    # Итоги считаются после статуса, а не до: автозамены и подмена капитана применяются
    # только к доигранному туру (решение kickoff этапа 4), и `_write_scores` обязан знать,
    # доигран ли он, — иначе замена появлялась бы в живом туре на такт раньше.
    after, substitutions = _write_scores(
        locked, awarded.appeared, settled=status in SETTLED_STATUSES, positions=positions
    )

    changed = {
        team_id: after.get(team_id, 0) - before.get(team_id, 0)
        for team_id in before.keys() | after.keys()
        if after.get(team_id, 0) != before.get(team_id, 0)
    }
    return RoundRecalculation(
        status=status,
        entries=awarded.entries,
        changed=changed,
        substitutions=substitutions,
    )


def recalculate_active_rounds() -> dict[int, RoundRecalculation]:
    """Пересчитать все туры, которые ещё могут измениться.

    Зафиксированные пропускаются выборкой, а не проверкой внутри: у серии из тридцати
    туров закрытых больше, чем открытых, и читать их начисления ради того, чтобы ничего с
    ними не сделать, — лишний проход по самой большой таблице фэнтези.
    """
    rounds = FantasyRound.objects.exclude(status=FantasyRound.Status.FINAL).order_by(
        "series", "round"
    )
    return {fantasy_round.pk: recalculate_round(fantasy_round) for fantasy_round in rounds}


def _totals(fantasy_round: FantasyRound) -> dict[int, int]:
    """Текущие итоги команд за тур — то, с чем сравнивается результат пересчёта."""
    return {
        score.team_id: score.total
        for score in FantasyRoundScore.objects.filter(round=fantasy_round)
    }


def _write_scores(
    fantasy_round: FantasyRound,
    appeared: frozenset[int],
    *,
    settled: bool,
    positions: dict[int, str],
) -> tuple[dict[int, int], int]:
    """Записать итог каждой команды за тур и вернуть его.

    Итог собирается из трёх слоёв. `points` — то, что заработали игроки эффективного
    состава: одиннадцать стартовых с учётом автозамен, а с фишкой «скамейка в дело» — все
    пятнадцать (§4.1). `total` — то, что видит пользователь: плюс лишние очки капитана
    (×2, с тройным капитаном ×3) и минус штраф за трансферы сверх бесплатных.

    Строки команд, у которых начислений не осталось, удаляются: команда без единого очка
    и команда, чей состав распался, — разные вещи, и нулевая строка, оставшаяся от
    прошлого запуска, соврала бы про первую.

    Место за тур пишется здесь же и стоит ноль дополнительных запросов: итоги всех команд
    тура уже собраны в памяти, и место — их сортировка. Отдельная задача после фиксации
    тура (второй рассмотренный вариант) отвергнута на kickoff этапа 5: `final` ставит
    человек, а таблицу §4.4 показывает во время идущего тура — место не появлялось бы
    неделями.
    """
    scored = _team_scores(fantasy_round, appeared, settled=settled, positions=positions)
    ranks = _ranks({team_id: score.total for team_id, score in scored.items()})
    # Массовый апсерт, а не `update_or_create` в цикле: там выходило два запроса на каждую
    # команду тура, и регулярный пересчёт всех незафиксированных туров раз в пять минут
    # упирался бы в тысячи запросов на тик. Весь остальной пересчёт держится в единицах
    # запросов независимо от размера тура, и эта строка была единственным местом, где цена
    # росла линейно по числу команд.
    FantasyRoundScore.objects.bulk_create(
        [
            FantasyRoundScore(
                team_id=team_id,
                round=fantasy_round,
                points=score.points,
                transfer_cost=score.transfer_cost,
                total=score.total,
                rank=ranks[team_id],
            )
            for team_id, score in scored.items()
        ],
        update_conflicts=True,
        unique_fields=["team", "round"],
        update_fields=["points", "transfer_cost", "total", "rank", "updated_at"],
    )
    FantasyRoundScore.objects.filter(round=fantasy_round).exclude(
        team_id__in=scored.keys()
    ).delete()
    return (
        {team_id: score.total for team_id, score in scored.items()},
        sum(score.substitutions for score in scored.values()),
    )


def _ranks(totals: dict[int, int]) -> dict[int, int]:
    """Места по итогам: равные суммы делят место, следующее за ними пропускается (1, 1, 3).

    Спортивная конвенция и поведение FPL, откуда придёт ядро аудитории (§2.1): место
    читается как «сколько человек надо мной, плюс один». Порядок «без пропусков» (1, 1, 2)
    отвергнут на kickoff этапа 5 — при десяти одинаковых суммах одиннадцатый оказывался бы
    «вторым», имея над собой десятерых.

    То же правило и в таблицах лиг, но там оно выражено оконной функцией `Rank()`
    (`leagues.py`): здесь считать в Python бесплатно, потому что итоги уже в памяти, а
    таблица лиги ранжирует то, чего в памяти нет и чему незачем там оказываться.
    """
    ranks: dict[int, int] = {}
    previous: int | None = None
    place = 0
    for position, (team_id, total) in enumerate(
        sorted(totals.items(), key=lambda item: -item[1]), start=1
    ):
        if total != previous:
            place = position
            previous = total
        ranks[team_id] = place
    return ranks


@dataclass(frozen=True, slots=True)
class TeamScore:
    """Итог одной команды за тур: заработанное игроками и то, что идёт в таблицу."""

    points: int
    transfer_cost: int
    total: int
    substitutions: int


def _team_scores(
    fantasy_round: FantasyRound,
    appeared: frozenset[int],
    *,
    settled: bool,
    positions: dict[int, str],
) -> dict[int, TeamScore]:
    """Итоги всех команд тура — по эффективному составу каждой (§4.1).

    Читается четырьмя запросами независимо от числа команд: начисления по игрокам, составы,
    фишки тура и штрафы за трансферы; позиции серии приходят готовыми от пересчёта.
    Развернуть это в один join не выйдет — кто попал в зачёт, решают автозамены, а они
    зависят от схемы всей одиннадцатки, а не от отдельной строки.

    Кто выходил на поле, приходит готовым из записи начислений: там матчи тура уже
    загружены с заявками и событиями.
    """
    per_player = _player_points(fantasy_round)
    squads: dict[int, list[FantasySquad]] = {}
    for row in FantasySquad.objects.filter(round=fantasy_round):
        squads.setdefault(row.team_id, []).append(row)
    chips = chips_of_round(fantasy_round, list(squads.keys()))
    costs = transfer_costs(fantasy_round)

    scores: dict[int, TeamScore] = {}
    for team_id, rows in squads.items():
        points_of = per_player.get(team_id)
        cost = costs.get(team_id, 0)
        if points_of is None and not cost:
            # Ни одного начисления у команды — строки итога быть не должно. Ноль очков и
            # отсутствие очков различаются: первое означает сыгранный тур, второе — что
            # играть ещё нечему, и нулевая строка соврала бы про первое.
            #
            # Штраф за трансферы — исключение: он списан решением пользователя, а не игрой,
            # и виден до первого свистка. Спрятать его до появления начислений значило бы
            # показать «−4» задним числом, когда очки уже пошли.
            continue
        points_of = points_of or {}
        squad = effective_squad(rows, appeared, positions, settled=settled, chip=chips.get(team_id))
        points = sum(points_of.get(player_id, 0) for player_id in squad.counted)
        # Капитан уже посчитан один раз в составе, поэтому добавляется разница множителя:
        # ×2 даёт одни лишние очки, тройной капитан — двое.
        captain_bonus = (
            points_of.get(squad.captain_id, 0) * (squad.captain_multiplier - 1)
            if squad.captain_id
            else 0
        )
        scores[team_id] = TeamScore(
            points=points,
            transfer_cost=cost,
            total=points + captain_bonus - cost,
            substitutions=len(squad.substitutions),
        )
    return scores


def _player_points(fantasy_round: FantasyRound) -> dict[int, dict[int, int]]:
    """Неотменённые очки тура по командам и игрокам.

    Скамейка считается наравне со стартом: её очки понадобятся, если автозамена выведет
    игрока на поле, а отбросить их — работа эффективного состава, а не выборки.
    """
    rows = (
        FantasyPointsEntry.objects.filter(round=fantasy_round, is_voided=False)
        .values("team_id", "player_id")
        .annotate(total=Sum("points"))
    )
    points: dict[int, dict[int, int]] = {}
    for row in rows:
        points.setdefault(int(row["team_id"]), {})[int(row["player_id"])] = int(row["total"] or 0)
    return points


def _apply_status(fantasy_round: FantasyRound) -> str:
    """Записать выведенный из матчей статус тура, если он изменился."""
    status = derive_status(fantasy_round)
    if status != fantasy_round.status:
        fantasy_round.status = status
        fantasy_round.save(update_fields=["status", "updated_at"])
    return status


def derive_status(fantasy_round: FantasyRound, now: datetime | None = None) -> str:
    """Статус тура по состоянию его матчей (§4.3).

    Правила, по порядку:

    1. Идёт хотя бы один матч — тур `live`.
    2. Не сыграно ещё ничего — статус не наш: до первого матча туром распоряжаются
       дедлайн и заморозка состава (этап 4), и пересчёту нечего сообщать.
    3. Остался несыгранный матч, который начинается в пределах `postponed_gap()`, — тур
       ещё `live`: воскресный матч не должен на ночь превращать субботние очки в
       «предварительные», а потом обратно.
    4. Иначе `provisional`. Матч, назначенный через два месяца, тур не держит: очки за
       сыгранное показываются сразу, а перенос доначислит их позже (решение kickoff
       этапа 3). `final` из данных не выводится никогда — его ставит человек.
    """
    moment = timezone.now() if now is None else now
    statuses = Match.objects.filter(fantasy_rounds__round=fantasy_round).values_list(
        "status", "kickoff_at"
    )
    rows = list(statuses)

    if any(status in Match.LIVE_STATUSES for status, _ in rows):
        return FantasyRound.Status.LIVE
    if not any(status in TERMINAL_MATCH_STATUSES for status, _ in rows):
        return fantasy_round.status

    soon = moment + postponed_gap()
    # Матч без даты начала тур не держит: пустой `kickoff_at` у источника означает ровно
    # то же, что дата через два месяца, — когда его сыграют, неизвестно, и ждать его
    # незачем. Сыграет — пересчёт доначислит очки и вернёт тур в `provisional` снова.
    waiting = [
        kickoff_at
        for status, kickoff_at in rows
        if status == Match.Status.SCHEDULED and kickoff_at is not None and kickoff_at <= soon
    ]
    return FantasyRound.Status.LIVE if waiting else FantasyRound.Status.PROVISIONAL
