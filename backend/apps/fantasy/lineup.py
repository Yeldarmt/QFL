"""Эффективный состав тура: автозамены, капитан, заморозка после дедлайна (§4.1).

Слой между начислениями и итогом команды. Начисления пишутся всем пятнадцати игрокам
(этап 2), а в зачёт идут очки одиннадцати — тех, кто вышел на поле сам или попал в старт
автозаменой, — и очки капитана удваиваются.

Эффективный состав **вычисляется каждый раз заново**, а не сохраняется решением одного
прогона. Так же устроены отменённые начисления (этап 3), и по той же причине: поздняя
правка заявки у источника меняет, кто вышел на поле, и сохранённая автозамена пережила бы
эту правку — пересчёт перестал бы быть функцией от данных, а §4.3 требует ровно обратного.

Когда автозамены применяются, решает вызывающий флагом `settled`: пока тур идёт,
пользователь видит свой состав таким, каким выставил (решение kickoff этапа 4). Иначе
игрока, который выйдет на замену на 70-й минуте, пришлось бы объявлять несыгравшим на 20-й,
а потом откатывать замену обратно.

Фишки тура (§4.1) меняют ровно то, что решает этот слой, и потому входят в него параметром:
«скамейка в дело» расширяет зачёт до пятнадцати, тройной капитан поднимает множитель до
трёх. Сами фишки живут в `transfers`.
"""

from collections import Counter
from dataclasses import dataclass

from django.db import transaction

from apps.catalog.models import Player
from apps.fantasy.errors import FantasyError
from apps.fantasy.models import FantasyRound, FantasySquad, FantasyTeam
from apps.fantasy.scoring import series_positions
from apps.fantasy.transfers import Chip, TransferOutcome, record_transfers

# Схема стартовой одиннадцатки (§4.1): 11 игроков, ровно один вратарь, минимум три
# защитника, минимум один нападающий. Верхних границ по линиям ТЗ не ставит — их держит
# сам состав из пятнадцати (2 вратаря, 5 защитников, 5 полузащитников, 3 нападающих).
STARTING_SIZE = 11
GOALKEEPERS_ON_PITCH = 1
MIN_DEFENDERS = 3
MIN_FORWARDS = 1

# Во сколько раз считаются очки капитана: ×2 обычно, ×3 с фишкой тройного капитана (§4.1).
CAPTAIN_MULTIPLIER = 2
TRIPLE_CAPTAIN_MULTIPLIER = 3


class FormationError(FantasyError):
    """Стартовая одиннадцатка не соответствует схеме §4.1."""

    default_code = "formation_invalid"


@dataclass(frozen=True, slots=True)
class Substitution:
    """Автозамена: кто не вышел на поле и кто занял его место."""

    out_player_id: int
    in_player_id: int


@dataclass(frozen=True, slots=True)
class EffectiveSquad:
    """Кто из состава приносит команде очки за тур и чьи очки удваиваются.

    `counted` — те одиннадцать, чьи начисления идут в итог: стартовые, кроме заменённых,
    плюс вышедшие им на смену со скамейки. С фишкой «скамейка в дело» их пятнадцать.
    `captain_id` пуст, когда ни капитан, ни вице-капитан на поле не появились: удваивать в
    этом случае нечего.
    """

    counted: frozenset[int]
    captain_id: int | None
    substitutions: tuple[Substitution, ...]
    captain_multiplier: int = CAPTAIN_MULTIPLIER


def formation_is_valid(player_ids: frozenset[int], positions: dict[int, str]) -> bool:
    """Проходит ли одиннадцатка по схеме §4.1.

    Игрок без цены в серии считается несуществующим и схему не наполняет: очки ему не
    начисляются (`scoring.match_awards`), и заполнять им линию значило бы разрешить старт,
    в котором место защитника занято пустотой.
    """
    counts = Counter(positions[pid] for pid in player_ids if pid in positions)
    return (
        sum(counts.values()) == STARTING_SIZE
        and counts[Player.Position.GOALKEEPER] == GOALKEEPERS_ON_PITCH
        and counts[Player.Position.DEFENDER] >= MIN_DEFENDERS
        and counts[Player.Position.FORWARD] >= MIN_FORWARDS
    )


