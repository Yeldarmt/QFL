"""Трансферы с накоплением и фишки серии (§4.1).

Трансфер здесь — **вывод, а не команда**. Пользователь на экране «Моя команда» тянет
игроков мышью (§8) и не нажимает «сделать трансфер»; то, что он сделал, видно диффом
нового состава против состава прошлого тура. Отсюда два следствия, ради которых модуль и
устроен именно так (решение kickoff этапа 5).

Первое: строки трансферов тура переписываются целиком при каждой правке состава, а не
дописываются. Правка туда-обратно даёт ноль трансферов **по построению** — это та же
конструкция, которой этап 3 добился идемпотентности пересчёта, и по той же причине:
свойство должно держаться устройством, а не тем, что код не забыл вычесть обратно.

Второе: остаток бесплатных трансферов **вычисляется** проходом по турам серии, а не
хранится убывающим счётчиком. `FantasyTeam.free_transfers` остаётся снимком для показа —
как `FantasyRoundScore` хранит снимок итога, пересчитываемого из начислений.

Числа §4.1 — один бесплатный в тур, потолок два, минус четыре за каждый сверх — стоят
здесь константами, а не в `ScoringRules`. `ScoringRules` описывает таблицу §4.2 «событие ×
позиция», и её состав спрашивается у возможностей провайдера; цена трансфера от источника
данных не зависит вовсе, а «накопление до двух» — часть формулировки правила, а не
настройка (та же граница, по которой `GOALS_CONCEDED_STEP` остался константой на этапе 2).
"""

from dataclasses import dataclass

from django.db import models, transaction
from django.db.models import Count, QuerySet

from apps.fantasy.errors import FantasyError
from apps.fantasy.models import (
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
)
from apps.fantasy.scoring import series_positions

FREE_TRANSFERS_PER_ROUND = 1
FREE_TRANSFERS_CAP = 2
TRANSFER_PENALTY = 4

# §4.1 даёт Wildcard серии «длиннее 8 туров», то есть от девяти. Считается число
# фактически созданных туров, а не `end_round − start_round + 1` (решение kickoff этапа 5):
# расписание серии пропускает туры, которые уже идут на момент её старта (тур 24 в
# сезоне-2026), и играет пользователь те туры, что есть, а не те, что попали в диапазон
# номеров.
WILDCARD_MIN_ROUNDS = 9


class Chip(models.TextChoices):
    """Фишки §4.1 — по одной на серию."""

    TRIPLE_CAPTAIN = "triple_captain", "Тройной капитан"
    BENCH_BOOST = "bench_boost", "Скамейка в дело"
    WILDCARD = "wildcard", "Wildcard"


class ChipError(FantasyError):
    """Фишку нельзя сыграть: уже потрачена в серии, недоступна или тур занят другой."""

    default_code = "chip_unavailable"


@dataclass(frozen=True, slots=True)
class TransferOutcome:
    """Что вышло из правки состава: сколько трансферов, чего они стоили, что осталось.

    Возвращается наружу, чтобы неделя 5 показала пользователю «2 трансфера, −4 очка,
    бесплатных не осталось» готовым числом, а не пересчитывала дифф второй раз своим кодом.
    """

    transfers: int
    cost: int
    free_left: int


def series_rounds(series_id: int) -> list[int]:
    """Туры серии в порядке игры — по дедлайну, а не по номеру.

    Порядок номеров врёт: в сезоне-2026 тур 23 играется 16 октября, между турами 28 и 29
    (решение kickoff этапа 4). Накопление трансферов идёт по порядку игры, иначе тур 23
    выдал бы бесплатный трансфер раньше, чем состоялся тур 25.
    """
    return list(
        FantasyRound.objects.filter(series_id=series_id)
        .order_by("deadline_at", "round")
        .values_list("pk", flat=True)
    )


def wildcard_available(series: FantasySeries) -> bool:
    """Длиннее ли серия восьми туров (§4.1) — по фактически созданным турам."""
    return FantasyRound.objects.filter(series=series).count() >= WILDCARD_MIN_ROUNDS


def chip_of_round(team: FantasyTeam, fantasy_round: FantasyRound) -> str | None:
    """Какая фишка сыграна командой в этом туре, если сыграна."""
    return next(
        (code for code, round_id in team.chips_used.items() if round_id == fantasy_round.pk),
        None,
    )


