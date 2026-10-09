"""Стенд закрытого теста: туры 1–2 заново под проигрыватель и серия, в которую их играют.

Раскладка (`setup_replay_stand`) идёт в таком порядке, и он не случаен:

1. `seed_mock` — справочник и сезон в исходном виде, туры 1–2 сыграны;
2. серия повтора, правила начисления, цены. Цены выводятся из сыгранного, поэтому идут ДО
   сброса: в фикстурах сыграны только туры 1–2, и после сброса все игроки встали бы на пол
   своей линии — бюджет перестал бы что-либо ограничивать (решение kickoff этапа 2);
3. сброс туров 1–2 и загрузка сезона через проигрыватель: матчи `scheduled`, время — из
   `ReplaySettings`, таблица — по сыгранному повтором, то есть нулевая;
4. туры серии, лиги, соперники с составами на тур 1.

Тур серии 2 при раскладке не заводится: его старт назначают в админке после трансферов
(`schedule_round_2`, вызывается сохранением настроек проигрывателя).
"""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError
from django.db.models import Q
from django.utils import timezone
from django_celery_beat.models import IntervalSchedule, PeriodicTask

from apps.catalog.models import Tournament
from apps.devices.models import PushDelivery
from apps.fantasy.management.commands.setup_fantasy_schedule import (
    SCHEDULE as FANTASY_SCHEDULE,
)
from apps.fantasy.models import FantasyRound, FantasySeries
from apps.fantasy.schedule import DEADLINE_LEAD, RoundPlan, setup_series_rounds
from apps.ingest.aggregation import rebuild_player_season_stats
from apps.ingest.loading import load_matches
from apps.ingest.management.commands.setup_ingest_schedule import SCHEDULE as INGEST_SCHEDULE
from apps.ingest.mappers import upsert_standings
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.base import PREMIER_LEAGUE_SLUG
from apps.providers.models import ReplaySettings
from apps.providers.replay import REPLAYED_ROUNDS, ReplayProvider

REPLAY_SERIES_NAMES = {
    "name_kk": "Сынақ сериясы",
    "name_ru": "Тестовая серия",
    "name_en": "Test series",
}
# Бюджет §4.1 — тот же, что у боевой серии: тест проверяет именно его ограничение.
REPLAY_SERIES_BUDGET = Decimal("100.0")

# Ускоренное расписание: только то, что отличается от штатного. Заморозка (раз в минуту) и
# напоминания (раз в час) не ускоряются — первая и так чаще дедлайна, вторые привязаны к окнам
# «за сутки» и «за час», которые от скорости повтора не зависят.
FAST_INTERVALS: dict[str, tuple[int, str]] = {
    # 10 секунд — около минуты матча при ×6: гол приходит пушем, пока он ещё новость.
    "ingest.sync_live_matches": (10, IntervalSchedule.SECONDS),
    # Переход «матч начался» видит календарь: при штатных 5 минутах матч ×6 успевал бы
    # сыграть полтайма до того, как база узнает о его начале.
    "ingest.sync_matches": (1, IntervalSchedule.MINUTES),
    "ingest.sync_standings": (1, IntervalSchedule.MINUTES),
    "fantasy.recalculate_active_rounds": (1, IntervalSchedule.MINUTES),
    # Штатно раз в сутки: на прогоне AC-2.5 карточка игрока после тура осталась пустой, хотя
    # он забил, — раскладка статистику обнуляет, а сутки тест не ждёт.
    "ingest.rebuild_player_stats": (5, IntervalSchedule.MINUTES),
}


class ReplayStandError(Exception):
    """Стенд нельзя разложить; текст — объяснение для человека у консоли или в админке."""


def _stand_flags() -> tuple[bool, bool]:
    """Пара флагов стенда из env: провайдер `replay` и `QFL_REPLAY_STAND`.

    Одна точка чтения для раскладки (`replay_stand_refusal`) и старта процессов
    (`stand_config_conflict`): правка условия в одном месте не разведёт их.
    """
    return ReplayProvider.code == settings.QFL_DATA_PROVIDER, bool(settings.QFL_REPLAY_STAND)