def effective_squad(
    rows: list[FantasySquad],
    appeared: frozenset[int],
    positions: dict[int, str],
    *,
    settled: bool,
    chip: str | None = None,
) -> EffectiveSquad:
    """Состав, который идёт в зачёт, с учётом автозамен, капитана и фишки тура (§4.1).

    Фишки входят сюда параметром, а не вторым расчётом поверх результата: и «скамейка в
    дело», и тройной капитан меняют ровно то, что эта функция и решает, — кто попал в зачёт
    и во сколько раз считается капитан. Посчитанный дважды состав разошёлся бы на первой же
    автозамене.
    """
    if chip == Chip.BENCH_BOOST:
        # Очки всех пятнадцати идут в зачёт (§4.1), поэтому заменять некого: игрок, не
        # вышедший на поле, и так приносит свой ноль, а скамейка — свои очки.
        counted = frozenset(row.player_id for row in rows)
        return EffectiveSquad(
            counted=counted,
            captain_id=_captain(rows, counted, appeared, settled=settled),
            substitutions=(),
            captain_multiplier=CAPTAIN_MULTIPLIER,
        )

    starters = [row for row in rows if row.is_starter]
    counted = frozenset(row.player_id for row in starters)
    substitutions: tuple[Substitution, ...] = ()

    if settled:
        counted, substitutions = _autosubs(rows, counted, appeared, positions)

    return EffectiveSquad(
        counted=counted,
        captain_id=_captain(rows, counted, appeared, settled=settled),
        substitutions=substitutions,
        captain_multiplier=(
            TRIPLE_CAPTAIN_MULTIPLIER if chip == Chip.TRIPLE_CAPTAIN else CAPTAIN_MULTIPLIER
        ),
    )


def _autosubs(
    rows: list[FantasySquad],
    counted: frozenset[int],
    appeared: frozenset[int],
    positions: dict[int, str],
) -> tuple[frozenset[int], tuple[Substitution, ...]]:
    """Заменить не вышедших на поле первыми подходящими игроками скамейки (§4.1).

    Скамейка перебирается в порядке, заданном пользователем, и первый, с кем одиннадцатка
    остаётся законной по схеме, выходит. Замена, ломающая схему, не делается вовсе, и
    несыгравший остаётся в составе с нулём очков — так пользователь, оставивший на скамейке
    одних нападающих, не получает старт без вратаря.

    Замена не делается и тогда, когда стартовая одиннадцатка неполна: подставлять игрока в
    состав, который сам по себе схеме не соответствует, не во что.
    """
    bench = sorted(
        (row for row in rows if not row.is_starter),
        key=lambda row: (row.bench_order is None, row.bench_order or 0, row.player_id),
    )
    available = [row.player_id for row in bench if row.player_id in appeared]
    # Несыгравшие перебираются в порядке идентификатора, а не в том, в каком их вернула БД.
    # `Meta.ordering` состава стартовых между собой не различает — у всех пустой `bench_order`,
    # — и Postgres волен отдать их в любом порядке, который к тому же меняется: `set_squad`
    # переписывает состав целиком при каждой правке. А порядок решает исход: когда двое не
    # вышли на поле, первый забирает подходящего запасного, и второму может не остаться
    # никого, кто не ломает схему. Без сортировки один и тот же тур давал бы разные очки на
    # разных прогонах — ровно то, чего §4.3 запрещает, требуя результат как функцию от данных.
    missing = sorted(
        row.player_id for row in rows if row.is_starter and row.player_id not in appeared
    )

    substitutions: list[Substitution] = []
    for out_player_id in missing:
        for in_player_id in available:
            candidate = (counted - {out_player_id}) | {in_player_id}
            if formation_is_valid(candidate, positions):
                counted = candidate
                available.remove(in_player_id)
                substitutions.append(Substitution(out_player_id, in_player_id))
                break
    return counted, tuple(substitutions)


def _captain(
    rows: list[FantasySquad],
    counted: frozenset[int],
    appeared: frozenset[int],
    *,
    settled: bool,
) -> int | None:
    """Чьи очки удваиваются: капитан, а если он не вышел на поле — вице-капитан (§4.1).

    Пока тур идёт, подмены нет: капитан ещё может выйти на замену, и объявлять его
    несыгравшим рано. Очков он в этот момент не заработал, поэтому удвоение ничего не
    меняет, — но пользователь видит на своём капитане повязку, а не молча снятую.
    """
    captain_id = next((row.player_id for row in rows if row.is_captain), None)
    if not settled:
        return captain_id if captain_id in counted else None

    vice_captain_id = next((row.player_id for row in rows if row.is_vice_captain), None)
    for candidate in (captain_id, vice_captain_id):
        if candidate is not None and candidate in counted and candidate in appeared:
            return candidate
    return None


