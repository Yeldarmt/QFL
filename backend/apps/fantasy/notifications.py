"""Поводы для пуша со стороны фэнтези: дедлайн тура и очки за тур (§4.3, §6.4, §10).

Модуль отвечает на один вопрос — КОГДА и КОМУ фэнтези просит послать пуш. Как этот пуш дойдёт
(тумблер, тихие часы, язык, журнал отправок, мёртвый токен), решает `apps/devices/delivery.py`, и
повторять его правила здесь нельзя: второй экземпляр разошёлся бы с первым.

Сюда же вынесен `owners_watching` — ответ фэнтези на чужой вопрос «кому этот матч свой».
Спрашивает его справочная часть (`apps/matches/notifications.py`), а состав тура знает только
фэнтези.

Четыре решения kickoff этапа 4 недели 7, без которых код читается неправильно:

1. **Напоминание о дедлайне различает три состояния состава, а не два.** `lineup.carry_over_squads`
   переносит состав прошлого тура в момент ЗАМОРОЗКИ, то есть уже после дедлайна, — значит
   отсутствие строк состава ДО дедлайна означает два разных будущих: человек сыграет прошлым
   составом и не знает об этом либо не сыграет вовсе. Тексты разведены (`push_events`), а
   категория и тумблер остались одни на горизонт.

2. **Окно «за час» — 90 минут.** Задача ежечасная (§6.4), а дедлайны на круглые часы не попадают:
   при дедлайне 18:05 буквальное окно в 60 минут пропустило бы проход 17:00 (65 минут) и сработало
   бы в 18:00 — за пять минут до закрытия составов, за которые состав не собрать. С окном 90 минут
   пуш приходит за 30–90 минут всегда.

3. **Итог тура рассылается по факту «тур доигран», а не по непустому `changed`.** `changed` —
   дельта ОДНОГО прохода пересчёта, а пересчёт ходит раз в пять минут: у команды, чьи игроки
   играли в субботу, на последнем (воскресном) проходе дельта нулевая, и по `changed` она не
   получила бы итог вовсе. Поэтому итог адресуется всем командам с составом на тур, а `changed`
   остаётся тому, ради чего движок его и возвращает, — корректирующему пушу §4.3.

4. **Повторов не допускает журнал отправок, а не новое поле на `FantasyRound`.** Отправка
   пробуется на каждом проходе, пока тур `provisional`; второй раз не пускает `dedup_key`.

Рассылка вызывается ИЗ ЗАДАЧИ, после того как пересчёт вернул результат, а не из самого движка:
`recalculate_round` работает под `transaction.atomic` и держит тур в `select_for_update`, и запрос
к FCM внутри этой транзакции растянул бы блокировку тура на время сети.
"""

import logging
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum

from django.utils import timezone

from apps.devices.delivery import Audience, PushRequest, deliver, was_delivered
from apps.devices.push.base import PushSender
from apps.devices.push.factory import get_push_sender
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundScore,
    FantasySquad,
    FantasyTeam,
)
from apps.fantasy.recalculation import RoundRecalculation
from apps.matches.models import Match

logger = logging.getLogger(__name__)

SUMMARY_EVENT = "round_points"
CORRECTION_EVENT = "round_points_corrected"


class SquadState(StrEnum):
    """В каком положении команда встречает дедлайн тура.

    Различие между `CARRIED` и `EMPTY` — не оттенок вежливости, а разное будущее: первый сыграет
    перенесённым составом, второй не сыграет никак.
    """

    SET = "set"
    CARRIED = "carried"
    EMPTY = "empty"


@dataclass(frozen=True, slots=True)
class Horizon:
    """Окно напоминания о дедлайне: за сколько до него напоминаем и какими словами.

    Границы окна, а не точка: задача ходит раз в час, а дедлайны на круглые часы не попадают.
    """

    key: str
    opens: timedelta
    closes: timedelta
    events: Mapping[SquadState, str]

    def is_open(self, left: timedelta) -> bool:
        return self.closes < left <= self.opens


HORIZONS: tuple[Horizon, ...] = (
    Horizon(
        key="24h",
        opens=timedelta(hours=24),
        # Нижняя граница — не «ноль», а два часа: отброшенный тихими часами суточный пуш
        # возвращается сам следующим проходом, пока окно открыто (решение 2 этапа 3), но
        # присылать суточное напоминание за час до дедлайна было бы неправдой. Само число
        # из заголовка снято 2026-09-06 (`push_events.py`) — именно из-за этого смещения.
        closes=timedelta(hours=2),
        events={
            SquadState.SET: "deadline_24h_set",
            SquadState.CARRIED: "deadline_24h_carried",
            SquadState.EMPTY: "deadline_24h_empty",
        },
    ),
    Horizon(
        key="1h",
        opens=timedelta(minutes=90),
        closes=timedelta(0),
        events={
            SquadState.SET: "deadline_1h_set",
            SquadState.CARRIED: "deadline_1h_carried",
            SquadState.EMPTY: "deadline_1h_empty",
        },
    ),
)