def replay_stand_refusal() -> str | None:
    """Почему здесь не стенд закрытого теста, или `None`, если стенд.

    Два условия, а не одно: стенд поднимается на VPS с боевыми настройками (`DEBUG` выключен),
    и гард по `DEBUG` там бесполезен. Одного `QFL_DATA_PROVIDER=replay` мало — опечатка в
    одной переменной не должна давать сброса сыгранных туров.
    """
    is_replay, stand_flag = _stand_flags()
    reasons = []
    if not is_replay:
        reasons.append(
            f"QFL_DATA_PROVIDER={settings.QFL_DATA_PROVIDER!r}, а нужен {ReplayProvider.code!r}"
        )
    if not stand_flag:
        reasons.append("QFL_REPLAY_STAND не включён")
    if not reasons:
        return None
    return (
        f"Это не стенд закрытого теста: {'; '.join(reasons)}. Раскладка стирает счёт, события "
        "и составы туров 1–2 и переписывает время матчей — в боевой базе это уничтожило бы "
        "сыгранное и сдвинуло людям дедлайны."
    )


def stand_config_conflict() -> str | None:
    """Чем окружение процесса противоречит стенду закрытого теста, или `None`.

    Проверяется на старте web, worker и beat. На прогоне AC-2.5 рестарт поднял стенд с
    `QFL_DATA_PROVIDER=mock` из `.env`: `sync_matches` записал туры 1–2 сыгранными из фикстуры,
    и тестерам ушёл ложный пуш «Матч бітті». Флаги стенда — пара: один без другого — опечатка.
    База стенда узнаётся по строке настроек проигрывателя — её пишет только раскладка стенда.
    """
    is_replay, stand_flag = _stand_flags()
    if stand_flag and not is_replay:
        return (
            f"QFL_REPLAY_STAND включён, а QFL_DATA_PROVIDER={settings.QFL_DATA_PROVIDER!r}: "
            f"стенд закрытого теста работает только с {ReplayProvider.code!r}."
        )
    if is_replay and not stand_flag:
        return (
            f"QFL_DATA_PROVIDER={ReplayProvider.code!r} без QFL_REPLAY_STAND: проигрыватель "
            "туров — только для стенда закрытого теста."
        )
    if is_replay:
        return None
    try:
        stand_base = ReplaySettings.objects.exists()
    except DatabaseError:
        # База до `migrate` или ещё не поднялась: решать здесь не о чем, а падать на этом —
        # значит не дать запустить сами миграции.
        return None
    if stand_base:
        return (
            f"База — стенд закрытого теста (есть настройки проигрывателя), а "
            f"QFL_DATA_PROVIDER={settings.QFL_DATA_PROVIDER!r}: задачи ingest перепишут туры "
            "повтора данными источника. Поднимите процесс с env стенда: на VPS — .env.prod, "
            "локально — QFL_DATA_PROVIDER=replay и QFL_REPLAY_STAND=1 в .env."
        )
    return None


def assert_stand_config() -> None:
    conflict = stand_config_conflict()
    if conflict is not None:
        raise ImproperlyConfigured(conflict)


