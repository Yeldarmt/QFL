"""Поводы для пуша со стороны матчей: гол любимого клуба, старт и конец, объявленные составы (§2.4).

Модуль отвечает на один вопрос — КОГДА и КОМУ справочная часть просит послать пуш. Как этот пуш
дойдёт (тумблер, тихие часы, язык, журнал отправок, мёртвый токен), решает
`apps/devices/delivery.py`, и повторять его правила здесь нельзя: второй экземпляр разошёлся бы
с первым. Парен к `apps/fantasy/notifications.py` — там поводы фэнтези, здесь справочные.

Пять решений kickoff этапа 5 недели 7, без которых код читается неправильно:

1. **Что изменилось в матче, рассказывает ingest** (`ingest.mappers.MatchChanges`), а рассылку
   зовёт задача после его возврата. Запрос к FCM внутри прохода синхронизации растянул бы её на
   время сети, а один мёртвый токен не должен ронять загрузку матча.

2. **«Тот же самый гол» — это счёт, а не строка события.** Ключ описывает СЛЕДСТВИЕ гола:
   источник, пересоздавший событие при правке протокола, даёт тому же голу новый `pk`, и
   дедупликация по `pk` принесла бы человеку дубль при проходе раз в 30 секунд. Счёт от
   пересоздания не меняется. Принятая цена: гол, вернувший счёт к ранее виденному значению
   (отмена плюс новый гол), промолчит — случай разбирается по журналу отправок.

   Чего этот ключ НЕ лечит: лишнюю строку события. `apply_match_details` события не удаляет,
   поэтому правка минуты (45 → 46) оставляет в базе две строки одного гола — ключ
   `matchevent_dedup` включает минуту, — и счёт по событиям становится 2:0 при табло 1:0.
   Соврал бы любой ключ, потому что соврали данные; та же строка удваивает и фэнтези-очки, то
   есть чинится это сверкой событий в ingest, а не здесь (тест
   `test_stale_duplicate_event_inflates_the_score_it_announces` фиксирует следствие нарочно).

3. **Корректирующего пуша именно о голе нет.** §4.3 его обещает, но `is_voided` не выставляется
   нигде в ingest, а `docs/ingest-verification.md` объявляет поведение источника при VAR-отмене
   слепой зоной сверки: «источник, судя по всему, правит события молча». Гасить события по
   признаку «исчезло из выдачи» значило бы править периметр начисления очков на догадке, а сбой
   парсинга при таком правиле стал бы молчаливым занижением очков. Уже помеченный отменённым гол
   пуша не даёт и в счёт не идёт; об изменении очков рассказывает `round_points_corrected`.

4. **Любимый клуб читается из двух полей, но не из обоих сразу** — у вошедшего из профиля, у
   гостя из `Device.favorite_team`. Правило живёт в `delivery._devices`, а не здесь.

5. **Старт, конец и составы уходят «по моим матчам», а не всем.** §2.4 объёма не называет, но
   восемь матчей тура дали бы до 24 пушей всем в один игровой день — самый короткий путь к тому,
   что человек выключит пуши целиком. Зритель матча — болельщик одного из клубов ЛИБО владелец
   состава, чьи игроки в нём играют (`fantasy.notifications.owners_watching`).
"""

import logging
from dataclasses import dataclass

from django.conf import settings

from apps.catalog.models import Team
from apps.devices.delivery import Audience, PushRequest, deliver, was_delivered
from apps.devices.push.base import PushSender
from apps.devices.push.factory import get_push_sender
from apps.fantasy.notifications import owners_watching
from apps.ingest.mappers import MatchChanges
from apps.matches.models import Match, MatchEvent

logger = logging.getLogger(__name__)

GOAL_EVENT = "favorite_team_goal"
STARTED_EVENT = "match_started"
FINISHED_EVENT = "match_finished"
LINEUPS_EVENT = "lineups_published"

# Типы событий, которые меняют счёт. Незабитый пенальти в этот список не входит, забитый —
# входит: §4.3 разводит их отдельными типами, а на табло они неразличимы.
SCORING_TYPES = (
    MatchEvent.EventType.GOAL,
    MatchEvent.EventType.PENALTY_GOAL,
    MatchEvent.EventType.OWN_GOAL,
)

LANGUAGES = tuple(code for code, _ in settings.LANGUAGES)


@dataclass(frozen=True, slots=True)
class Goal:
    """Гол матча и счёт, который он сделал.

    `team_id` — клуб, которому гол ЗАЧТЁН, а не клуб автора: автогол увеличивает счёт
    противника, и «Қайраттың голы» об автоголе игрока «Астаны» назвал бы не тот клуб.
    """

    team_id: int
    home_score: int
    away_score: int

    @property
    def score_key(self) -> str:
        return f"{self.home_score}-{self.away_score}"