def chips_of_round(fantasy_round: FantasyRound, team_ids: list[int]) -> dict[int, str]:
    """Фишки всех перечисленных команд в этом туре — одним запросом.

    Читается по списку команд тура, а не по всей серии: пересчёт и так держит бюджет
    запросов независимым от числа команд, и лишний проход по таблице команд серии этого
    свойства не даёт.
    """
    rows = FantasyTeam.objects.filter(pk__in=team_ids).values_list("pk", "chips_used")
    return {
        team_id: code
        for team_id, chips_used in rows
        for code, round_id in chips_used.items()
        if round_id == fantasy_round.pk
    }


@transaction.atomic
def play_chip(team: FantasyTeam, fantasy_round: FantasyRound, chip: str) -> None:
    """Сыграть фишку в туре, пока тур открыт (§4.1).

    Команда читается под блокировкой: проверка «фишка ещё не потрачена» и запись обязаны
    быть одним решением, иначе две правки подряд израсходовали бы одну фишку на два тура.

    Повторный вызов на том же туре — не ошибка, а то же самое состояние: пользователь,
    нажавший кнопку дважды, не должен получать отказ там, где ничего не изменилось.
    """
    fantasy_round.assert_same_series(team)
    fantasy_round.assert_open()
    if chip not in Chip.values:
        raise ChipError(f"Неизвестная фишка: {chip!r}.")
    if chip == Chip.WILDCARD and not wildcard_available(fantasy_round.series):
        raise ChipError(
            f"Wildcard доступен только серии длиннее {WILDCARD_MIN_ROUNDS - 1} туров (§4.1)."
        )

    locked = FantasyTeam.objects.select_for_update().get(pk=team.pk)
    spent_on = locked.chips_used.get(chip)
    if spent_on is not None and spent_on != fantasy_round.pk:
        raise ChipError(f"Фишка «{Chip(chip).label}» уже сыграна в этой серии.", code="chip_spent")
    # Одна фишка на тур. §4.1 этого прямо не запрещает, но и не разрешает совмещать, а
    # «скамейка в дело» вместе с тройным капитаном — это разовый всплеск, который не с чем
    # сравнивать в таблице лиги. Запрет обратим (снять его позже никого не обидит),
    # разрешение — нет: отобрать уже начисленное нельзя. Вынесено на подтверждение.
    occupied = next(
        (code for code, round_id in locked.chips_used.items() if round_id == fantasy_round.pk),
        None,
    )
    if occupied is not None and occupied != chip:
        raise ChipError(
            f"В туре {fantasy_round.round} уже сыграна фишка «{Chip(occupied).label}»: "
            "в одном туре играет одна."
        )

    locked.chips_used[chip] = fantasy_round.pk
    locked.save(update_fields=["chips_used", "updated_at"])
    team.chips_used = locked.chips_used
    price_transfers(team, fantasy_round)


@transaction.atomic
def cancel_chip(team: FantasyTeam, fantasy_round: FantasyRound) -> str | None:
    """Снять фишку с тура, пока он открыт; вернуть снятую или `None` (решение kickoff).

    Фишек на серию три, и необратимое включение означало бы, что один ошибочный тап
    отбирает одну из них до конца серии. Момент фиксации тот же, что у состава: до дедлайна
    правится, после — факт.
    """
    fantasy_round.assert_same_series(team)
    fantasy_round.assert_open()
    locked = FantasyTeam.objects.select_for_update().get(pk=team.pk)
    played: str | None = next(
        (code for code, round_id in locked.chips_used.items() if round_id == fantasy_round.pk),
        None,
    )
    if played is None:
        return None

    del locked.chips_used[played]
    locked.save(update_fields=["chips_used", "updated_at"])
    team.chips_used = locked.chips_used
    price_transfers(team, fantasy_round)
    return played


def free_transfers_for(team: FantasyTeam, fantasy_round: FantasyRound) -> int:
    """Сколько бесплатных трансферов у команды на входе в тур (§4.1).

    Считается на входе, то есть без учёта трансферов самого этого тура: иначе число
    менялось бы по ходу правки состава и цена второго трансфера зависела бы от того, в
    каком порядке пользователь двигал игроков.
    """
    return _accumulate(
        series_rounds(team.series_id),
        fantasy_round.pk,
        _transfers_by_round(FantasyTransfer.objects.filter(team=team)).get(team.pk, {}),
        team.chips_used.get(Chip.WILDCARD),
    )


