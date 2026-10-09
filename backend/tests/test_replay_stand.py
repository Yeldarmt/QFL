"""Этап 2 QFL-closed-test: стенд повтора туров 1–2 и ускоренное расписание.

Раскладка переписывает сыгранные туры и время матчей — ошибка здесь видна тестерам сразу
(тур, закрытый в момент раскладки; голы до начала матча; тур 2 без серии) или, хуже, в бою.
Поэтому гард проверяется вместе с тем, что база после отказа не тронута.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from celery.signals import beat_init, worker_init
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, override_settings
from django.utils import timezone
from django_celery_beat.models import PeriodicTask
from pytest_django.fixtures import SettingsWrapper

from apps.devices.models import Device, PushDelivery
from apps.fantasy.management.commands.setup_fantasy_schedule import (
    SCHEDULE as FANTASY_SCHEDULE,
)
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasySeries,
    FantasySquad,
    PlayerPrice,
)
from apps.fantasy.schedule import DEADLINE_LEAD
from apps.ingest.management.commands.setup_ingest_schedule import SCHEDULE as INGEST_SCHEDULE
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.models import ReplaySettings
from apps.providers.replay_stand import FAST_INTERVALS, assert_stand_config, stand_config_conflict
from apps.standings.models import Standing
from config.celery import refuse_conflicting_stand_config

pytestmark = pytest.mark.django_db

GAP = timedelta(minutes=10)


@pytest.fixture(autouse=True)
def replay_stand(settings: SettingsWrapper) -> None:
    """Стенд как на VPS: боевые настройки (`DEBUG` выключен), проигрыватель и флаг стенда."""
    settings.DEBUG = False
    settings.QFL_DATA_PROVIDER = "replay"
    settings.QFL_REPLAY_STAND = True


def start_in(hours: float) -> Any:
    return (timezone.now() + timedelta(hours=hours)).replace(microsecond=0)


def lay_out(start: Any, **options: Any) -> None:
    call_command("setup_replay_stand", round_1_start=start, speed=Decimal("6"), **options)


def series() -> FantasySeries:
    return FantasySeries.objects.get(start_round=1)


def replayed(round_number: int) -> list[Match]:
    return list(Match.objects.filter(round=round_number).order_by("kickoff_at", "pk"))


def kickoffs_of(round_number: int) -> list[datetime]:
    """Различные времена начала матчей тура — слоты повтора."""
    return sorted({match.kickoff_at for match in replayed(round_number) if match.kickoff_at})


def snapshot() -> dict[str, Any]:
    return {
        "matches": Match.objects.count(),
        "events": MatchEvent.objects.count(),
        "lineups": Lineup.objects.count(),
        "statuses": sorted(Match.objects.values_list("round", "status", "kickoff_at")),
        "rounds": sorted(FantasyRound.objects.values_list("series_id", "round", "deadline_at")),
        "squads": FantasySquad.objects.count(),
        "prices": sorted(PlayerPrice.objects.values_list("player_id", "price")),
        "series": FantasySeries.objects.count(),
    }


def test_layout_resets_rounds_and_opens_round_1_only() -> None:
    """AC-2.1: туры 1–2 не сыграны, тур 1 по слотам от старта, тур 2 без времени и без тура
    серии, соперники с составами на тур 1 и без очков."""
    start = start_in(3)
    lay_out(start)

    for number in (1, 2):
        matches = replayed(number)
        assert len(matches) == 8
        assert {match.status for match in matches} == {Match.Status.SCHEDULED}
        assert all(match.home_score is None and match.away_score is None for match in matches)
    assert not MatchEvent.objects.filter(match__round__in=(1, 2)).exists()
    assert not Lineup.objects.filter(match__round__in=(1, 2)).exists()

    assert all(match.kickoff_at for match in replayed(1))
    kickoffs = kickoffs_of(1)
    assert kickoffs[0] == start
    assert all((kickoff - start) % GAP == timedelta(0) for kickoff in kickoffs)
    assert {match.kickoff_at for match in replayed(2)} == {None}

    rounds = list(series().rounds.order_by("round"))
    assert [(item.round, item.status) for item in rounds] == [(1, FantasyRound.Status.UPCOMING)]
    assert rounds[0].deadline_at == start - DEADLINE_LEAD
    assert rounds[0].matches.count() == 8

    squads = FantasySquad.objects.filter(round=rounds[0])
    assert squads.exists()
    assert squads.count() % 15 == 0
    assert not FantasyPointsEntry.objects.exists()


def test_prices_come_from_rounds_1_2_before_reset() -> None:
    """Решение kickoff: цены из сыгранных туров 1–2, а не пол линии у всех."""
    lay_out(start_in(3))

    prices = PlayerPrice.objects.filter(series=series())
    by_position = {
        position: set(prices.filter(position=position).values_list("price", flat=True))
        for position in prices.values_list("position", flat=True).distinct()
    }
    assert all(len(values) > 1 for values in by_position.values())


def test_standings_and_player_stats_are_zero_after_layout() -> None:
    """Таблица и статистика — по сыгранному повтором, то есть пустые до тура 1."""
    lay_out(start_in(3))

    rows = Standing.objects.all()
    assert rows.count() == 16
    assert set(rows.values_list("played", "points")) == {(0, 0)}


def test_second_run_gives_the_same_stand() -> None:
    """AC-2.2: повторный запуск без дублей и с тем же результатом."""
    start = start_in(3)
    lay_out(start)
    first = snapshot()

    lay_out(start)

    assert snapshot() == first


def test_second_run_with_new_start_moves_round_1_and_its_deadline() -> None:
    lay_out(start_in(3))
    later = start_in(5)

    lay_out(later)

    assert kickoffs_of(1)[0] == later
    assert series().rounds.get(round=1).deadline_at == later - DEADLINE_LEAD


@pytest.mark.parametrize(
    ("provider", "flag"), [("mock", True), ("replay", False), ("scraper", True)]
)
def test_command_refuses_outside_replay_stand(
    settings: SettingsWrapper, provider: str, flag: bool
) -> None:
    """AC-2.3: без проигрывателя или без флага стенда — отказ, база не тронута."""
    settings.QFL_DATA_PROVIDER = provider
    settings.QFL_REPLAY_STAND = flag

    with pytest.raises(CommandError, match="не стенд закрытого теста"):
        lay_out(start_in(3))

    assert not Match.objects.exists()
    assert not ReplaySettings.objects.exists()


def test_refusal_leaves_a_played_season_untouched(settings: SettingsWrapper) -> None:
    """AC-2.3: боевая база не может получить сдвиг — сыгранные туры остаются сыгранными."""
    settings.QFL_DATA_PROVIDER = "mock"
    call_command("seed_mock")
    before = snapshot()

    with pytest.raises(CommandError):
        lay_out(start_in(3))

    assert snapshot() == before
    assert Match.objects.filter(round=1, status=Match.Status.FINISHED).count() == 8


def test_start_closer_than_deadline_lead_is_refused() -> None:
    with pytest.raises(CommandError, match="дедлайн уже прошёл"):
        lay_out(start_in(0.5))

    assert not Match.objects.exists()


def test_started_series_is_not_laid_out_again_without_restart() -> None:
    """Тур 1 заморожен — тест идёт: раскладка без --restart обнулила бы очки тестеров."""
    start = start_in(3)
    lay_out(start)
    FantasyRound.objects.filter(round=1).update(status=FantasyRound.Status.LIVE)

    with pytest.raises(CommandError, match="--restart"):
        lay_out(start)

    lay_out(start, restart=True)

    assert series().rounds.get(round=1).status == FantasyRound.Status.UPCOMING


def test_relayout_clears_match_push_journal_so_pushes_go_again() -> None:
    """После сухого прогона пуши о матчах тура 1 не должны глушиться журналом."""
    lay_out(start_in(3))
    match = replayed(1)[0]
    device = Device.objects.create(push_token="t", platform=Device.Platform.ANDROID)
    for key in (f"match_started:match:{match.pk}", f"goal:match:{match.pk}:score:1-0"):
        PushDelivery.objects.create(
            device=device, category="match_start_end", event="e", dedup_key=key, status="sent"
        )
    unrelated = PushDelivery.objects.create(
        device=device, category="match_start_end", event="e", dedup_key=f"lineups:match:{match.pk}0"
    )

    lay_out(start_in(3))

    assert list(PushDelivery.objects.all()) == [unrelated]


def test_fast_schedule_and_back() -> None:
    """AC-2.4: ускоренные интервалы — из решения этапа, возврат — к `SCHEDULE` команд."""
    call_command("setup_ingest_schedule")
    call_command("setup_fantasy_schedule")
    normal = {
        task: (every, period) for _, task, every, period in (*INGEST_SCHEDULE, *FANTASY_SCHEDULE)
    }

    call_command("setup_replay_schedule", fast=True)

    stored = {
        task.task: (task.interval.every, task.interval.period)
        for task in PeriodicTask.objects.select_related("interval")
    }
    assert stored == {**normal, **FAST_INTERVALS}
    assert stored["ingest.sync_live_matches"] == (10, "seconds")
    assert stored["fantasy.lock_fantasy_round"] == (1, "minutes")
    assert stored["fantasy.send_deadline_reminders"] == (1, "hours")
    assert stored["ingest.rebuild_player_stats"] == (5, "minutes")

    call_command("setup_replay_schedule", normal=True)

    restored = {
        task.task: (task.interval.every, task.interval.period)
        for task in PeriodicTask.objects.select_related("interval")
    }
    assert restored == normal
    assert PeriodicTask.objects.count() == len(normal)


def test_fast_schedule_is_refused_outside_stand(settings: SettingsWrapper) -> None:
    settings.QFL_REPLAY_STAND = False

    with pytest.raises(CommandError, match="не стенд закрытого теста"):
        call_command("setup_replay_schedule", fast=True)

    call_command("setup_replay_schedule", normal=True)


@pytest.fixture
def admin_client() -> Client:
    staff = get_user_model().objects.create_user(
        username="operator", password="x", is_staff=True, is_superuser=True
    )
    client = Client()
    client.force_login(staff)
    return client


def save_round_2_start(client: Client, round_2: Any) -> Any:
    row = ReplaySettings.objects.get()
    first = timezone.localtime(row.round_1_start)
    second = timezone.localtime(round_2)
    return client.post(
        f"/admin/providers/replaysettings/{row.pk}/change/",
        {
            "round_1_start_0": f"{first:%Y-%m-%d}",
            "round_1_start_1": f"{first:%H:%M:%S}",
            "round_2_start_0": f"{second:%Y-%m-%d}",
            "round_2_start_1": f"{second:%H:%M:%S}",
            "speed": str(row.speed),
            "slot_gap_minutes": str(row.slot_gap_minutes),
        },
        follow=True,
    )


def test_round_2_start_saved_in_admin_opens_round_2_of_series(admin_client: Client) -> None:
    """AC-2.6: старт тура 2 из админки — время матчей и тур серии 2 без shell."""
    lay_out(start_in(3))
    round_2 = start_in(30)

    response = save_round_2_start(admin_client, round_2)

    assert response.status_code == 200
    assert "тур 2: дедлайн" in response.content.decode()
    kickoffs = kickoffs_of(2)
    assert kickoffs[0] == round_2
    assert all((kickoff - round_2) % GAP == timedelta(0) for kickoff in kickoffs)
    second = series().rounds.get(round=2)
    assert second.deadline_at == round_2 - DEADLINE_LEAD
    assert second.matches.count() == 8


def test_saving_again_without_new_start_changes_nothing(admin_client: Client) -> None:
    """AC-2.6: повторное сохранение без смены старта ничего не меняет."""
    lay_out(start_in(3))
    round_2 = start_in(30)
    save_round_2_start(admin_client, round_2)
    before = snapshot()
    touched = series().rounds.get(round=2).updated_at

    response = save_round_2_start(admin_client, round_2)

    assert "тур 2: дедлайн" not in response.content.decode()
    assert snapshot() == before
    assert series().rounds.get(round=2).updated_at == touched


def test_round_2_start_outside_stand_only_saves_settings(
    admin_client: Client, settings: SettingsWrapper
) -> None:
    lay_out(start_in(3))
    settings.QFL_REPLAY_STAND = False

    response = save_round_2_start(admin_client, start_in(30))

    assert "Тур серии 2 не заведён" in response.content.decode()
    assert ReplaySettings.objects.get().round_2_start is not None
    assert not series().rounds.filter(round=2).exists()


def test_restart_forgets_round_2_start_of_the_dry_run(admin_client: Client) -> None:
    """Сухой прогон с назначенным туром 2, затем --restart: тур 2 снова без времени и без тура
    серии — иначе он открылся бы до того, как тестеры сыграли тур 1 (AC-2.1)."""
    lay_out(start_in(3))
    save_round_2_start(admin_client, start_in(30))

    lay_out(start_in(40), restart=True)

    assert ReplaySettings.objects.get().round_2_start is None
    assert {match.kickoff_at for match in replayed(2)} == {None}
    assert list(series().rounds.values_list("round", flat=True)) == [1]


def test_round_1_moved_past_assigned_round_2_is_a_clear_refusal(admin_client: Client) -> None:
    lay_out(start_in(3))
    save_round_2_start(admin_client, start_in(30))

    with pytest.raises(CommandError, match="не раньше назначенного старта тура 2"):
        lay_out(start_in(40))


@pytest.mark.parametrize(
    ("provider", "stand_flag"), [("mock", True), ("replay", False)], ids=["flag", "provider"]
)
def test_half_of_stand_config_refuses_to_start(
    settings: SettingsWrapper, provider: str, stand_flag: bool
) -> None:
    """AC-6.5: один флаг стенда без другого — опечатка, процесс не стартует."""
    settings.QFL_DATA_PROVIDER = provider
    settings.QFL_REPLAY_STAND = stand_flag

    with pytest.raises(ImproperlyConfigured):
        assert_stand_config()


def test_stand_base_with_source_provider_refuses_to_start(settings: SettingsWrapper) -> None:
    """AC-6.5: рестарт с `mock` из `.env` на базе стенда переписал туры повтора (AC-2.5)."""
    lay_out(start_in(3))
    settings.QFL_DATA_PROVIDER = "mock"
    settings.QFL_REPLAY_STAND = False

    with pytest.raises(ImproperlyConfigured, match="стенд закрытого теста"):
        assert_stand_config()


def test_consistent_configs_start() -> None:
    """Стенд со своим env и обычная база с источником — оба стартуют."""
    lay_out(start_in(3))
    assert stand_config_conflict() is None

    ReplaySettings.objects.all().delete()
    with override_settings(QFL_DATA_PROVIDER="mock", QFL_REPLAY_STAND=False):
        assert stand_config_conflict() is None


def test_worker_and_beat_exit_on_conflicting_config(settings: SettingsWrapper) -> None:
    """AC-6.5: celery гасит исключения обработчиков сигналов — выход обязан быть `SystemExit`.

    Обработчик зовётся напрямую, а не через `worker_init.send`: первым на сигнал отвечает
    фикстура Django из celery и закрывает соединения, а внутри тестовой транзакции следующий
    запрос падает. В живом воркере транзакции нет, и Django просто переподключается.
    """
    lay_out(start_in(3))
    settings.QFL_DATA_PROVIDER = "mock"
    settings.QFL_REPLAY_STAND = False

    for signal in (worker_init, beat_init):
        assert any(ref() is refuse_conflicting_stand_config for _, ref in signal.receivers)
    with pytest.raises(SystemExit):
        refuse_conflicting_stand_config()