@dataclass(frozen=True, slots=True)
class Reminder:
    """Итог напоминания по одному туру и одному горизонту — для лога задачи."""

    round_id: int
    horizon: str
    sent: int
    duplicates: int


@dataclass(frozen=True, slots=True)
class PointsNotice:
    """Итог рассылки очков по одному туру — для лога задачи пересчёта."""

    round_id: int
    summary_sent: int
    corrections_sent: int


def owners_watching(match: Match) -> tuple[int, ...]:
    """Владельцы составов, чьи игроки играют в этом матче.

    Единственный вопрос, который справочная часть задаёт фэнтези, и потому он живёт здесь, а
    не в `apps/matches`: пуши о старте, конце и составах матча адресованы «моим матчам»
    (решение kickoff 5 этапа 5 недели 7), а «мой» — это матч любимого клуба ЛИБО матч, где
    играют мои игроки. Первую половину знает справочник, вторую — только фэнтези.

    Тур ищется через `FantasyRoundMatch`, а не по номеру тура матча: перенесённые матчи
    привязаны к туру серии явно (см. докстроку модели), и по номеру владелец перенесённого
    матча не получил бы ни очков, ни пуша.
    """
    return tuple(
        FantasySquad.objects.filter(
            round__matches__match=match,
            player__team_id__in=(match.home_team_id, match.away_team_id),
        )
        .values_list("team__user_id", flat=True)
        .distinct()
    )


def send_deadline_reminders(now: datetime | None = None) -> list[Reminder]:
    """Напомнить о дедлайнах туров, чьё окно открыто (§6.4).

    Берутся только туры со статусом «впереди»: замороженный, идущий и зафиксированный тур
    напоминать не о чем, а выборкой это стоит дешевле, чем проверкой на каждом туре серии.
    """
    moment = now or timezone.now()
    rounds = FantasyRound.objects.filter(
        status=FantasyRound.Status.UPCOMING,
        deadline_at__gt=moment,
        deadline_at__lte=moment + max(horizon.opens for horizon in HORIZONS),
    )

    # Канал один на весь проход: у боевого в конструкторе чтение service account, а туров с
    # открытым окном в серии может быть несколько.
    channel = get_push_sender()
    return [
        _remind(fantasy_round, horizon, channel)
        for fantasy_round in rounds
        for horizon in HORIZONS
        if horizon.is_open(fantasy_round.deadline_at - moment)
    ]


def notify_round_points(
    fantasy_round: FantasyRound,
    result: RoundRecalculation,
    *,
    sender: PushSender | None = None,
) -> PointsNotice | None:
    """Рассказать об очках за тур: итог и, если протокол потом правился, поправку (§4.3).

    `None` — повода не было: тур ещё идёт, ещё не начинался или зафиксирован.

    Итог пробуется на каждом проходе, пока тур `provisional`, и второй раз его не пустит журнал
    отправок. Это же даёт бесплатную вторую попытку тому, кого первый проход застал в тихих часах:
    его записи в журнале нет, значит пуш ему ещё не уходил.

    Корректирующий пуш шлётся только тогда, когда итог по туру УЖЕ уходил раньше: на первом
    проходе `changed` — это и есть подсчёт, а не исправление, и второе сообщение вслед за первым
    было бы дублем.
    """
    if result.skipped or result.status != FantasyRound.Status.PROVISIONAL:
        return None

    summary_key = f"{SUMMARY_EVENT}:round:{fantasy_round.pk}"
    summarised_before = was_delivered(summary_key)

    channel = sender or get_push_sender()
    summary = _summary(fantasy_round, summary_key, channel)
    corrections = (
        _corrections(fantasy_round, result.changed, channel)
        if summarised_before and result.changed
        else 0
    )
    if not summary and not corrections:
        return None
    return PointsNotice(
        round_id=fantasy_round.pk, summary_sent=summary, corrections_sent=corrections
    )


def notify_recalculated_rounds(
    results: Mapping[int, RoundRecalculation],
) -> list[PointsNotice]:
    """То же для пачки туров — регулярный проход пересчёта (`recalculate_active_rounds`)."""
    interesting = [
        round_id
        for round_id, result in results.items()
        if not result.skipped and result.status == FantasyRound.Status.PROVISIONAL
    ]
    if not interesting:
        return []

    channel = get_push_sender()
    notices = [
        notify_round_points(fantasy_round, results[fantasy_round.pk], sender=channel)
        for fantasy_round in FantasyRound.objects.filter(pk__in=interesting)
    ]
    return [notice for notice in notices if notice is not None]