def free_transfers_by_team(fantasy_round: FantasyRound) -> dict[int, int]:
    """То же, что `free_transfers_for`, но сразу для всех команд серии — тремя запросами.

    Нужен заморозке: она проходит по турам раз в минуту (§6.4), и вызов на каждую команду
    отдельно вернул бы линейную цену тика, от которой этап 3 избавлялся массовым апсертом.
    """
    rounds = series_rounds(fantasy_round.series_id)
    teams = FantasyTeam.objects.filter(series_id=fantasy_round.series_id).values_list(
        "pk", "chips_used"
    )
    used = _transfers_by_round(
        FantasyTransfer.objects.filter(team__series_id=fantasy_round.series_id)
    )
    return {
        team_id: _accumulate(
            rounds, fantasy_round.pk, used.get(team_id, {}), chips_used.get(Chip.WILDCARD)
        )
        for team_id, chips_used in teams
    }


def refresh_free_transfers(fantasy_round: FantasyRound) -> int:
    """Обновить снимок `FantasyTeam.free_transfers` под указанный тур; вернуть число команд.

    Снимок существует ради экрана «Моя команда», где остаток трансферов виден всегда (§8).
    Источник правды — `free_transfers_for`; поле обновляется в момент заморозки, потому что
    именно тогда остаток меняется у всех сразу, в том числе у тех, кто в приложение не
    заходил.
    """
    free = free_transfers_by_team(fantasy_round)
    teams = list(FantasyTeam.objects.filter(pk__in=free.keys()))
    for team in teams:
        team.free_transfers = free[team.pk]
    FantasyTeam.objects.bulk_update(teams, ["free_transfers", "updated_at"])
    return len(teams)


def transfer_costs(fantasy_round: FantasyRound) -> dict[int, int]:
    """Штраф за трансферы каждой команды в туре — одним запросом."""
    rows = (
        FantasyTransfer.objects.filter(round=fantasy_round)
        .values("team_id")
        .annotate(cost=models.Sum("cost"))
    )
    return {int(row["team_id"]): int(row["cost"] or 0) for row in rows}


@transaction.atomic
def record_transfers(
    team: FantasyTeam,
    fantasy_round: FantasyRound,
    player_ids: frozenset[int],
    positions: dict[int, str] | None = None,
) -> TransferOutcome:
    """Переписать трансферы команды в туре по диффу состава против прошлого тура (§4.1).

    [positions] — замороженные позиции серии, если вызывающий их уже прочитал (`set_squad`
    читает: по ним же он проверяет схему). Иначе спрашиваются здесь.

    Первый тур серии трансферов не порождает: прошлого состава нет, и пятнадцать пришедших
    игроков — это сбор команды, а не пятнадцать трансферов по −4. Так же читается и приход
    команды в середине серии.

    Диффом считается **множество**, а не последовательность правок: пользователь, убравший
    игрока и вернувшего его обратно, трансфера не сделал.
    """
    before = frozenset(last_squad_before(team, fantasy_round))
    FantasyTransfer.objects.filter(team=team, round=fantasy_round).delete()
    if not before:
        # Сбор команды, а не трансферы, — но остаток бесплатных всё равно считается общей
        # функцией, а не объявляется нулём. Команда, пришедшая в серию посреди неё, накопила
        # столько же, сколько все остальные, и соврать ей на первом же экране нельзя.
        return price_transfers(team, fantasy_round)

    if positions is None:
        positions = series_positions(fantasy_round.series_id)
    pairs = _pair_departures(before - player_ids, player_ids - before, positions)
    FantasyTransfer.objects.bulk_create(
        FantasyTransfer(team=team, round=fantasy_round, player_out_id=out_id, player_in_id=in_id)
        for out_id, in_id in pairs
    )
    return price_transfers(team, fantasy_round)


def last_squad_before(team: FantasyTeam, fantasy_round: FantasyRound) -> list[int]:
    """Последний состав команды до этого тура — тот, против которого считается дифф.

    Публичная, потому что спрашивают об этом двое и об одном и том же: дифф трансферов здесь
    и проверка бюджета в `lineup` (бюджет перепроверяется ровно тогда, когда набор изменился,
    то есть когда трансферы непусты). Две своих формулы «что было раньше» означали бы, что
    однажды трансферы посчитаются от одного состава, а деньги — от другого.

    Ищется не «предыдущий тур серии», а **последний тур, в котором состав у команды есть**.
    Разница видна на туре через один: составы правятся у любого открытого тура, и
    пользователь, выставивший состав сразу на тур после следующего, сравнивался бы с
    пустотой — а пустой прошлый состав движок читает как сбор команды, то есть пятнадцать
    игроков бесплатно. Заморозка позже перенесла бы снимок в пропущенный тур, но цена
    трансферов уже была бы посчитана и обнулена.
    """
    last_round_id = (
        FantasySquad.objects.filter(
            team=team,
            round__series_id=fantasy_round.series_id,
            round__deadline_at__lt=fantasy_round.deadline_at,
        )
        .order_by("-round__deadline_at", "-round__round")
        .values_list("round_id", flat=True)
        .first()
    )
    if last_round_id is None:
        return []
    return list(
        FantasySquad.objects.filter(team=team, round_id=last_round_id).values_list(
            "player_id", flat=True
        )
    )


