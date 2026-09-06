"""Задачи синхронизации с источником (§6.4).

Три правила, за которыми стоят конкретные грабли:

1. **Состав грузится раньше событий.** Источник оставляет идентификатор игрока пустым
   в 22 % событий, и восстановить его можно только через состав матча по паре
   (клуб, номер). Обратный порядок теряет 601 событие из 2764 (docs/data-audit.md §5).
2. **Задачи не пишут в модели напрямую** — только через `ingest/mappers.py`, иначе
   граница DTO → модели обходится, а вместе с ней и резолв игрока.
3. **Молча не глотаем ничего.** Недоступность источника, изменение структуры и пустые
   данные — три разных алерта (§11), потому что чинятся они по-разному.

Частота вне дней туров снижена осознанно: между турами календарь не меняется, а лишние
запросы к чужому сайту — это и нагрузка, и риск блокировки (решение заказчика 2026-08-28).
"""

import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError
from django.utils import timezone

from apps.catalog.models import Tournament
from apps.ingest import aggregation
from apps.ingest.alerts import AlertKind, send_alert
from apps.ingest.mappers import (
    IngestError,
    MatchChanges,
    apply_match_details,
    upsert_match_with_changes,
    upsert_player,
    upsert_standings,
    upsert_team,
)
from apps.matches import notifications, services
from apps.matches.models import Match
from apps.providers.base import (
    PREMIER_LEAGUE_SLUG,
    DataProvider,
    ProviderError,
    ProviderFormatError,
    ProviderUnavailableError,
)
from apps.providers.factory import get_provider

logger = logging.getLogger(__name__)

SEASON: int = settings.QFL_INGEST_SEASON
TOURNAMENT_SLUG = PREMIER_LEAGUE_SLUG

# Окно вокруг начала матча, в котором его стоит обновлять поштучно: окно списка у источника
# не гарантирует наличие текущего тура.
KICKOFF_WINDOW = timedelta(hours=3)

# Вне дней туров календарь и таблица меняются редко — ходим реже (решение заказчика).
MATCHES_IDLE_INTERVAL_SEC = 30 * 60
STANDINGS_IDLE_INTERVAL_SEC = 60 * 60
MATCHES_THROTTLE_KEY = "ingest:sync_matches:last_idle_run"
STANDINGS_THROTTLE_KEY = "ingest:sync_standings:last_idle_run"

# Счётчик медленных ответов общий для всех задач, поэтому алерт по нему шлём не чаще
# раза в 15 минут: иначе live-синк повторял бы его каждые 30 секунд.
SLOW_ALERT_COOLDOWN_KEY = "ingest:slow_alert_sent"
SLOW_ALERT_COOLDOWN_SEC = 900


def is_matchday() -> bool:
    """День тура определяется по данным, а не по календарю разработчика."""
    today = timezone.localdate()
    return Match.objects.filter(kickoff_at__date=today).exists()


def _idle_throttled(key: str) -> bool:
    """True, если вне дня тура ещё не пора работать."""
    return not is_matchday() and bool(cache.get(key))


def _mark_idle_run(key: str, interval_sec: int) -> None:
    """Отметить успешный прогон вне дня тура.

    Метка ставится ПОСЛЕ работы, а не до: упавший прогон не должен съедать окно —
    иначе после сбоя следующая попытка будет только через 30 минут или час.
    """
    if not is_matchday():
        cache.set(key, True, interval_sec)


def _alert_for(exc: Exception, context: dict[str, object]) -> None:
    """Разные причины — разные алерты: сбой сети чинится ожиданием, а изменение
    структуры требует правки парсера.

    `DatabaseError` попадает сюда же: слишком длинная строка от источника раньше
    поднимала `DataError` мимо всех `except` — задача падала, а алерта §11 не было.
    """
    if isinstance(exc, ProviderFormatError):
        send_alert(AlertKind.STRUCTURE_CHANGED, str(exc), context=context)
    elif isinstance(exc, ProviderUnavailableError):
        send_alert(AlertKind.SOURCE_UNAVAILABLE, str(exc), context=context)
    else:
        send_alert(AlertKind.INGEST_FAILED, str(exc), context=context)