def save_replay_settings(
    round_1_start: datetime | None, speed: Decimal | None, *, restart: bool = False
) -> ReplaySettings:
    """Записать старт тура 1 и множитель — через `save`, чтобы история множителя не разошлась.

    На `restart` старт тура 2 стирается: он назначен в прошлом прогоне, после его трансферов, и
    оставленный заведёт тур серии 2 сразу при раскладке — до того, как тестеры сыграли тур 1.
    """
    row = ReplaySettings.objects.first() or ReplaySettings()
    if round_1_start is not None:
        row.round_1_start = round_1_start
    if speed is not None:
        row.speed = speed
    if restart:
        row.round_2_start = None
    if row.round_1_start is None:
        raise ReplayStandError("Старт тура 1 не назначен: передайте --round-1-start.")
    # Дедлайн — за час до первого матча (§4.1). Старт ближе часа дал бы тур, закрытый в момент
    # раскладки: `round_deadline` его пропустил бы, и тестерам негде было бы собрать состав.
    if row.round_1_start - DEADLINE_LEAD <= timezone.now():
        raise ReplayStandError(
            f"Старт тура 1 ({timezone.localtime(row.round_1_start):%d.%m %H:%M}) ближе, чем за "
            f"{DEADLINE_LEAD.seconds // 60} минут: дедлайн уже прошёл бы. Назначьте старт позже."
        )
    # Без проверки здесь проигрыватель упал бы `ImproperlyConfigured` трейсбэком посреди раскладки.
    if row.round_2_start is not None and row.round_2_start <= row.round_1_start:
        raise ReplayStandError(
            f"Старт тура 1 ({timezone.localtime(row.round_1_start):%d.%m %H:%M}) не раньше "
            f"назначенного старта тура 2 ({timezone.localtime(row.round_2_start):%d.%m %H:%M}). "
            "Поправьте старт тура 2 в админке или разложите стенд заново с --restart."
        )
    row.save()
    return row


def replay_series(tournament_slug: str, season: int) -> FantasySeries | None:
    return FantasySeries.objects.filter(
        tournament__slug=tournament_slug, season=season, start_round=REPLAYED_ROUNDS[0]
    ).first()


def refuse_started_series(series: FantasySeries | None) -> None:
    """Не раскладывать заново серию, тест в которой уже идёт.

    Раскладка сбрасывает матчи туров 1–2, а замороженный тур стоит на них: очки тестеров
    пересчитались бы в ноль посреди теста. Начать заново можно, но только явно — `--restart`
    удаляет серию повтора целиком (команды, составы, очки, лиги).
    """
    if series is None:
        return
    started = series.rounds.exclude(status=FantasyRound.Status.UPCOMING).order_by("round").first()
    if started is not None:
        raise ReplayStandError(
            f"Тур {started.round} серии «{series.name_ru}» уже {started.get_status_display()}: "
            "тест идёт. Разложить стенд заново — с --restart (удаляет серию повтора: команды, "
            "составы, очки и лиги тестеров)."
        )


def ensure_replay_series(tournament: Tournament, season: int) -> FantasySeries:
    """Серия туров повтора, идущая (`active`). Идемпотентно."""
    first, last = REPLAYED_ROUNDS[0], REPLAYED_ROUNDS[-1]
    series, _ = FantasySeries.objects.get_or_create(
        tournament=tournament,
        season=season,
        start_round=first,
        defaults={
            **REPLAY_SERIES_NAMES,
            "end_round": last,
            "budget": REPLAY_SERIES_BUDGET,
            "status": FantasySeries.Status.ACTIVE,
        },
    )
    if series.end_round != last or series.status != FantasySeries.Status.ACTIVE:
        raise ReplayStandError(
            f"Серия «{series.name_ru}» с тура {first} уже есть, но не та: туры "
            f"{series.start_round}–{series.end_round}, статус {series.get_status_display()}. "
            f"Нужна идущая серия туров {first}–{last} — поправьте её в админке или "
            "разложите стенд с --restart."
        )
    return series


def other_active_series(series: FantasySeries) -> list[FantasySeries]:
    """Другие идущие серии: приложение их не покажет (`current_series` выберет повтор),
    но их туры по-прежнему замораживаются и пересчитываются задачами."""
    return list(
        FantasySeries.objects.filter(status=FantasySeries.Status.ACTIVE).exclude(pk=series.pk)
    )


