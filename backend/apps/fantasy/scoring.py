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
from typing import Any

from django.db import transaction

from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasySquad,
    PlayerPrice,
)
from apps.fantasy.rules import points_for
from apps.ingest.aggregation import (
    CLEAN_SHEET_MINUTES,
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

    `event_id` пуст у правил, которые считаются не по событию, а по времени на поле —
    «вышел на поле», «60+», сухой матч, пропущенные. События для них не существует, и
    подставить туда чужое означало бы соврать пользователю в расшифровке (§4.3).
    """

    player_id: int
    rule_code: str
    points: int
    event_id: int | None = None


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
    if match.status == Match.Status.TECHNICAL_DEFEAT:
        # Результат присуждён решением, а не сыгран. События в базе при этом настоящие
        # (матч 195: четыре гола у обеих команд при счёте 3:0), но заявок нет, и минуты,
        # «вышел на поле», сухой матч и пропущенные посчитать не из чего. Начислить одни
        # голы значило бы выдать нападающему очки за аннулированный матч, а его вратарю —
        # ноль. Решение заказчика от 2026-08-30: такой матч не приносит очков никому.
        return []

    events = live_events(match)
    intervals = on_pitch_intervals(match, events)
    slots = {slot.player_id: slot for slot in match.lineups.all()}

    awards: list[Award] = []
    for player_id, interval in intervals.items():
        position = positions.get(player_id)
        if position is None:
            continue
        awards += _time_awards(events, slots[player_id], interval, rules, position)

    for event in events:
        awards += _event_awards(event, rules, positions)

    return [award for award in awards if award.points]


def _time_awards(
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
    awards = [Award(slot.player_id, appearance, points_for(rules, appearance, position))]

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
                slot.player_id,
                RuleCode.CLEAN_SHEET,
                points_for(rules, RuleCode.CLEAN_SHEET, position),
            )
        )

    pairs = conceded // GOALS_CONCEDED_STEP
    if pairs:
        awards.append(
            Award(
                slot.player_id,
                RuleCode.GOALS_CONCEDED,
                points_for(rules, RuleCode.GOALS_CONCEDED, position) * pairs,
            )
        )
    return awards


def _event_awards(
    event: MatchEvent,
    rules: dict[str, Any],
    positions: dict[int, str],
) -> list[Award]:
    """Начисления по одному событию матча — автору и, если он есть, ассистенту."""
    awards: list[Award] = []
    position = positions.get(event.player_id)

    if event.event_type in GOAL_TYPES:
        if position is not None:
            awards.append(
                Award(
                    event.player_id,
                    RuleCode.GOAL,
                    points_for(rules, RuleCode.GOAL, position),
                    event.pk,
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
                    assist_id,
                    RuleCode.ASSIST,
                    points_for(rules, RuleCode.ASSIST, assist_position),
                    event.pk,
                )
            )
        return awards

    rule_code = EVENT_RULES.get(event.event_type)
    if rule_code is None or position is None:
        return awards
    awards.append(
        Award(event.player_id, rule_code, points_for(rules, rule_code, position), event.pk)
    )
    return awards


def round_awards(fantasy_round: FantasyRound) -> list[Award]:
    """Начисления по всем матчам тура серии.

    Матчи берутся из явной связи `FantasyRoundMatch`, а не по номеру тура: перенесённые
    матчи чужих туров, сыгранные внутри окна серии, очки приносят (решение этапа 1).
    """
    rules = fantasy_round.series.scoring_rules.rules
    positions = dict(
        PlayerPrice.objects.filter(series_id=fantasy_round.series_id).values_list(
            "player_id", "position"
        )
    )
    matches = Match.objects.filter(fantasy_rounds__round=fantasy_round).prefetch_related(
        "events", "lineups"
    )
    return [award for match in matches for award in match_awards(match, rules, positions)]


@transaction.atomic
def award_round_points(fantasy_round: FantasyRound) -> int:
    """Записать начисления тура в `FantasyPointsEntry` и вернуть их число.

    Начисления получают все пятнадцать игроков состава, а не только стартовые: расшифровка
    должна показывать и то, что заработала скамейка, иначе автозамена тура (этап 4) выглядит
    как очки, взявшиеся ниоткуда. Какие из них попадут в итог команды — решают правила
    старта, автозамен и капитана, и это отдельный слой.

    Прошлые начисления тура удаляются перед записью: иначе повторный вызов упёрся бы в
    ограничение уникальности. Полноценный пересчёт со статусами тура и обработкой отмен
    после VAR — этап 3; здесь ровно столько, чтобы движок переживал второй запуск.
    """
    awards = round_awards(fantasy_round)
    owners: dict[int, list[int]] = {}
    for player_id, team_id in FantasySquad.objects.filter(round=fantasy_round).values_list(
        "player_id", "team_id"
    ):
        owners.setdefault(player_id, []).append(team_id)

    entries = [
        FantasyPointsEntry(
            team_id=team_id,
            round=fantasy_round,
            player_id=award.player_id,
            event_id=award.event_id,
            rule_code=award.rule_code,
            points=award.points,
        )
        for award in awards
        for team_id in owners.get(award.player_id, ())
    ]
    FantasyPointsEntry.objects.filter(round=fantasy_round).delete()
    FantasyPointsEntry.objects.bulk_create(entries)
    return len(entries)