@transaction.atomic
def set_squad(
    team: FantasyTeam,
    fantasy_round: FantasyRound,
    *,
    starters: list[int],
    bench: list[int],
    captain_id: int,
    vice_captain_id: int,
) -> TransferOutcome:
    """Записать состав команды на тур, если тур ещё открыт; вернуть цену трансферов.

    Единственная точка изменения состава: заморозка обязана быть проверена ровно один раз и
    ровно здесь, иначе следующий вызывающий про неё забудет. Неделя 5 подключает к этой
    функции эндпоинт и добавляет свою часть валидации — бюджет, пятнадцать игроков и не
    больше трёх из клуба (§10, неделя 5); здесь проверяется то, чем распоряжается этот
    этап: схема стартовой одиннадцатки, порядок скамейки и повязки.

    Трансферы считаются здесь же и по той же причине: трансфер — это разница между новым
    составом и составом прошлого тура (решение kickoff этапа 5), и посчитать её где-то ещё
    значило бы прочитать состав второй раз, уже не зная, что именно изменил пользователь.
    """
    if fantasy_round.series_id != team.series_id:
        # Команда живёт в одной серии, и состав в туре чужой обошёл бы всё, что серия
        # определяет: свои цены, свои правила начисления, свой порядок туров и своё
        # накопление трансферов. Дешевле не пустить, чем потом объяснять очки.
        raise FormationError("Тур принадлежит другой серии.")
    fantasy_round.assert_open()

    positions = series_positions(fantasy_round.series_id)
    if not formation_is_valid(frozenset(starters), positions):
        raise FormationError(
            "Стартовая одиннадцатка не проходит по схеме: 11 игроков, "
            "1 вратарь, минимум 3 защитника и 1 нападающий."
        )
    if captain_id not in starters or vice_captain_id not in starters:
        raise FormationError("Капитан и вице-капитан выбираются из стартовой одиннадцатки.")
    if captain_id == vice_captain_id:
        raise FormationError("Капитан и вице-капитан — разные игроки.")

    FantasySquad.objects.filter(team=team, round=fantasy_round).delete()
    FantasySquad.objects.bulk_create(
        [
            FantasySquad(
                team=team,
                round=fantasy_round,
                player_id=player_id,
                is_starter=True,
                is_captain=player_id == captain_id,
                is_vice_captain=player_id == vice_captain_id,
            )
            for player_id in starters
        ]
        + [
            FantasySquad(
                team=team,
                round=fantasy_round,
                player_id=player_id,
                is_starter=False,
                bench_order=order,
            )
            for order, player_id in enumerate(bench, start=1)
        ]
    )
    return record_transfers(team, fantasy_round, frozenset(starters) | frozenset(bench))


def carry_over_squads(fantasy_round: FantasyRound) -> int:
    """Перенести составы прошлого тура в этот и вернуть число перенесённых команд.

    Команда живёт от тура к туру, а не собирается заново (решение kickoff этапа 4):
    пользователь, не заходивший в приложение, играет тем же составом, а не остаётся без
    очков. Перенос делается в момент заморозки — до неё состав следующего тура ещё может
    быть выставлен вручную, и копия затёрла бы его.

    Прошлый тур ищется по дедлайну, а не по номеру (`FantasyRound.previous_in_series`): в
    сезоне-2026 тур 23 играется 16 октября, между турами 28 и 29, и «предыдущий по номеру»
    дал бы состав тура, который ещё не состоялся.
    """
    previous = fantasy_round.previous_in_series()
    if previous is None:
        return 0

    already_set = set(
        FantasySquad.objects.filter(round=fantasy_round).values_list("team_id", flat=True)
    )
    rows = [
        FantasySquad(
            team_id=row.team_id,
            round=fantasy_round,
            player_id=row.player_id,
            is_starter=row.is_starter,
            bench_order=row.bench_order,
            is_captain=row.is_captain,
            is_vice_captain=row.is_vice_captain,
        )
        for row in FantasySquad.objects.filter(round=previous).exclude(team_id__in=already_set)
    ]
    FantasySquad.objects.bulk_create(rows)
    return len({row.team_id for row in rows})