@dataclass(frozen=True, slots=True)
class MatchNotice:
    """Что ушло по одному матчу — для лога задачи синхронизации."""

    match_id: int
    goals_sent: int
    status_sent: int
    lineups_sent: int


@dataclass(frozen=True, slots=True)
class _Plan:
    """Что по этому матчу осталось разослать — до того, как создан канал доставки.

    Отделено от самой рассылки, чтобы канал не создавался ради матча, о котором сказать нечего:
    у боевого отправителя в конструкторе чтение service account, а проход календаря ходит раз в
    пять минут и в большинстве проходов повода не даёт вовсе. Без этого разделения ненастроенный
    FCM ронял бы саму синхронизацию, а не только пуши.
    """

    goals: tuple[Goal, ...]
    statuses: tuple[str, ...]
    lineups: bool

    @property
    def is_empty(self) -> bool:
        return not (self.goals or self.statuses or self.lineups)


def notify_match_changes_many(
    changes: list[MatchChanges], *, sender: PushSender | None = None
) -> list[MatchNotice]:
    """Разослать всё, о чём проход синхронизации дал повод. Матчи без поводов в ответ не попадают.

    Пачкой, а не по матчу: задачи всегда приходят со списком, а канал создаётся один на проход —
    в туре восемь матчей, и каждый заново читал бы service account и заново брал access-токен у
    Google. Единичной версии у этой функции нет намеренно: она была бы вторым описанием той же
    последовательности без продакшн-потребителя (находка `dead-code` этапа).
    """
    pending = []
    for one in changes:
        plan = _plan(one)
        if not plan.is_empty:
            pending.append((one.match, plan))
    if not pending:
        return []

    channel = sender or get_push_sender()
    return [_announce(match, plan, channel) for match, plan in pending]


def _plan(changes: MatchChanges) -> _Plan:
    """Собрать список поводов по матчу, не отправляя ничего."""
    return _Plan(
        goals=tuple(_pending_goals(changes)),
        statuses=tuple(_status_notices(changes)),
        lineups=changes.lineups_published,
    )


def _announce(match: Match, plan: _Plan, channel: PushSender) -> MatchNotice:
    """Разослать собранный план.

    Порядок — гол, статус, составы — совпадает с порядком, в котором человек узнаёт о матче, и
    на дедупликацию не влияет: у каждого повода свой ключ в журнале.
    """
    status_sent = lineups_sent = 0
    if plan.statuses or plan.lineups:
        # Зрители считаются один раз на матч, а не на повод: старт, конец и составы могут
        # совпасть в одном проходе, и запрос к составам тура повторился бы трижды подряд.
        watchers = _watchers(match)
        status_sent = sum(
            _announce_status(match, event, watchers, channel) for event in plan.statuses
        )
        lineups_sent = _announce_lineups(match, watchers, channel) if plan.lineups else 0

    notice = MatchNotice(
        match_id=match.pk,
        goals_sent=sum(_announce_goal(match, goal, channel) for goal in plan.goals),
        status_sent=status_sent,
        lineups_sent=lineups_sent,
    )
    logger.info(
        "Пуши матча %s: голов %s, статус %s, составы %s",
        notice.match_id,
        notice.goals_sent,
        notice.status_sent,
        notice.lineups_sent,
    )
    return notice


def _pending_goals(changes: MatchChanges) -> list[Goal]:
    """Голы, о которых на этом проходе ещё не рассказывали.

    Два условия, и оба обязательны. **Детали матча** — потому что проход календаря событий не
    видит вовсе, а у перепарса сезона (`backfill_season`) голы в базе есть и в журнале отправок
    их нет: без этого условия ближайший проход календаря объявил бы все голы доигранного тура.
    **Матч идёт или только что закончился** — потому что гол новость, пока идёт игра; о
    доигранном матче человеку говорит итоговый счёт, а не пять пушей подряд.
    """
    match = changes.match
    if not changes.details_applied:
        return []
    if match.status not in Match.LIVE_STATUSES and not changes.finished:
        return []

    return [goal for goal in _goals(match) if not was_delivered(_goal_key(match, goal))]