def _watch_response_times(provider: DataProvider, context: dict[str, object]) -> None:
    """§11: алерт на рост времени ответа источника.

    Считаем медленные ОТВЕТЫ, а не длительность задачи: задача обходит десятки страниц
    с обязательными паузами по 2 секунды (§5.2), и её время — это в основном наши же
    ожидания. На живом прогоне такая проверка дала ложный алерт на 38 секунд.
    """
    slow = provider.slow_requests()
    if not slow or cache.get(SLOW_ALERT_COOLDOWN_KEY):
        return
    cache.set(SLOW_ALERT_COOLDOWN_KEY, True, SLOW_ALERT_COOLDOWN_SEC)
    send_alert(
        AlertKind.SLOW_RESPONSE,
        f"медленных ответов источника за последние 15 минут: {slow}",
        context=context,
    )


def _tournament() -> Tournament:
    return Tournament.objects.get(slug=TOURNAMENT_SLUG)


@shared_task(name="ingest.sync_catalog")
def sync_catalog() -> dict[str, int]:
    """Клубы и составы — раз в сутки (§6.4).

    Клубы берутся из списка матчей: только там источник отдаёт казахские и английские
    названия. Страница клуба добавляет город, сайт, год основания.
    """
    provider = get_provider()
    source = provider.source_key
    teams = players = 0

    try:
        # Первый проход создаёт клубы из списка матчей — только там источник отдаёт
        # казахские и английские названия. Второй обогащает их со страницы клуба
        # (город, сайт, год основания). Второй вызов `get_teams` берёт список из кеша
        # клиента (TTL 5 минут), поэтому лишнего запроса к источнику нет.
        for team_dto in provider.get_teams(SEASON):
            upsert_team(team_dto, source)
            teams += 1
        for team_dto in provider.get_teams(SEASON):
            upsert_team(provider.get_team(team_dto.external_id), source)
            for player_dto in provider.get_squad(team_dto.external_id):
                upsert_player(player_dto, source)
                players += 1
    except (ProviderError, IngestError, DatabaseError) as exc:
        _alert_for(exc, {"task": "sync_catalog"})
        raise

    if not teams:
        send_alert(AlertKind.EMPTY_DATA, "источник не вернул ни одного клуба")
        raise IngestError("sync_catalog: пустой список клубов")

    _watch_response_times(provider, {"task": "sync_catalog", "teams": teams})
    logger.info("sync_catalog: клубов %s, игроков %s", teams, players)
    return {"teams": teams, "players": players}


@shared_task(name="ingest.sync_matches")
def sync_matches() -> dict[str, int]:
    """Календарь, статусы, переносы — 5 минут в дни туров, 30 минут в остальные."""
    if _idle_throttled(MATCHES_THROTTLE_KEY):
        return {"skipped": 1}

    provider = get_provider()
    source = provider.source_key
    window = updated = 0
    changes: list[MatchChanges] = []

    try:
        for match_dto in provider.get_matches(TOURNAMENT_SLUG, SEASON):
            changes.append(upsert_match_with_changes(match_dto, source))
            window += 1
        for match in _matches_near_kickoff():
            external_id = match.external_id(source)
            if external_id:
                changes.append(_ingest_match_details(provider, external_id, source))
                updated += 1
    except (ProviderError, IngestError, DatabaseError) as exc:
        _alert_for(exc, {"task": "sync_matches"})
        raise
    finally:
        # В `finally`, а не после `raise`: один грязный матч в окне календаря иначе унёс бы
        # пуши за все матчи, которые проход уже успел обработать. Голы такую потерю переживают
        # (`sync_live_matches` выводит их из событий на каждом проходе, а журнал отправок не
        # даёт дубля), а переход «матч начался» и появление составов — нет: они видны ТОЛЬКО
        # на том проходе, где случились, потому что после записи статус и заявки в базе уже
        # новые, и `status_before` следующего прохода их не покажет.
        _notify_matches(changes)

    if not window:
        # Пуши на этом пути намеренно не уходят: пустое окно календаря — это сломанный парсер
        # (§11), и рассылать по такому проходу значило бы разослать поломку.
        send_alert(AlertKind.EMPTY_DATA, "окно календаря пришло пустым")
        raise IngestError("sync_matches: пустое окно календаря")

    _mark_idle_run(MATCHES_THROTTLE_KEY, MATCHES_IDLE_INTERVAL_SEC)
    _watch_response_times(provider, {"task": "sync_matches", "window": window})
    logger.info("sync_matches: из окна %s, поштучно %s", window, updated)
    return {"window": window, "updated": updated}