def reset_replayed_rounds(tournament: Tournament, season: int) -> int:
    """Вернуть туры 1–2 в «ещё не сыграны»: без счёта, событий, заявок и времени.

    Пишется прямо в модели, а не через ingest: `mappers._apply_updates` намеренно не затирает
    известное пустотой, и проигрыватель, отдав матч без счёта, счёт в базе не стёр бы.

    Журнал пушей по этим матчам чистится тоже. Ключи старта, финала, составов и голов несут
    номер матча (`matches/notifications.py`), и после сухого прогона повторная раскладка
    иначе прошла бы молча: тестеры не получили бы ни одного пуша о матче.
    """
    matches = Match.objects.filter(tournament=tournament, season=season, round__in=REPLAYED_ROUNDS)
    ids = list(matches.values_list("pk", flat=True))
    MatchEvent.objects.filter(match_id__in=ids).delete()
    Lineup.objects.filter(match_id__in=ids).delete()
    sent = Q(pk__in=[])
    for pk in ids:
        sent |= Q(dedup_key__endswith=f":match:{pk}") | Q(dedup_key__contains=f":match:{pk}:")
    PushDelivery.objects.filter(sent).delete()
    matches.update(
        status=Match.Status.SCHEDULED,
        kickoff_at=None,
        minute=None,
        half=None,
        live_phase="",
        home_score=None,
        away_score=None,
        home_penalty_score=None,
        away_penalty_score=None,
        attendance=None,
        referee="",
        protocol_url="",
        home_formation="",
        away_formation="",
        home_coach="",
        away_coach="",
        home_kit_color="",
        away_kit_color="",
        updated_at=timezone.now(),
    )
    return len(ids)


def lay_out_season(tournament: Tournament, season: int) -> tuple[int, int]:
    """Сезон глазами проигрывателя: время матчей, таблица и статистика игроков на сейчас."""
    provider = ReplayProvider()
    loaded = load_matches(provider, tournament.slug, season)
    upsert_standings(
        provider.get_standings(tournament.slug, season),
        tournament.slug,
        season,
        provider.source_key,
    )
    # Статистика игроков считается из событий — после сброса она обязана обнулиться, иначе
    # карточка игрока показывала бы голы тура, который ещё не начался.
    rebuild_player_season_stats(tournament.pk, season)
    return loaded


@dataclass(frozen=True, slots=True)
class Round2Schedule:
    series: FantasySeries
    plan: RoundPlan


def schedule_round_2() -> list[Round2Schedule]:
    """Назначенный в админке старт тура 2 — в календарь и в туры серии.

    Без этого тур серии 2 не появился бы сам: `lock_due_rounds` двигает дедлайны только у
    существующих туров, а `sync_matches` время матчей обновит, но тура серии не заведёт.
    Грузится только тур 2: тур 1 к этому моменту доигран, и запись его состояния мимо задач
    ingest съела бы переход «матч завершён», который виден только одному проходу.
    """
    refusal = replay_stand_refusal()
    if refusal is not None:
        raise ReplayStandError(refusal)
    second = REPLAYED_ROUNDS[-1]
    season = settings.QFL_INGEST_SEASON
    load_matches(ReplayProvider(), PREMIER_LEAGUE_SLUG, season, second)
    series_list = FantasySeries.objects.filter(
        status=FantasySeries.Status.ACTIVE,
        tournament__slug=PREMIER_LEAGUE_SLUG,
        season=season,
        start_round__lte=second,
        end_round__gte=second,
    )
    return [
        Round2Schedule(series=series, plan=plan)
        for series in series_list
        for plan in setup_series_rounds(series).plans
        if plan.round == second
    ]


def apply_schedule(*, fast: bool) -> list[tuple[str, int, str]]:
    """Перевести расписание задач в ускоренное или вернуть штатное. Идемпотентно.

    Штатные интервалы берутся из `SCHEDULE` самих команд расписания, а не копией здесь:
    правка частоты в команде иначе не доехала бы до возврата, и «вернуть штатное» вернуло бы
    устаревшее.
    """
    applied = []
    for name, task, every, period in (*INGEST_SCHEDULE, *FANTASY_SCHEDULE):
        if fast and task in FAST_INTERVALS:
            every, period = FAST_INTERVALS[task]
        interval, _ = IntervalSchedule.objects.get_or_create(every=every, period=period)
        PeriodicTask.objects.update_or_create(
            name=name,
            defaults={"task": task, "interval": interval, "crontab": None, "enabled": True},
        )
        applied.append((name, every, period))
    return applied