def _remind(fantasy_round: FantasyRound, horizon: Horizon, channel: PushSender) -> Reminder:
    """Разослать один горизонт одного тура — по группе на каждое состояние состава.

    Ключ дедупликации общий для всех трёх групп и назван горизонтом, а не событием: человек,
    собравший состав между двумя проходами, иначе получил бы «состава нет» и следом «состав
    готов» — два напоминания об одном дедлайне.
    """
    dedup_key = f"deadline_{horizon.key}:round:{fantasy_round.pk}"
    reports = [
        deliver(
            PushRequest(
                event=horizon.events[state],
                dedup_key=dedup_key,
                audience=Audience.users(user_ids),
                params={"round": fantasy_round.round},
            ),
            sender=channel,
        )
        for state, user_ids in _squad_states(fantasy_round).items()
        if user_ids
    ]
    reminder = Reminder(
        round_id=fantasy_round.pk,
        horizon=horizon.key,
        sent=sum(report.sent for report in reports),
        duplicates=sum(report.duplicates for report in reports),
    )
    logger.info(
        "Напоминание о дедлайне тура %s (%s): отправлено %s, уже уходило %s",
        reminder.round_id,
        reminder.horizon,
        reminder.sent,
        reminder.duplicates,
    )
    return reminder


def _squad_states(fantasy_round: FantasyRound) -> dict[SquadState, list[int]]:
    """Разложить владельцев команд серии по состоянию их состава на этот тур.

    Прошлый тур ищется тем же способом, что и переносом составов (`previous_in_series` — по
    дедлайну, а не по номеру): иначе напоминание обещало бы перенос из тура, которого ещё не было.
    """
    owners = dict(
        FantasyTeam.objects.filter(series_id=fantasy_round.series_id).values_list("pk", "user_id")
    )
    ready = set(FantasySquad.objects.filter(round=fantasy_round).values_list("team_id", flat=True))
    previous = fantasy_round.previous_in_series()
    carried = (
        set(FantasySquad.objects.filter(round=previous).values_list("team_id", flat=True))
        if previous is not None
        else set()
    )

    states: dict[SquadState, list[int]] = {state: [] for state in SquadState}
    for team_id, user_id in owners.items():
        if team_id in ready:
            state = SquadState.SET
        elif team_id in carried:
            state = SquadState.CARRIED
        else:
            state = SquadState.EMPTY
        states[state].append(user_id)
    return states


def _summary(fantasy_round: FantasyRound, dedup_key: str, channel: PushSender) -> int:
    """Итог за тур каждому, у кого на этот тур есть состав.

    Не всем командам серии: у человека, который в туре не играл, «Ваш результат: 0» — не новость,
    а напоминание о том, что его команды в туре не было.
    """
    reports = [
        deliver(
            PushRequest(
                event=SUMMARY_EVENT,
                dedup_key=dedup_key,
                audience=Audience.users(user_ids),
                params=_params(fantasy_round, points),
            ),
            sender=channel,
        )
        for points, user_ids in _points_groups(fantasy_round, _teams_with_squad(fantasy_round))
    ]
    return sum(report.sent for report in reports)


def _corrections(
    fantasy_round: FantasyRound, changed: Mapping[int, int], channel: PushSender
) -> int:
    """Поправка тем, у кого итог за тур изменился после рассылки (§4.3).

    Ключ дедупликации несёт НОВЫЙ итог: пересчёт, запущенный трижды на тех же данных, даёт то же
    число и второго пуша не производит, а настоящая правка протокола даёт другое и проходит.
    Принятая цена — коррекция, вернувшая очки к ранее виденному значению, промолчит.
    """
    reports = [
        deliver(
            PushRequest(
                event=CORRECTION_EVENT,
                dedup_key=f"{CORRECTION_EVENT}:round:{fantasy_round.pk}:total:{points}",
                audience=Audience.users(user_ids),
                params=_params(fantasy_round, points),
            ),
            sender=channel,
        )
        for points, user_ids in _points_groups(fantasy_round, set(changed))
    ]
    return sum(report.sent for report in reports)


def _teams_with_squad(fantasy_round: FantasyRound) -> set[int]:
    return set(FantasySquad.objects.filter(round=fantasy_round).values_list("team_id", flat=True))


def _points_groups(fantasy_round: FantasyRound, team_ids: set[int]) -> list[tuple[int, list[int]]]:
    """Сгруппировать владельцев по числу очков за тур.

    Группировка нужна не для экономии: текст пуша называет очки, а `deliver` собирает текст один
    раз на рассылку. Команды с одинаковым итогом — это и есть те, кому уходит одно сообщение.
    Команда без строки итога считается нулевой: строка не заводится, пока никто не набрал очков.
    """
    if not team_ids:
        return []

    totals = dict(
        FantasyRoundScore.objects.filter(round=fantasy_round, team_id__in=team_ids).values_list(
            "team_id", "total"
        )
    )
    groups: dict[int, list[int]] = defaultdict(list)
    for team_id, user_id in FantasyTeam.objects.filter(pk__in=team_ids).values_list(
        "pk", "user_id"
    ):
        groups[totals.get(team_id, 0)].append(user_id)
    return sorted(groups.items())


def _params(fantasy_round: FantasyRound, points: int) -> dict[str, object]:
    return {
        "round": fantasy_round.round,
        "points": points,
        "series_id": fantasy_round.series_id,
    }