def price_transfers(team: FantasyTeam, fantasy_round: FantasyRound) -> TransferOutcome:
    """Проставить цену трансферам тура: бесплатные — ноль, каждый сверх — штраф (§4.1).

    Цена **пересчитывается**, а не назначается в момент трансфера, и вызывать эту функцию
    обязан каждый, кто меняет её вход, — не только правка состава, но и фишка. Wildcard,
    сыгранный после того, как состав уже поправлен, иначе оставил бы штраф проставленным:
    пользователь нажал бы «безлимитные трансферы» и всё равно потерял двенадцать очков.

    Накопленные бесплатные трансферы Wildcard не тратит — их пропускает `_accumulate`.

    Здесь же обновляется снимок `FantasyTeam.free_transfers`: он производный, и держать его
    в согласии с расчётом обязан тот, кто расчёт делает. Разъехавшись, снимок не ошибётся
    молча — он покажет пользователю чужое число ровно на том экране, где решают, менять ли
    игрока.
    """
    rows = list(FantasyTransfer.objects.filter(team=team, round=fantasy_round).order_by("pk"))
    free = free_transfers_for(team, fantasy_round)
    paid = chip_of_round(team, fantasy_round) != Chip.WILDCARD
    for index, row in enumerate(rows):
        row.cost = TRANSFER_PENALTY if paid and index >= free else 0
    FantasyTransfer.objects.bulk_update(rows, ["cost", "updated_at"])

    made = len(rows)
    free_left = max(0, free - made) if paid else free
    if team.free_transfers != free_left:
        team.free_transfers = free_left
        team.save(update_fields=["free_transfers", "updated_at"])
    return TransferOutcome(
        transfers=made,
        cost=TRANSFER_PENALTY * max(0, made - free) if paid else 0,
        free_left=free_left,
    )


def _accumulate(
    rounds: list[int], target_id: int, used: dict[int, int], wildcard_round: int | None
) -> int:
    """Остаток бесплатных на входе в тур `target_id` — проходом по турам серии.

    Первый тур серии бесплатного трансфера не даёт: он не следующий за чем-то, а тот, в
    котором команда собирается. Дальше каждый тур добавляет один, потолок два (§4.1).
    """
    free = 0
    for index, round_id in enumerate(rounds):
        if index:
            free = min(FREE_TRANSFERS_CAP, free + FREE_TRANSFERS_PER_ROUND)
        if round_id == target_id:
            return free
        if round_id != wildcard_round:
            free = max(0, free - used.get(round_id, 0))
    return 0


def _transfers_by_round(rows: QuerySet[FantasyTransfer]) -> dict[int, dict[int, int]]:
    """Сколько трансферов сделано — по командам и турам, одним запросом."""
    counted = rows.values("team_id", "round_id").annotate(made=Count("pk"))
    by_team: dict[int, dict[int, int]] = {}
    for row in counted:
        by_team.setdefault(int(row["team_id"]), {})[int(row["round_id"])] = int(row["made"])
    return by_team


def _pair_departures(
    out_ids: frozenset[int], in_ids: frozenset[int], positions: dict[int, str]
) -> list[tuple[int, int]]:
    """Кто кого заменил: сначала совпадения по позиции, потом остаток.

    На число трансферов и на штраф разбиение не влияет — влияет только на то, что
    пользователь прочтёт в истории. Вратарь, ушедший «в обмен» на нападающего, читался бы
    как ошибка движка, хотя ушли и пришли ровно те, кого он выбрал.
    """
    incoming = sorted(in_ids)
    pairs: list[tuple[int, int]] = []
    unmatched: list[int] = []
    for out_id in sorted(out_ids):
        same = next((pid for pid in incoming if positions.get(pid) == positions.get(out_id)), None)
        if same is None:
            unmatched.append(out_id)
            continue
        incoming.remove(same)
        pairs.append((out_id, same))
    pairs += list(zip(unmatched, incoming, strict=False))
    return pairs