def _goals(match: Match) -> list[Goal]:
    """Голы матча по порядку и счёт после каждого из них.

    Счёт считается по событиям, а НЕ берётся из `Match.home_score`: источник обновляет счёт и
    список событий независимо, и на проходе, где гол уже приехал, а счёт ещё прежний, ключ
    дедупликации совпал бы с ключом предыдущего гола — второй гол промолчал бы навсегда.

    Отменённые события (`is_voided`) в счёт не идут и пуша не дают: отменённый гол — не гол
    (решение kickoff 3).
    """
    home = away = 0
    goals: list[Goal] = []
    events = match.events.filter(event_type__in=SCORING_TYPES, is_voided=False).order_by(
        "minute", "pk"
    )
    for event in events:
        scored_for = _scored_for(match, event)
        if scored_for == match.home_team_id:
            home += 1
        else:
            away += 1
        goals.append(Goal(team_id=scored_for, home_score=home, away_score=away))
    return goals


def _scored_for(match: Match, event: MatchEvent) -> int:
    """Клуб, которому гол зачтён. У автогола это противник автора."""
    if event.event_type != MatchEvent.EventType.OWN_GOAL:
        return event.team_id
    return match.away_team_id if event.team_id == match.home_team_id else match.home_team_id


def _status_notices(changes: MatchChanges) -> list[str]:
    """Коды событий статуса, наступивших на этом проходе.

    Оба сразу возможны: матч, начавшийся и закончившийся между двумя проходами календаря, —
    редкость, но статус тогда прыгает через `live`, и молчать о нём целиком было бы хуже.
    """
    events = []
    if changes.kicked_off:
        events.append(STARTED_EVENT)
    if changes.finished:
        events.append(FINISHED_EVENT)
    return events


def _announce_goal(match: Match, goal: Goal, channel: PushSender) -> int:
    scorer = match.home_team if goal.team_id == match.home_team_id else match.away_team
    report = deliver(
        PushRequest(
            event=GOAL_EVENT,
            dedup_key=_goal_key(match, goal),
            audience=Audience.fans_of(goal.team_id),
            params={
                "match_id": match.pk,
                "team_id": goal.team_id,
                # Родительный падеж есть только у казахского и только у заполненных клубов
                # (§3.1): пустое значение переводит текст на формулировку без падежа.
                "team_genitive": scorer.name_kk_genitive,
            },
            localized_params=_localized(match, goal.home_score, goal.away_score, scorer=scorer),
        ),
        sender=channel,
    )
    return report.sent


def _announce_status(match: Match, event: str, audience: Audience, channel: PushSender) -> int:
    # Итоговый счёт берётся у источника, а не из событий: он и есть официальный результат, а
    # событий протокола к финальному свистку источник мог ещё не досчитать.
    report = deliver(
        PushRequest(
            event=event,
            dedup_key=f"{event}:match:{match.pk}",
            audience=audience,
            params={"match_id": match.pk},
            localized_params=_localized(match, match.home_score or 0, match.away_score or 0),
        ),
        sender=channel,
    )
    return report.sent


def _announce_lineups(match: Match, audience: Audience, channel: PushSender) -> int:
    report = deliver(
        PushRequest(
            event=LINEUPS_EVENT,
            dedup_key=f"{LINEUPS_EVENT}:match:{match.pk}",
            audience=audience,
            params={"match_id": match.pk},
            localized_params=_localized(match, 0, 0),
        ),
        sender=channel,
    )
    return report.sent


def _watchers(match: Match) -> Audience:
    """Кому этот матч свой (решение kickoff 5)."""
    return Audience.watchers_of(
        team_ids=(match.home_team_id, match.away_team_id),
        user_ids=owners_watching(match),
    )


def _goal_key(match: Match, goal: Goal) -> str:
    """Ключ дедупликации гола — счёт, а не идентификатор события (решение kickoff 2)."""
    return f"{GOAL_EVENT}:match:{match.pk}:score:{goal.score_key}"


def _localized(
    match: Match, home_score: int, away_score: int, *, scorer: Team | None = None
) -> dict[str, dict[str, str]]:
    """Названия клубов и счёт на каждом из трёх языков.

    Без этого русское устройство получило бы «Гол: Қайрат»: `params` одна на рассылку, а текст
    собирается на языке устройства. Явные `name_kk / name_ru / name_en` справочник держит ровно
    для этого (§6.1), и брать здесь `name` нельзя — оно смотрит на язык запроса, которого у
    фоновой задачи нет.
    """
    home = _names(match.home_team)
    away = _names(match.away_team)
    scored = _names(scorer) if scorer is not None else None
    return {
        language: {
            "match": f"{home[language]} — {away[language]}",
            "score": f"{home[language]} {home_score}:{away_score} {away[language]}",
            **({"team": scored[language]} if scored is not None else {}),
        }
        for language in LANGUAGES
    }


def _names(team: Team) -> dict[str, str]:
    """Название клуба по языкам с фолбэком на русское — как `models_base.localized_name`."""
    return {
        "kk": team.name_kk or team.name_ru,
        "ru": team.name_ru,
        "en": team.name_en or team.name_ru,
    }
