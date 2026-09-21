"""Команда пользователя глазами API: создание, поиск, состав тура и расшифровка очков.

Вьюхи не должны знать ни как команда находится по токену, ни из чего собирается
расшифровка (§11). Здесь — четыре ответа, которых просит HTTP-слой, и ни одного правила
игры: правила живут в `lineup.py` и `transfers.py`, а этот модуль их только зовёт.

Владение выражено одним способом на весь модуль — парой «пользователь + серия». Команда
никогда не ищется по идентификатору из запроса (инвариант входа 1): подстановка чужого
`team_id` иначе означала бы правку чужого состава и трату чужих фишек.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.catalog.models import Team
from apps.fantasy import series as series_selectors
from apps.fantasy.errors import FantasyError
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    PlayerPrice,
)
from apps.fantasy.transfers import chip_of_round, free_transfers_for, last_squad_before
from apps.matches.models import Match


class TeamExistsError(FantasyError):
    """В одной серии у пользователя одна команда."""

    default_code = "team_exists"


def team_of(user: User, series: FantasySeries) -> FantasyTeam | None:
    """Команда пользователя в серии или `None`, если он её ещё не завёл."""
    return FantasyTeam.objects.filter(user=user, series=series).first()


def create_team(user: User, series: FantasySeries, name: str) -> FantasyTeam:
    """Завести команду пользователя в серии.

    Отдельным действием, а не побочным эффектом первой записи состава: имя команды видит не
    только владелец (§4.5 профиль, таблицы лиг), и автоматическое «Команда 42» всё равно
    потребовало бы переименования — то есть экономии на эндпоинте не выходит.

    Повторный вызов — отказ, а не вторая команда: на паре «пользователь + серия» стоит
    `UniqueConstraint`, и без проверки он же вернулся бы пользователю пятисоткой
    `IntegrityError` вместо понятного отказа (§10 DoD).

    `budget_left` остаётся нулём и заполняется первой записью состава (`lineup._charge_budget`):
    остаток выводится из бюджета серии и цены набора, и выставить его заранее значило бы
    завести второе место, знающее эту формулу. Наружу этот ноль не показывается —
    `budget_left()` ниже отдаёт команде без состава весь бюджет серии.
    """
    if team_of(user, series) is not None:
        raise TeamExistsError(
            f"У пользователя уже есть команда в серии «{series.name}».",
        )
    return FantasyTeam.objects.create(user=user, series=series, name=name)


@dataclass(frozen=True, slots=True)
class SquadRow:
    """Строка состава вместе с клубом, за который игрок числится в этой серии.

    Клуб приходит не из справочника, а из цены серии (`PlayerPrice.club`) — тем же снимком,
    по которому проверяется лимит «не больше трёх из одного клуба» (§4.1). Возьми его из
    `Player.team` — и карточка на поле показала бы форму нового клуба в туре, который игрок
    сыграл за старый: справочник парсер вправе поправить посреди серии, снимок не меняется.
    Пустой клуб законен — им обладает игрок, которого справочник оставил без клуба.

    Отдельной строкой, а не полем на `FantasySquad`: в базе этого клуба нет, он выводится
    запросом на серию. Тем же приёмом собрана витрина выбора (`price_list.PriceRow`).
    """

    entry: FantasySquad
    club: Team | None


@dataclass(frozen=True, slots=True)
class RoundSquad:
    """Состав команды на тур и то, откуда он взялся.

    Второе поле не украшение. Строки следующего тура появляются только в момент заморозки
    текущего (`lineup.carry_over_squads`), а правится всегда открытый тур — то есть между
    дедлайном и заморозкой открытый тур своих строк не имеет вовсе. Без наследования экран
    «Моя команда» (§8) был бы пустым у каждого, кто не выставил состав вручную, хотя играть
    человек будет именно тем составом, который здесь показан.
    """

    rows: list[SquadRow]
    is_inherited: bool


def squad_of(team: FantasyTeam, fantasy_round: FantasyRound) -> RoundSquad:
    """Состав команды на тур: свой, а если его ещё нет — тот, который тур унаследует."""
    rows = _squad_rows(team, fantasy_round)
    if rows:
        return RoundSquad(rows=rows, is_inherited=False)

    previous = fantasy_round.previous_in_series()
    if previous is None:
        return RoundSquad(rows=rows, is_inherited=False)
    return RoundSquad(rows=_squad_rows(team, previous), is_inherited=True)


def _squad_rows(team: FantasyTeam, fantasy_round: FantasyRound) -> list[SquadRow]:
    """Строки состава списком, а не `QuerySet`.

    Наличие строк проверяет вызывающий, и `exists()` рядом с последующей сериализацией
    означал бы два одинаковых запроса вместо одного.

    Клуб серии добирается одним запросом на весь состав, а не по строке: в составе
    пятнадцать игроков, и обращение за клубом на каждого дало бы пятнадцать запросов на
    открытие экрана «Моя команда» — того самого, который §3.2 обещает на слабой сети.
    """
    entries = list(
        FantasySquad.objects.filter(team=team, round=fantasy_round)
        # Без `player__team`: клуб состава приезжает снимком серии ниже, а справочный клуб
        # игрока в этом ответе не читает никто — join остался бы подсказкой ровно на тот
        # клуб, от которого этот код уходит.
        .select_related("player")
        .order_by("-is_starter", "bench_order", "pk")
    )
    if not entries:
        return []

    clubs = {
        price.player_id: price.club
        for price in PlayerPrice.objects.filter(
            series_id=fantasy_round.series_id,
            player_id__in=[entry.player_id for entry in entries],
        ).select_related("club")
    }
    # `clubs.get`, а не индекс: цену игроку могли снять из серии после того, как он попал в
    # состав. Строка состава при этом остаётся — и остаётся клубом «не знаем», а не падением
    # экрана на `KeyError`.
    return [SquadRow(entry=entry, club=clubs.get(entry.player_id)) for entry in entries]


@dataclass(frozen=True, slots=True)
class RoundPoints:
    """Расшифровка очков команды за тур (§4.3).

    Состав едет вместе с начислениями намеренно: строка «−1 за пропущенный» не значит
    ничего, пока неизвестно, был ли игрок в старте, вышел ли со скамейки заменой и носил ли
    повязку. Двумя запросами клиент собирал бы то же самое, но уже на слабой сети (§3.2).
    """

    fantasy_round: FantasyRound
    team: FantasyTeam
    squad: RoundSquad
    entries: QuerySet[FantasyPointsEntry]
    matches: QuerySet[Match]
    score: FantasyRoundScore | None
    chip: str | None


def round_points(team: FantasyTeam, fantasy_round: FantasyRound) -> RoundPoints:
    """Собрать расшифровку тура: состав, начисления построчно и итог.

    Отменённые начисления (`is_voided`) не отфильтровываются: пользователь, у которого очки
    упали после VAR, обязан увидеть зачёркнутый гол, а не необъяснимо уменьшившееся число —
    на этом держится доверие ко всему продукту (§4.3).
    """
    entries = (
        FantasyPointsEntry.objects.filter(team=team, round=fantasy_round)
        .select_related("player")
        .order_by("player_id", "pk")
    )
    return RoundPoints(
        fantasy_round=fantasy_round,
        team=team,
        squad=squad_of(team, fantasy_round),
        entries=entries,
        # Матчи списком рядом, а не вложенными в каждое начисление: строк за тур порядка
        # полусотни, матчей — восемь, и вложенная копия матча в каждой строке была бы
        # ответом вшестеро толще ради тех же данных (§3.2 — слабая сеть).
        matches=Match.objects.filter(fantasy_points__in=entries)
        .select_related("home_team", "away_team", "stadium")
        .distinct()
        .order_by("kickoff_at", "pk"),
        score=FantasyRoundScore.objects.filter(team=team, round=fantasy_round).first(),
        chip=chip_of_round(team, fantasy_round),
    )


@dataclass(frozen=True, slots=True)
class MyTeam:
    """Экран «Моя команда» (§8) целиком: команда, открытый тур, состав, цена правки.

    Собирается здесь, а не во вьюхе, по той же причине, по которой здесь живёт всё
    остальное: «какой тур сейчас правится» и «сколько трансферов бесплатны» — вопросы к
    предметной области, а не к HTTP.

    Открытых туров может не быть вовсе (серия закончилась) — тогда пусты и тур, и состав,
    и остаток трансферов. Ноль вместо `null` обещал бы, что бесплатных не осталось.

    `transfer_baseline` — набор, ПРОТИВ которого движок считает дифф трансферов
    (`transfers.last_squad_before`), то есть недостающий вход клиентского предпросмотра цены
    (решение kickoff этапа 5 недели 6). Без него клиент знает цену только постфактум, из ответа
    на `PUT`: сам состав тура для этого не годится — правки уже сделанные в этом туре в нём
    учтены, и дифф против него посчитал бы вторые трансферы вместо всех. Пустой список —
    честный ответ «сравнивать не с чем, это сбор команды», и он не то же самое, что `null`
    «править нечего, открытых туров нет».

    `budget_left` здесь своё, а не `team.budget_left`, и это не дубль поля, а разница между
    хранимым и показываемым. В базе остаток заводится нулём и заполняется первой записью
    состава (`create_team`, `lineup._charge_budget`) — до неё в поле стоит ноль, означающий
    «ещё не считали». Отдать его как есть значило бы показать новому игроку «бюджет 0,0» на
    экране, где §8 требует держать бюджет на виду: человек прочёл бы это как «денег нет»,
    хотя не потратил ничего. Поэтому здесь ноль различается с потраченным до копейки
    бюджетом — по наличию состава, а не по значению остатка.
    """

    team: FantasyTeam
    fantasy_round: FantasyRound | None
    squad: RoundSquad | None
    free_transfers: int | None
    transfer_baseline: list[int] | None
    chip: str | None
    budget_left: Decimal


def budget_left(team: FantasyTeam) -> Decimal:
    """Сколько у команды осталось на покупки.

    Команда без единого состава не тратила ничего, и её остаток — весь бюджет серии.
    Признак — наличие строк состава, а не нулевой остаток: собрать состав ровно на сто из ста
    законно, и такая команда обязана показывать честный ноль.
    """
    if FantasySquad.objects.filter(team=team).exists():
        return team.budget_left
    return team.series.budget


def my_team(team: FantasyTeam) -> MyTeam:
    """Собрать состояние команды на открытый тур серии."""
    fantasy_round = series_selectors.current_round(team.series)
    remaining = budget_left(team)
    if fantasy_round is None:
        return MyTeam(
            team=team,
            fantasy_round=None,
            squad=None,
            free_transfers=None,
            transfer_baseline=None,
            chip=None,
            budget_left=remaining,
        )
    return MyTeam(
        team=team,
        fantasy_round=fantasy_round,
        squad=squad_of(team, fantasy_round),
        free_transfers=free_transfers_for(team, fantasy_round),
        transfer_baseline=last_squad_before(team, fantasy_round),
        chip=chip_of_round(team, fantasy_round),
        budget_left=remaining,
    )
