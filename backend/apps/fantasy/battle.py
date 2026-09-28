"""Битва клубов: болельщики двух клубов встречаются в том же туре, что и сами клубы.

Механики нет в ТЗ — она спроектирована ресерчем FPL и утверждена заказчиком 2026-09-24
(`.claude/tasks/QFL-W12/PROPOSALS.md` §1). Формат — Head-to-Head из FPL, посаженный на
реальный календарь КПЛ: пара берётся не жеребьёвкой, а из матчей тура, потому что совпадение
с настоящей игрой и есть та причина, по которой человек откроет экран.

**Встреча нигде не хранится.** Её результат целиком выводится из трёх вещей, которые уже
записаны: пар тура (`FantasyRoundMatch`), снимка принадлежности (`FantasyRoundFan`) и итогов
тура (`FantasyRoundScore`). Своя таблица под неё была бы четвёртой записью того же факта, и
разойтись ей есть с чем: пересчёт переписывает итоги каждые пять минут живого тура, а ручная
корректировка меняет их и на зафиксированном. Отдельно решает критерий приёмки про порог:
администратор, подвинувший его в админке, обязан увидеть новый расклад сразу, а не со
следующим пересчётом (решение kickoff этапа 2 недели 12).

**Очки клуба за тур — среднее по болельщикам, а не сумма.** Сумма превратила бы битву в
перепись фанбазы: клуб с тысячей болельщиков выигрывал бы у клуба с сотней, не играя.

**В среднее и в порог идут только те, у кого за тур есть итог** — то есть кто действительно
играл. Шесть объявленных болельщиков, из которых состав собрали двое, вернули бы среднее
одного человека, а порог существует ровно против этого.

**Исход сравнивается по округлённому среднему** — тому самому числу, которое человек видит.
Сравнение по точному среднему дало бы на экране «42 : 42 — победа», и метрика §1.3 (ноль
расхождений с ручным расчётом) решает здесь в пользу видимого: пересчитывать человек будет
по показанному.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from django.db import models
from django.db.models import Count, F, Sum

from apps.catalog.models import Team
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundFan,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.ranking import rank_by
from apps.fantasy.rounds import average_points
from apps.matches.models import Match

# Очки в таблице битвы — те же 3-1-0, по которым считается настоящая таблица КПЛ. Человек
# читает эту таблицу тем же навыком, что турнирную, и своя шкала заставила бы его учить
# вторую (решение kickoff этапа 2 недели 12).
#
# Константами, а не строкой в БД, — и это НЕ обход §11. Правило «не хардкодить» закрывает
# коэффициенты НАЧИСЛЕНИЯ очков игрокам (`ScoringRules`), то есть то, что администратор
# меняет по ходу сезона. Шкала турнирной таблицы — конвенция вида спорта: её не подкручивают,
# её принимают целиком вместе с форматом. Тем же приёмом и по той же границе в коде живёт
# правило мест «1, 1, 3» (`leagues`). Переедет лига на другую шкалу — это смена формата,
# то есть релиз, а не правка строки в админке.
POINTS_FOR_WIN = 3
POINTS_FOR_DRAW = 1


class Outcome(models.TextChoices):
    """Чем кончилась встреча клубов.

    `TextChoices` без своего поля в модели — по образцу `availability.Origin`: набор закрыт,
    и `choices` нужны контракту, чтобы клиент разбирал значение исчерпывающе, а не
    компилировался с незнакомым кодом и показывал его пользователю.

    `UPCOMING` и `SKIPPED` — разные отказы, и путать их нельзя. Первый означает «тур ещё не
    подведён», второй — «болельщиков не хватило на порог». Один пройдёт сам, второй нет, и
    экран обязан сказать об этом разными словами.
    """

    UPCOMING = "upcoming", "Впереди"
    SKIPPED = "skipped", "Не состоялась"
    HOME = "home", "Победа хозяев"
    AWAY = "away", "Победа гостей"
    DRAW = "draw", "Ничья"


@dataclass(frozen=True, slots=True)
class ClubSide:
    """Одна сторона встречи: клуб, его средний балл за тур и сколько болельщиков его дали.

    `average` пуст, когда считать не из чего, — и это не ноль: ноль означал бы «болельщики
    сыграли и не набрали», тогда как пусто бывает у клуба, за который в туре не играл никто.
    Та же граница, что у `RoundSummary.average`.

    `fans` показывается рядом со средним намеренно: человек, увидевший у своего клуба 38
    против 52, первым делом спросит, по скольким людям это посчитано.
    """

    club: Team
    average: int | None
    fans: int


@dataclass(frozen=True, slots=True)
class ClubMeeting:
    """Встреча двух клубов в туре — ровно одна на матч календаря.

    Сдвоенный тур своего признака не требует: клуб просто встречается в списке дважды, по
    разу на пару. Пустой тур не требует тем более — встречи нет вовсе. Оба случая уже
    выражены списком матчей тура, и заводить под них поле означало бы хранить то же самое
    второй раз (прецедент недели 10, `serializers.RoundFixtureSerializer`).
    """

    match: Match
    home: ClubSide
    away: ClubSide
    outcome: str

    @property
    def played(self) -> bool:
        """Пошла ли встреча в зачёт серии. Отказ любого рода очков не приносит никому."""
        return self.outcome in {Outcome.HOME, Outcome.AWAY, Outcome.DRAW}


@dataclass(frozen=True, slots=True)
class RoundBattle:
    """Все встречи одного тура плюс то, что спрашивающему нужно знать о себе.

    `my_club` — клуб, которым в этом туре участвует сам спрашивающий: замороженный, если тур
    уже закрыт, и живой любимый клуб, пока не закрыт. Без этой подмены экран не смог бы
    открыться встречей своего клуба в ТЕКУЩЕМ туре — снимка у него ещё нет по определению.

    `threshold` отдаётся клиенту, потому что отказ по порогу надо объяснить числом: «нужно
    пять болельщиков, играли три» человек принимает, а «встреча не состоялась» — нет.
    """

    fantasy_round: FantasyRound
    my_club: Team | None
    threshold: int
    meetings: list[ClubMeeting]


@dataclass(frozen=True, slots=True)
class BattleRow:
    """Строка таблицы битвы за серию.

    `average_total` — сумма средних баллов клуба по СОСТОЯВШИМСЯ встречам. Это тай-брейк
    таблицы и одновременно ответ на «мы проиграли, но хорошо ли мы играли»: два клуба с
    девятью очками различаются именно им.
    """

    club: Team
    played: int
    won: int
    drawn: int
    lost: int
    points: int
    average_total: int
    place: int


def round_battle(fantasy_round: FantasyRound, team: FantasyTeam | None = None) -> RoundBattle:
    """Встречи одного тура — то, из чего собирается верх экрана битвы."""
    series = fantasy_round.series
    meetings = _meetings([fantasy_round], series.min_fans_per_club)[fantasy_round.pk]
    return RoundBattle(
        fantasy_round=fantasy_round,
        my_club=fan_club_of(team, fantasy_round) if team is not None else None,
        threshold=series.min_fans_per_club,
        meetings=meetings,
    )


def standings(series: FantasySeries) -> list[BattleRow]:
    """Таблица битвы за всю серию — клубы по очкам 3-1-0.

    В таблицу попадают клубы, встречавшиеся хоть раз, а не весь справочник сезона
    (`leagues.series_clubs`): календарь фэнтези-серии — это её восемь туров, а не весь
    сезон, и клуб, чьи матчи в серию не вошли, висел бы строкой, которая никогда не
    заполнится.

    Цена ответа не зависит ни от числа туров, ни от числа команд: четыре запроса на всю
    серию, а дальше складываются шестнадцать клубов по восьми турам.

    Туры берутся голой выборкой, а не `series.rounds_of`: тот предвыбирает матчи каждого
    тура, а здесь пары и так приезжают одним запросом на всю серию (`_fixtures`) — предвыборка
    стоила бы лишнего похода в базу и ничего не экономила. Порядок туров тоже не нужен:
    таблица складывает встречи всей серии, а не показывает их лентой.
    """
    rounds = list(FantasyRound.objects.filter(series=series))
    by_round = _meetings(rounds, series.min_fans_per_club)
    tally: dict[int, _Tally] = {}
    for meetings in by_round.values():
        for meeting in meetings:
            # Клуб встаёт в таблицу от самой пары, а не от результата: у клуба, чьи встречи
            # все до одной не состоялись по порогу, строка с нулями честнее отсутствующей —
            # «ещё не играл» и «выбыл из списка» человек читает по-разному.
            for side in (meeting.home, meeting.away):
                tally.setdefault(side.club.pk, _Tally(club=side.club))
            if meeting.played:
                _record(tally[meeting.home.club.pk], meeting.home, meeting.away)
                _record(tally[meeting.away.club.pk], meeting.away, meeting.home)
    return _placed(tally.values())


def fan_club_of(team: FantasyTeam, fantasy_round: FantasyRound) -> Team | None:
    """За какой клуб эта команда играет в этом туре.

    Замороженный снимок, если он уже взят, и живой любимый клуб, пока не взят. Порядок
    именно такой: снимок — это факт сыгранного тура, и перекрывать его живым справочником
    означало бы переписывать прошлое каждый раз, когда человек меняет клуб. А до дедлайна
    снимка нет вовсе, и единственный честный ответ про предстоящий тур — тот, что в профиле.
    """
    snapshot = (
        FantasyRoundFan.objects.filter(round=fantasy_round, team=team)
        .select_related("club")
        .first()
    )
    if snapshot is not None:
        return snapshot.club
    return team.user.favorite_team


@dataclass(slots=True)
class _Tally:
    """Копилка одного клуба, пока таблица ещё складывается."""

    club: Team
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    points: int = 0
    average_total: int = 0


def _record(row: _Tally, side: ClubSide, rival: ClubSide) -> None:
    """Записать клубу его половину состоявшейся встречи."""
    row.played += 1
    # Состоявшаяся встреча означает, что оба средних посчитаны: порог пройден обеими
    # сторонами, иначе она сюда не дошла бы.
    mine, theirs = side.average or 0, rival.average or 0
    row.average_total += mine
    if mine > theirs:
        row.won += 1
        row.points += POINTS_FOR_WIN
    elif mine == theirs:
        row.drawn += 1
        row.points += POINTS_FOR_DRAW
    else:
        row.lost += 1


def _placed(rows: Iterable[_Tally]) -> list[BattleRow]:
    """Разложить копилки по местам: очки, затем сумма средних.

    Место считается тем же правилом, что и всюду в продукте: равные делят место, следующее
    за ними пропускается — 1, 1, 3 (kickoff этапа 5 недели 5). С `recalculation._ranks` это
    один алгоритм с разной формой ключа — сведены в `ranking.rank_by` финальным дедуп-пассом
    недели 12. `leagues.standings()`/`_ahead` по-прежнему отдельно: там место считает SQL
    (`Rank()`/`COUNT`) ради пагинации, а не Python — другой слой исполнения, не тот же дубль.

    Последним разрядом идёт идентификатор клуба, а не название: названий у клуба три, по
    одному на язык, и сортировка по видимому имени отдавала бы разный порядок на разных
    языках при равных очках. Идентификатор — единственный разряд, одинаковый для всех, и он
    только в `sort_key` — в `rank_key` ему не место: два клуба с равными очками и суммой
    средних обязаны делить место, а не разъезжаться по разным `pk`.
    """
    return [
        BattleRow(
            club=row.club,
            played=row.played,
            won=row.won,
            drawn=row.drawn,
            lost=row.lost,
            points=row.points,
            average_total=row.average_total,
            place=place,
        )
        for row, place in rank_by(
            rows,
            sort_key=lambda row: (-row.points, -row.average_total, row.club.pk),
            rank_key=lambda row: (row.points, row.average_total),
        )
    ]


def _meetings(rounds: Sequence[FantasyRound], threshold: int) -> dict[int, list[ClubMeeting]]:
    """Встречи перечисленных туров, по одной на матч календаря.

    Три запроса на любое число туров — пары, средние и список подведённых, — а не три на
    каждый тур: иначе таблица серии стоила бы двадцати четырёх походов в базу вместо трёх, и
    росла бы с длиной серии.
    """
    round_ids = [fantasy_round.pk for fantasy_round in rounds]
    averages = _club_averages(round_ids)
    scored = _scored_rounds(round_ids)
    meetings: dict[int, list[ClubMeeting]] = {round_id: [] for round_id in round_ids}
    for link in _fixtures(round_ids):
        meetings[link.round_id].append(
            _meeting(link.round_id, link.match, averages, link.round_id in scored, threshold)
        )
    return {round_id: _in_kickoff_order(pairs) for round_id, pairs in meetings.items()}


def _meeting(
    round_id: int,
    match: Match,
    averages: dict[tuple[int, int], tuple[int, int]],
    scored: bool,
    threshold: int,
) -> ClubMeeting:
    """Собрать одну встречу и назвать её исход.

    Тур передаётся отдельно от матча, а не берётся у матча: матч принадлежит туру КАЛЕНДАРЯ,
    а очки приносит туру СЕРИИ, и на четырёх перенесённых матчах сезона-2026 это разные
    номера (`FantasyRoundMatch`).
    """
    home = _side(match.home_team, averages.get((round_id, match.home_team_id)))
    away = _side(match.away_team, averages.get((round_id, match.away_team_id)))
    outcome = _outcome(home, away, scored, threshold)
    return ClubMeeting(match=match, home=home, away=away, outcome=outcome)


def _side(club: Team, counted: tuple[int, int] | None) -> ClubSide:
    """Сторона встречи из агрегата: сумма и число сыгравших превращаются в средний балл."""
    if counted is None:
        return ClubSide(club=club, average=None, fans=0)
    total, fans = counted
    return ClubSide(club=club, average=average_points(total, fans), fans=fans)


def _outcome(home: ClubSide, away: ClubSide, scored: bool, threshold: int) -> str:
    """Чем кончилась встреча — и если ничем, то почему именно.

    Порядок проверок задан смыслом отказов: неподведённый тур объясняет пустоту у обеих
    сторон сразу, и проверять на нём порог значило бы объявлять «не хватило болельщиков»
    каждой паре предстоящего тура.

    Непройденный порог ОДНОЙ стороны отменяет встречу у обеих: у клуба нет вины в том, что
    за соперника играют трое, и техническая победа была бы наградой за чужую малочисленность
    (решение kickoff этапа 2 недели 12).
    """
    if not scored:
        return Outcome.UPCOMING
    if home.fans < threshold or away.fans < threshold:
        return Outcome.SKIPPED
    # Средние здесь уже не пусты: порог пройден, значит сыграл хотя бы один болельщик.
    if home.average == away.average:
        return Outcome.DRAW
    return Outcome.HOME if (home.average or 0) > (away.average or 0) else Outcome.AWAY


def _fixtures(round_ids: Sequence[int]) -> list[FantasyRoundMatch]:
    """Пары туров одним запросом, вместе с клубами обеих сторон.

    Привязка читается через `FantasyRoundMatch`, а не выборкой `Match.round`: в календаре
    серии есть матчи с номером тура вне её диапазона (четыре переноса сезона-2026), и
    выборка по номеру потеряла бы именно их (`series.with_fixtures`).
    """
    return list(
        FantasyRoundMatch.objects.filter(round_id__in=round_ids).select_related(
            "match__home_team", "match__away_team"
        )
    )


def _club_averages(round_ids: Sequence[int]) -> dict[tuple[int, int], tuple[int, int]]:
    """Сумма очков и число сыгравших болельщиков по каждой паре «тур + клуб».

    Считается от ИТОГОВ, а не от снимка болельщиков: соединение идёт со стороны
    `FantasyRoundScore`, и в группировку попадают только те, у кого за тур есть итог, — то
    есть кто действительно играл. Болельщик, объявивший клуб и не собравший состав, не
    тянет среднее вниз нулём и не добирает клубу порог.

    Снимок подшивается по ПАРЕ «команда + тур», а не по одной команде: у команды столько
    строк принадлежности, сколько туров она застала, и join по одной команде размножил бы
    её итог на всю историю.

    Пустой клуб в снимке отсечён: «болельщиком себя не объявил» — законный исход, и клуба,
    к которому его приписать, не существует.
    """
    rows = (
        FantasyRoundScore.objects.filter(round_id__in=round_ids)
        .filter(team__round_fans__round=F("round"), team__round_fans__club__isnull=False)
        .values("round", "team__round_fans__club")
        .annotate(points=Sum("total"), fans=Count("pk"))
    )
    return {
        (row["round"], row["team__round_fans__club"]): (row["points"], row["fans"]) for row in rows
    }


def _scored_rounds(round_ids: Sequence[int]) -> set[int]:
    """Туры, по которым записан хоть один итог, — то есть подведённые.

    Признак берётся из данных, а не из `FantasyRound.status`, по той же причине, по которой
    его не смотрит сводка тура (`rounds.summary_of`): итоги пишет пересчёт, и тур числится
    `provisional` уже с первыми начислениями. Встреча, спрятанная до `final`, оставалась бы
    предстоящей весь тур — ровно тогда, когда на неё и смотрят.
    """
    return set(
        FantasyRoundScore.objects.filter(round_id__in=round_ids)
        .values_list("round_id", flat=True)
        .distinct()
    )


def _in_kickoff_order(meetings: list[ClubMeeting]) -> list[ClubMeeting]:
    """Встречи в порядке начала матчей; матч без назначенного времени — в конец.

    Тот же порядок, в котором тур отдаёт свои пары (`serializers.FantasyRoundShortSerializer`):
    экран битвы и карточка тура показывают одни и те же восемь матчей, и разойдись их
    порядок — человек решил бы, что это разные списки. Время матча у источника бывает не
    назначено вовсе (`Match.kickoff_at` допускает пустоту).
    """
    return sorted(
        meetings,
        key=lambda meeting: (
            meeting.match.kickoff_at is None,
            meeting.match.kickoff_at,
            meeting.match.pk,
        ),
    )