@shared_task(name="ingest.sync_live_matches")
def sync_live_matches() -> dict[str, int]:
    """Идущие матчи — раз в 30 секунд.

    Интервал 30, а не 15 из §6.4: при 8 матчах тура один проход это ≥16 секунд из-за
    ограничения «не чаще 1 запроса в 2 секунды» (§5.2), и при 15 секундах задачи
    накладывались бы. Решение заказчика от 2026-08-28.
    """
    live = list(_live_matches())
    if not live:
        # Ни одного запроса к источнику: §6.4 требует ходить «только при наличии live».
        return {"live": 0}

    provider = get_provider()
    source = provider.source_key
    synced = 0
    changes: list[MatchChanges] = []

    for match in live:
        external_id = match.external_id(source)
        if not external_id:
            continue
        try:
            details = provider.get_live_match_details(external_id)
            changes.append(apply_match_details(details, source))
            synced += 1
        except (ProviderError, IngestError, DatabaseError) as exc:
            # Один матч не должен уносить весь проход: остальные ещё идут.
            _alert_for(exc, {"task": "sync_live_matches", "match": external_id})
            logger.exception("sync_live_matches: матч %s не обновлён", external_id)

    _watch_response_times(provider, {"task": "sync_live_matches", "live": len(live)})

    # Голы, старт и конец матча — здесь: проход идёт раз в 30 секунд, и это единственное место,
    # которое видит матч в движении. После цикла, а не внутри: рассылка ходит в сеть. Своего
    # `finally` тут не нужно — цикл ловит ошибку каждого матча сам и идёт дальше.
    _notify_matches(changes)
    return {"live": len(live), "synced": synced}


@shared_task(name="ingest.sync_standings")
def sync_standings() -> dict[str, int]:
    """Таблица — 5 минут в дни туров, час в остальные (§6.4)."""
    if _idle_throttled(STANDINGS_THROTTLE_KEY):
        return {"skipped": 1}

    provider = get_provider()
    try:
        rows = provider.get_standings(TOURNAMENT_SLUG, SEASON)
        saved = upsert_standings(rows, TOURNAMENT_SLUG, SEASON, provider.source_key)
    except (ProviderError, IngestError, DatabaseError) as exc:
        _alert_for(exc, {"task": "sync_standings"})
        raise

    _mark_idle_run(STANDINGS_THROTTLE_KEY, STANDINGS_IDLE_INTERVAL_SEC)
    _watch_response_times(provider, {"task": "sync_standings", "rows": len(saved)})
    logger.info("sync_standings: строк %s", len(saved))
    return {"rows": len(saved)}


@shared_task(name="ingest.rebuild_player_stats")
def rebuild_player_stats() -> dict[str, int]:
    """Сезонная статистика игроков — источник её не отдаёт, считаем из событий."""
    tournament = _tournament()
    players = aggregation.rebuild_player_season_stats(tournament.pk, SEASON)
    logger.info("rebuild_player_stats: игроков %s", players)
    return {"players": players}


def _notify_matches(changes: list[MatchChanges]) -> None:
    """Разослать пуши за обработанные матчи, не позволяя рассылке уронить синхронизацию.

    Ошибка глушится здесь, а не в `deliver`: сама доставка исключений не выпускает (мёртвый
    токен и отказ FCM — её штатные исходы), поэтому досюда доезжает только сломанный канал или
    отказ базы. Авария синхронизации важнее провала рассылки, и подменять её исключением
    канала значило бы потерять в логе настоящую причину — тем более что вызов стоит в
    `finally`, где новое исключение вытеснило бы прежнее. Причина не теряется: `logger.exception`
    уезжает в Sentry (`config/sentry.py`, этап 2).
    """
    if not changes:
        return
    try:
        notifications.notify_match_changes_many(changes)
    except Exception:
        logger.exception("рассылка пушей матчей не удалась — синхронизация не прерывается")


def _ingest_match_details(provider: DataProvider, external_id: str, source: str) -> MatchChanges:
    """Матч целиком: состав, потом события — порядок обязателен."""
    details = provider.get_match_details(external_id)
    return apply_match_details(details, source)


def _matches_near_kickoff() -> list[Match]:
    now = timezone.now()
    return list(
        Match.objects.filter(
            kickoff_at__gte=now - KICKOFF_WINDOW,
            kickoff_at__lte=now + KICKOFF_WINDOW,
        ).order_by("kickoff_at")
    )


def _live_matches() -> list[Match]:
    """Та же выборка, что отдаёт `/matches/live/` — определение «матч идёт» одно (§11)."""
    return list(services.live_matches())
