"""Пересчёт очков тура: начисления, итог команды, жизненный цикл статусов (§4.3).

§4.3 называет эту часть самой важной технически, и требование к ней ровно одно:
**повторный запуск на тех же данных даёт тот же результат**. Здесь это обеспечено
конструкцией, а не аккуратностью — пересчёт целиком является функцией от данных матчей,
составов и ручных корректировок. Ничего «накопленного» между запусками нет: начисления тура
удаляются и считаются заново, включая начисления за отменённые после VAR события
(`Award.is_voided`), поэтому третий запуск не может отличаться от первого. Ручная
корректировка (§4.3) свойство не ломает именно потому, что входит сюда данными, а не
правкой результата.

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

from apps.fantasy.adjustments import active_adjustments
from apps.fantasy.lineup import Substitution, effective_squad
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundScore,
    FantasySquad,
)
from apps.fantasy.ranking import rank_by
from apps.fantasy.scoring import award_round_points, series_positions
from apps.fantasy.transfers import chips_of_round, transfer_costs
from apps.matches.models import Match

# Матч, после которого в туре уже нечего ждать.
TERMINAL_MATCH_STATUSES = (Match.Status.FINISHED, Match.Status.TECHNICAL_DEFEAT)

# Статусы, в которых тур считается доигранным: матчей, которые ещё принесут очки, в нём не
# осталось. Только в этот момент применяются автозамены и подмена капитана (§4.1).
SETTLED_STATUSES = (FantasyRound.Status.PROVISIONAL, FantasyRound.Status.FINAL)
# Тур, в котором матчи уже шли: команда с составом в нём сыграла, даже если ни один её
# игрок на поле не вышел, и строка итога у неё есть — с нулём (`AC-3.5` закрытого теста).
PLAYED_STATUSES = (FantasyRound.Status.LIVE, *SETTLED_STATUSES)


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
        locked,
        awarded.appeared,
        settled=status in SETTLED_STATUSES,
        played=status in PLAYED_STATUSES,
        positions=positions,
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


@transaction.atomic
def apply_adjustments(fantasy_round: FantasyRound) -> dict[int, int]:
    """Применить ручные корректировки тура к итогам, не пересчитывая начисления (§4.3).

    Узкий путь рядом с полным пересчётом нужен по одной причине: `recalculate_round`
    зафиксированный тур не трогает вовсе, а главный случай корректировки — как раз
    зафиксированный тур. Спор разбирают через сутки после `final`, и требовать ради правки
    расфиксации значило бы пустить поздний ответ источника переписать очки, на которых уже
    построена таблица лиги, — то есть отменить смысл фиксации.

    Поэтому здесь пересчитывается ровно то, что зависит от корректировки: её сумма в строке
    итога, сам итог и места команд в туре. Начисления не читаются и не пишутся, и `final`
    продолжает защищать их от источника, не запирая администратора.

    Итог правится разностью (`total - прежняя сумма + новая`), а не собирается из слагаемых
    заново: лишние очки капитана в строке отдельно не хранятся, и вывести их обратно из
    `points` было бы вторым, расходящимся определением итога.

    Тур блокируется тем же `select_for_update`, что и в полном пересчёте: иначе тик,
    начавшийся между чтением сумм и записью итогов, затёр бы корректировку своей версией
    строки. Возвращает изменившиеся дельты — тем же словарём, что `RoundRecalculation.changed`,
    чтобы корректирующему пушу недели 7 было всё равно, откуда пришло изменение.
    """
    locked = FantasyRound.objects.select_for_update().get(pk=fantasy_round.pk)
    totals = active_adjustments(locked)
    rows = list(FantasyRoundScore.objects.filter(round=locked))
    known = {row.team_id for row in rows}
    rows.extend(
        FantasyRoundScore(team_id=team_id, round=locked)
        for team_id, delta in totals.items()
        if team_id not in known and delta
    )

    changed: dict[int, int] = {}
    for row in rows:
        delta = totals.get(row.team_id, 0)
        if delta == row.adjustment:
            continue
        changed[row.team_id] = delta - row.adjustment
        row.total = row.total - row.adjustment + delta
        row.adjustment = delta

    groundless = _groundless(locked, rows, changed)
    rows = [row for row in rows if row.team_id not in groundless]

    # Места пересчитываются всегда, даже когда своя сумма команды не изменилась: корректировка
    # одной команде двигает в туре всех, кто стоял рядом с ней в таблице.
    ranks = _ranks({row.team_id: row.total for row in rows})
    for row in rows:
        row.rank = ranks[row.team_id]

    FantasyRoundScore.objects.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["team", "round"],
        update_fields=["adjustment", "total", "rank", "updated_at"],
    )
    if groundless:
        FantasyRoundScore.objects.filter(round=locked, team_id__in=groundless).delete()
    return changed


def _groundless(
    fantasy_round: FantasyRound, rows: list[FantasyRoundScore], changed: dict[int, int]
) -> set[int]:
    """Команды, чья строка итога после отмены корректировки осталась стоять ни на чём.

    Основание у строки то же, что в `_team_scores`: хотя бы одно неотменённое начисление,
    штраф за трансферы или действующая корректировка. Правило то же, а спрашивается иначе —
    запросом, а не из памяти, — потому что узкий путь корректировки начислений не читает
    вовсе; это вторая и последняя его запись.

    Без уборки строка «сыграл и набрал ноль» оставалась бы у команды, которая в туре не
    играла, и разница эта видна пользователю прямо: расшифровка отдаёт `total: null` тому,
    кто не играл, и `total: 0` тому, кто играл и не набрал. На незафиксированном туре лишнюю
    строку убрал бы следующий полный пересчёт, но зафиксированный он не трогает вовсе —
    значит убирать надо здесь, иначе ноль останется навсегда.

    Кандидаты — только те, у кого корректировка в этом вызове обнулилась: строку, которой
    корректировка не касалась, завёл полный пересчёт, и основание у неё своё. Поэтому
    запросом дело кончается редко, а не на каждой правке.

    Состав в сыгранном туре — тоже основание, то же, что в `_team_scores`: команда тур
    сыграла, пусть и без единого вышедшего игрока.
    """
    candidates = {
        row.team_id
        for row in rows
        if row.team_id in changed
        and row.adjustment == 0
        and row.points == 0
        and row.transfer_cost == 0
    }
    if not candidates:
        return set()
    grounded = set(
        FantasyPointsEntry.objects.filter(
            round=fantasy_round, team_id__in=candidates, is_voided=False
        ).values_list("team_id", flat=True)
    )
    if fantasy_round.status in PLAYED_STATUSES:
        grounded |= set(
            FantasySquad.objects.filter(round=fantasy_round, team_id__in=candidates).values_list(
                "team_id", flat=True
            )
        )
    return candidates - grounded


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
    played: bool,
    positions: dict[int, str],
) -> tuple[dict[int, int], int]:
    """Записать итог каждой команды за тур и вернуть его.

    Итог собирается из четырёх слоёв. `points` — то, что заработали игроки эффективного
    состава: одиннадцать стартовых с учётом автозамен, а с фишкой «скамейка в дело» — все
    пятнадцать (§4.1). `total` — то, что видит пользователь: плюс лишние очки капитана
    (×2, с тройным капитаном ×3), минус штраф за трансферы сверх бесплатных и плюс сумма
    ручных корректировок (§4.3).

    Корректировки читаются здесь как обычные входные данные — в этом весь их смысл. Пересчёт
    остаётся функцией от данных, а значит третий его запуск подряд по-прежнему равен первому;
    правка же строки начисления сама себя стёрла бы на следующем тике.

    Строки команд, у которых начислений не осталось, удаляются: команда без единого очка
    и команда, чей состав распался, — разные вещи, и нулевая строка, оставшаяся от
    прошлого запуска, соврала бы про первую. В сыгранном туре (`played`) у команды с
    составом строка есть всегда — см. `_team_scores`.

    Место за тур пишется здесь же и стоит ноль дополнительных запросов: итоги всех команд
    тура уже собраны в памяти, и место — их сортировка. Отдельная задача после фиксации
    тура (второй рассмотренный вариант) отвергнута на kickoff этапа 5: `final` ставит
    человек, а таблицу §4.4 показывает во время идущего тура — место не появлялось бы
    неделями.
    """
    scored = _team_scores(
        fantasy_round, appeared, settled=settled, played=played, positions=positions
    )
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
                adjustment=score.adjustment,
                total=score.total,
                rank=ranks[team_id],
                # Расклад зачёта пишется вместе с итогом и переписывается на каждом тике —
                # он такой же результат пересчёта, как сами очки, и разойтись с ними не
                # может по построению (решение kickoff этапа 6 недели 6). Список
                # сортируется: строка итога не должна отличаться от прошлой порядком
                # множества, иначе `updated_at` дёргался бы на каждом тике без изменений.
                counted_ids=sorted(score.counted),
                captain_id=score.captain_id,
                captain_multiplier=score.captain_multiplier,
                # Ключи `player_out`/`player_in`, а не `out`/`in`: из контракта генерируется
                # Dart-клиент, а `in` в Dart — зарезервированное слово.
                substitutions=[
                    {"player_out": sub.out_player_id, "player_in": sub.in_player_id}
                    for sub in score.substitutions
                ],
            )
            for team_id, score in scored.items()
        ],
        update_conflicts=True,
        unique_fields=["team", "round"],
        update_fields=[
            "points",
            "transfer_cost",
            "adjustment",
            "total",
            "rank",
            "counted_ids",
            "captain",
            "captain_multiplier",
            "substitutions",
            "updated_at",
        ],
    )
    FantasyRoundScore.objects.filter(round=fantasy_round).exclude(
        team_id__in=scored.keys()
    ).delete()
    return (
        {team_id: score.total for team_id, score in scored.items()},
        sum(len(score.substitutions) for score in scored.values()),
    )


def _ranks(totals: dict[int, int]) -> dict[int, int]:
    """Места по итогам: равные суммы делят место, следующее за ними пропускается (1, 1, 3).

    Спортивная конвенция и поведение FPL, откуда придёт ядро аудитории (§2.1): место
    читается как «сколько человек надо мной, плюс один». Порядок «без пропусков» (1, 1, 2)
    отвергнут на kickoff этапа 5 — при десяти одинаковых суммах одиннадцатый оказывался бы
    «вторым», имея над собой десятерых.

    То же правило и в таблицах лиг, но там оно выражено оконной функцией `Rank()`
    (`leagues.py`): здесь считать в Python бесплатно, потому что итоги уже в памяти, а
    таблица лиги ранжирует то, чего в памяти нет и чему незачем там оказываться. Сам подсчёт
    — в `ranking.rank_by`, общем с `battle._placed` (сведены финальным дедуп-пассом недели 12).
    """
    return {
        team_id: place
        for (team_id, _total), place in rank_by(
            totals.items(), sort_key=lambda item: -item[1], rank_key=lambda item: item[1]
        )
    }


@dataclass(frozen=True, slots=True)
class TeamScore:
    """Итог одной команды за тур: заработанное игроками, расклад зачёта и то, что в таблицу.

    Расклад (`counted`, `captain_id`, `captain_multiplier`, `substitutions`) не украшение
    итога, а его объяснение: расшифровка §4.3 обязана показать строки, складывающиеся ровно
    в `total`, и без него клиент не знает, чьи начисления в сумму вошли (решение kickoff
    этапа 6 недели 6).
    """

    points: int
    transfer_cost: int
    adjustment: int
    total: int
    counted: frozenset[int]
    captain_id: int | None
    captain_multiplier: int
    substitutions: tuple[Substitution, ...]


def _team_scores(
    fantasy_round: FantasyRound,
    appeared: frozenset[int],
    *,
    settled: bool,
    played: bool,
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
    adjustments = active_adjustments(fantasy_round)

    scores: dict[int, TeamScore] = {}
    for team_id, rows in squads.items():
        points_of = per_player.get(team_id)
        cost = costs.get(team_id, 0)
        adjustment = adjustments.get(team_id, 0)
        if points_of is None and not cost and not adjustment and not played:
            # Ни одного начисления у команды до начала тура — строки итога быть не должно.
            # Ноль очков и отсутствие очков различаются: первое означает сыгранный тур,
            # второе — что играть ещё нечему, и нулевая строка соврала бы про первое.
            #
            # В сыгранном туре строка нужна и без начислений: состав, в котором никто не
            # вышел на поле, сыграл на ноль, и без строки команда выпадала бы из итогов и
            # мест тура вместо последнего места (`AC-3.5` закрытого теста, прогон AC-2.5).
            #
            # Штраф за трансферы — исключение: он списан решением пользователя, а не игрой,
            # и виден до первого свистка. Спрятать его до появления начислений значило бы
            # показать «−4» задним числом, когда очки уже пошли. Ручная корректировка (§4.3) —
            # исключение по той же причине: её тоже поставил человек, а не матч.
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
            adjustment=adjustment,
            total=points + captain_bonus - cost + adjustment,
            counted=squad.counted,
            captain_id=squad.captain_id,
            # Множитель без капитана — единица: удвоения не было, и двойка в этой строке
            # заставила бы расшифровку показать бонус там, где его не начисляли.
            captain_multiplier=squad.captain_multiplier if squad.captain_id else 1,
            substitutions=squad.substitutions,
        )

    # Команда с корректировкой, но без состава в этом туре: заведена, играть начнёт позже, а
    # очки ей уже поправили. Без этой ветки строка итога не появилась бы вовсе — корректировка
    # молча пропала бы, то есть отказала бы ровно в том случае, ради которого экран и делается.
    for team_id, adjustment in adjustments.items():
        if team_id in scores or not adjustment:
            continue
        scores[team_id] = TeamScore(
            points=0,
            transfer_cost=0,
            adjustment=adjustment,
            total=adjustment,
            counted=frozenset(),
            captain_id=None,
            captain_multiplier=1,
            substitutions=(),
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
