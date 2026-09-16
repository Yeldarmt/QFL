"""Движок начисления фэнтези-очков: события матча → атомарные начисления (§4.2, §4.3).

Разделён на два слоя намеренно. `match_awards` — чистая функция «матч плюс правила плюс
позиции → список наград»: она не знает ни о пользователях, ни о составах, и потому вся
арифметика §4.2 проверяется тестом без единой фэнтези-команды. `award_round_points`
раскладывает готовые награды по командам, у которых игрок в составе тура. Иначе награда за
один и тот же гол пересчитывалась бы заново для каждого из владельцев игрока, а тест на
цену гола защитника требовал бы завести пользователя, команду и состав.

Числовых коэффициентов здесь нет ни одного — все приходят из `ScoringRules` через
`rules.points_for` (§11). Правило, которого нет в наборе, стоит ноль и потому просто не
попадает в результат: набор собирается по возможностям источника, и выключенное правило
(сейвы) исчезает само, без ветвления в движке.

Минуты на поле, интервалы присутствия и пропущенные мячи берутся из `ingest.aggregation` —
единственной формулы минут в проекте. Своя копия здесь означала бы, что «вышел на поле» и
«60+» однажды разойдутся с сезонной статистикой, на которой стоят цены игроков.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasySquad,
    PlayerPrice,
    PlayerRoundPoints,
)
from apps.fantasy.rules import points_for
from apps.ingest.aggregation import (
    CLEAN_SHEET_MINUTES,
    FULL_TIME_MINUTE,
    GOAL_TYPES,
    OnPitch,
    conceded_while_on_pitch,
    live_events,
    on_pitch_intervals,
)
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.capabilities import RuleCode

# Сколько пропущенных мячей стоят одного применения правила: §4.2 снимает очко за
# каждые два, а не за каждый. Три пропущенных — это одна полная пара, а не полторы.
GOALS_CONCEDED_STEP = 2

# Событие матча → код правила, который оно включает. Замена очков не приносит: она нужна
# только для вывода минут. Гол разбирается отдельно — у него есть ещё и ассистент.
EVENT_RULES: dict[str, str] = {
    MatchEvent.EventType.OWN_GOAL: RuleCode.OWN_GOAL,
    MatchEvent.EventType.PENALTY_MISSED: RuleCode.PENALTY_MISSED,
    MatchEvent.EventType.YELLOW_CARD: RuleCode.YELLOW_CARD,
    MatchEvent.EventType.SECOND_YELLOW: RuleCode.SECOND_YELLOW,
    MatchEvent.EventType.RED_CARD: RuleCode.RED_CARD,
}


@dataclass(frozen=True, slots=True)
class Award:
    """Одна награда: игроку начислено столько-то по такому-то правилу.

    `match_id` есть у любой награды, `event_id` — только у тех, что считаются по событию.
    За «вышел на поле», «60+», сухой матч и пропущенные события не существует, и подставить
    туда чужое означало бы соврать пользователю в расшифровке (§4.3). Матч же известен
    всегда, и знать его обязательно: в двойном туре (§4.1, решение этапа 1) клуб играет
    дважды, и «вышел на поле» причитается игроку за каждый из матчей отдельно.

    `is_voided` — награда за отменённое после VAR событие. Очки в ней прежние, но в итог
    тура она не входит: строка остаётся, чтобы пользователь видел зачёркнутый гол, а не
    молча уменьшившееся число. Такая награда **вычисляется наравне с остальными**, а не
    сохраняется от прошлого пересчёта: иначе пересчёт был бы обязан беречь строки,
    которых движок больше не производит, и идемпотентность держалась бы на аккуратности
    кода, а не на том, что результат — функция от данных.
    """

    match_id: int
    player_id: int
    rule_code: str
    points: int
    event_id: int | None = None
    is_voided: bool = False


def match_awards(
    match: Match,
    rules: dict[str, Any],
    positions: dict[int, str],
) -> list[Award]:
    """Все начисления по одному матчу.

    [positions] — фэнтези-позиции, замороженные на серию (`PlayerPrice.position`). Игрок,
    которого в серии нет, наград не получает: купить его нельзя, и считать ему очки не для
    кого. Позиция берётся отсюда, а не из заявки на матч: в заявках она плавает (193 игрока
    из 513 за сезон появлялись больше чем с одной), и очки одного игрока считались бы по
    разным правилам от тура к туру.

    Награды с нулём очков не возвращаются: строка «сухой матч нападающего: 0» ничего не
    объясняет, а таблицу начислений удваивает (решение kickoff этапа 2).
    """
    until = played_until(match)
    if until is None:
        # Матч ещё не начинался. Заявку источник публикует до свистка, а `on_pitch_intervals`
        # без этой проверки выдал бы каждому стартовому полный матч: пользователь увидел бы
        # очки за игру, которая не состоялась, и они исчезли бы при следующем пересчёте.
        return []

    if match.status == Match.Status.TECHNICAL_DEFEAT:
        # Результат присуждён решением, а не сыгран. События в базе при этом настоящие
        # (матч 195: четыре гола у обеих команд при счёте 3:0), но заявок нет, и минуты,
        # «вышел на поле», сухой матч и пропущенные посчитать не из чего. Начислить одни
        # голы значило бы выдать нападающему очки за аннулированный матч, а его вратарю —
        # ноль. Решение заказчика от 2026-08-30: такой матч не приносит очков никому.
        return []

    events = live_events(match)
    intervals = on_pitch_intervals(match, events, until=until)
    slots = {slot.player_id: slot for slot in match.lineups.all()}

    awards: list[Award] = []
    for player_id, interval in intervals.items():
        position = positions.get(player_id)
        if position is None:
            continue
        awards += _time_awards(match, events, slots[player_id], interval, rules, position)

    # Событийные награды идут по всем событиям матча, включая отменённые: за отменённое
    # начисляется помеченная награда, которая в итог не войдёт, но останется строкой
    # расшифровки. Награды за время на поле выше считаются только по живым событиям —
    # отменённый гол не должен отнимать у вратаря сухой матч, а отменённая замена не
    # должна укорачивать игроку минуты.
    for event in match.events.all():
        awards += _event_awards(match, event, rules, positions)

    return [award for award in awards if award.points]


def played_until(match: Match) -> int | None:
    """До какой минуты матч отыгран; `None` — очков он пока не приносит.

    Завершённый матч отыгран целиком, идущий — до минуты, которую отдаёт источник
    (`Match.minute`). Всё остальное — назначенный, перенесённый — очков не приносит вовсе:
    там нечему начисляться, а заявка на такой матч уже может существовать.

    Живой матч без минуты у источника считается отыгранным на ноль: игрок на поле, значит
    «вышел на поле» ему причитается, а «60+» и сухой матч — ещё нет. Из двух ошибок это
    более безопасная: очки, появившиеся и исчезнувшие, §4.3 стоят дороже, чем очки,
    приехавшие пятью минутами позже.
    """
    if match.status == Match.Status.FINISHED:
        return FULL_TIME_MINUTE
    if match.status in Match.LIVE_STATUSES:
        return match.minute or 0
    if match.status == Match.Status.TECHNICAL_DEFEAT:
        return FULL_TIME_MINUTE
    return None


def _time_awards(
    match: Match,
    events: list[MatchEvent],
    slot: Lineup,
    interval: OnPitch,
    rules: dict[str, Any],
    position: str,
) -> list[Award]:
    """Начисления за время на поле: участие, сухой матч, пропущенные."""
    played_60 = interval.minutes >= CLEAN_SHEET_MINUTES
    # Правила взаимоисключающие: §4.2 даёт 1 очко «до 60 мин» и 2 «за 60+», а не 1 + 2.
    appearance = RuleCode.PLAYED_60 if played_60 else RuleCode.APPEARANCE
    awards = [Award(match.pk, slot.player_id, appearance, points_for(rules, appearance, position))]

    conceded = conceded_while_on_pitch(events, slot, interval)
    if played_60 and conceded == 0:
        # Сухой матч считается по мячам, пропущенным при игроке, а не командой за весь
        # матч: защитник, отыгравший свои 60 минут и уступивший место на 70-й, отвечает за
        # то, что случилось при нём. Так устроен FPL, на который равняется §4.1, и так же
        # считается соседнее правило «пропущенные» — одно и то же число на две строки
        # расшифровки. `PlayerSeasonStats.clean_sheets` при этом продолжает считать по
        # всему матчу: это справочная статистика сезона, а не фэнтези-очки.
        awards.append(
            Award(
                match.pk,
                slot.player_id,
                RuleCode.CLEAN_SHEET,
                points_for(rules, RuleCode.CLEAN_SHEET, position),
            )
        )

    pairs = conceded // GOALS_CONCEDED_STEP
    if pairs:
        awards.append(
            Award(
                match.pk,
                slot.player_id,
                RuleCode.GOALS_CONCEDED,
                points_for(rules, RuleCode.GOALS_CONCEDED, position) * pairs,
            )
        )
    return awards


def _event_awards(
    match: Match,
    event: MatchEvent,
    rules: dict[str, Any],
    positions: dict[int, str],
) -> list[Award]:
    """Начисления по одному событию матча — автору и, если он есть, ассистенту.

    Отменённое после VAR событие даёт те же награды, помеченные `is_voided`: и автор, и
    ассистент должны увидеть в расшифровке, что именно у них забрали.
    """
    awards: list[Award] = []
    position = positions.get(event.player_id)

    if event.event_type in GOAL_TYPES:
        if position is not None:
            awards.append(
                Award(
                    match.pk,
                    event.player_id,
                    RuleCode.GOAL,
                    points_for(rules, RuleCode.GOAL, position),
                    event.pk,
                    event.is_voided,
                )
            )
        # Ассистент известен у 53 % голов, а у пенальти его нет вовсе — источник их не
        # отдаёт (аудит недели 4). Правило срабатывает там, где данные есть; предел
        # записан в `docs/fantasy-rules.md`, чтобы он не стал спором о цифрах.
        assist_id = event.assist_player_id
        assist_position = positions.get(assist_id) if assist_id is not None else None
        if assist_id is not None and assist_position is not None:
            awards.append(
                Award(
                    match.pk,
                    assist_id,
                    RuleCode.ASSIST,
                    points_for(rules, RuleCode.ASSIST, assist_position),
                    event.pk,
                    event.is_voided,
                )
            )
        return awards

    rule_code = EVENT_RULES.get(event.event_type)
    if rule_code is None or position is None:
        return awards
    awards.append(
        Award(
            match.pk,
            event.player_id,
            rule_code,
            points_for(rules, rule_code, position),
            event.pk,
            event.is_voided,
        )
    )
    return awards


@dataclass(frozen=True, slots=True)
class RoundAwards:
    """Начисления тура и те, кто в его матчах выходил на поле.

    Появления возвращаются вместе с наградами, а не считаются вторым проходом по базе:
    матчи тура с заявками и событиями уже загружены здесь, и второй такой проход стоил бы
    трёх запросов на каждый тик регулярного пересчёта. Нужны они слою эффективного состава
    (`lineup`): автозамена спрашивает не «сколько очков», а «выходил ли игрок вообще».
    """

    awards: list[Award]
    appeared: frozenset[int]


@dataclass(frozen=True, slots=True)
class SeriesPlayer:
    """Чем серия определяет игрока: цена, позиция и клуб, замороженные на всю серию.

    Три поля, а не три запроса, потому что все три спрашиваются в одном месте и об одном
    и том же наборе — при проверке состава: позиция решает схему, цена — бюджет, клуб —
    лимит «три из одного» (§4.1).
    """

    price: Decimal
    position: str
    club_id: int | None


def series_players(series_id: int) -> dict[int, SeriesPlayer]:
    """Игроки, которых серия знает, — по идентификатору.

    Игрок серии — это строка `PlayerPrice`, а не строка `Player`: купить можно только того,
    у кого есть цена, и очки считаются только ему (`match_awards`). Отсюда и проверка состава
    идёт против этого словаря, а не против справочника.
    """
    rows = PlayerPrice.objects.filter(series_id=series_id).values_list(
        "player_id", "price", "position", "club_id"
    )
    return {
        player_id: SeriesPlayer(price=price, position=position, club_id=club_id)
        for player_id, price, position, club_id in rows
    }


def series_positions(series_id: int) -> dict[int, str]:
    """Фэнтези-позиции игроков серии — те, что заморожены ценой (решение этапа 2).

    Одна формула на проект, а не запрос в каждом месте, где позиция нужна. Их три —
    начисление очков, схема стартовой одиннадцатки и итог тура, — и они обязаны отвечать
    одинаково: позиция решает и сколько игрок стоит, и по каким правилам ему считают очки,
    и законен ли состав. Разойдись они однажды, состав был бы законным при выставлении и
    незаконным при начислении.

    Проекция `series_players`, а не свой запрос, — по той же причине: одна формула. Лишние
    два столбца в выборке дешевле второго места, читающего замороженную позицию.
    """
    return {player_id: row.position for player_id, row in series_players(series_id).items()}


def round_awards(
    fantasy_round: FantasyRound, positions: dict[int, str] | None = None
) -> RoundAwards:
    """Начисления по всем матчам тура серии и появления игроков на поле.

    Матчи берутся из явной связи `FantasyRoundMatch`, а не по номеру тура: перенесённые
    матчи чужих туров, сыгранные внутри окна серии, очки приносят (решение этапа 1).
    """
    rules = fantasy_round.series.scoring_rules.rules
    if positions is None:
        positions = series_positions(fantasy_round.series_id)
    matches = Match.objects.filter(fantasy_rounds__round=fantasy_round).prefetch_related(
        "events", "lineups"
    )

    awards: list[Award] = []
    appeared: set[int] = set()
    for match in matches:
        awards += match_awards(match, rules, positions)
        appeared |= match_appearances(match)
    return RoundAwards(awards=awards, appeared=frozenset(appeared))


def match_appearances(match: Match) -> set[int]:
    """Кто появился на поле в матче.

    Появление, а не сыгранные минуты: §4.2 платит очко уже за выход, и игрок, вышедший на
    90-й, его заработал. Считать такого несыгравшим значило бы автозаменой отобрать
    начисленное — очко исчезло бы из итога, оставшись в расшифровке.

    Матч, который не начинался, и матч, присуждённый технически, появлений не дают вовсе:
    очков они не приносят никому (решения этапов 2 и 3), и объявлять их участников
    вышедшими на поле нельзя.
    """
    until = played_until(match)
    if until is None or match.status == Match.Status.TECHNICAL_DEFEAT:
        return set()
    return set(on_pitch_intervals(match, live_events(match), until=until))


@dataclass(frozen=True, slots=True)
class AwardedRound:
    """Результат записи начислений: сколько строк записано и кто выходил на поле."""

    entries: int
    appeared: frozenset[int]


@transaction.atomic
def award_round_points(
    fantasy_round: FantasyRound, positions: dict[int, str] | None = None
) -> AwardedRound:
    """Записать начисления тура в `FantasyPointsEntry` и вернуть их число.

    Начисления получают все пятнадцать игроков состава, а не только стартовые: расшифровка
    должна показывать и то, что заработала скамейка, иначе автозамена тура (этап 4) выглядит
    как очки, взявшиеся ниоткуда. Какие из них попадут в итог команды — решают правила
    старта, автозамен и капитана, и это отдельный слой.

    Прошлые начисления тура удаляются перед записью: иначе повторный вызов упёрся бы в
    ограничение уникальности. Удаление безопасно именно потому, что отменённые начисления
    вычисляются заново вместе с остальными (см. `Award.is_voided`) — беречь от удаления
    нечего, и результат остаётся функцией от данных при любом числе запусков.

    Тем же проходом пишутся очки игрока за тур (`PlayerRoundPoints`): награды по всем
    игрокам здесь уже посчитаны, и до этапа 3 недели 8 те из них, кого не держит ни одна
    команда, просто выбрасывались фан-аутом по владельцам ниже.

    Статусы тура и итог команды считает `recalculation.recalculate_round`: здесь только
    начисления, чтобы слой «награды → строки» оставался проверяемым отдельно.

    [positions] передаёт вызывающий, если позиции серии у него уже есть: за один пересчёт их
    спрашивают дважды — здесь и в итоге команды, — а справочник на тик один и тот же.
    """
    round_result = round_awards(fantasy_round, positions)
    owners: dict[int, list[int]] = {}
    for player_id, team_id in FantasySquad.objects.filter(round=fantasy_round).values_list(
        "player_id", "team_id"
    ):
        owners.setdefault(player_id, []).append(team_id)

    entries = [
        FantasyPointsEntry(
            team_id=team_id,
            round=fantasy_round,
            match_id=award.match_id,
            player_id=award.player_id,
            event_id=award.event_id,
            rule_code=award.rule_code,
            points=award.points,
            is_voided=award.is_voided,
        )
        for award in round_result.awards
        for team_id in owners.get(award.player_id, ())
    ]
    FantasyPointsEntry.objects.filter(round=fantasy_round).delete()
    FantasyPointsEntry.objects.bulk_create(entries)
    _write_player_points(fantasy_round, round_result)
    return AwardedRound(entries=len(entries), appeared=round_result.appeared)


def _write_player_points(fantasy_round: FantasyRound, round_result: RoundAwards) -> None:
    """Очки каждого игрока за тур — из тех же наград, что и начисления команд.

    Набор строк задаётся теми, кто выходил на поле, а не теми, у кого есть награды: игрок,
    отыгравший без единого начисления, обязан получить честный ноль, а не пропасть из формы.
    Наоборот тоже: награда игрока, которого нет в `appeared`, свои очки не теряет — сумма
    ведётся по наградам, а появления лишь задают нижнюю границу набора.

    Отменённое по VAR не складывается: см. докстроку `PlayerRoundPoints`.

    Прошлые строки тура удаляются перед записью — той же причины, что и у начислений выше:
    результат обязан остаться функцией от данных при любом числе запусков.
    """
    totals: dict[int, int] = dict.fromkeys(round_result.appeared, 0)
    for award in round_result.awards:
        if award.is_voided:
            continue
        totals[award.player_id] = totals.get(award.player_id, 0) + award.points

    PlayerRoundPoints.objects.filter(round=fantasy_round).delete()
    PlayerRoundPoints.objects.bulk_create(
        [
            PlayerRoundPoints(round=fantasy_round, player_id=player_id, points=points)
            for player_id, points in totals.items()
        ]
    )
