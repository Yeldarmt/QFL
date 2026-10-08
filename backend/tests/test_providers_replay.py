"""Этап 1 QFL-closed-test: проигрыватель туров (`QFL_DATA_PROVIDER=replay`).

Проигрыватель отдаёт протоколы туров 1–2 в состоянии на виртуальную минуту. Ошибка здесь
не видна глазами до живого теста: матч, ушедший в `finished` раньше времени, или гол, показанный
дважды, превратились бы в расхождение очков у тестеров. Поэтому каждое состояние матча
сверяется с протоколом фикстуры, а полный прогон тура — с загрузкой финального протокола.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import override_settings

from apps.ingest.mappers import apply_match_details
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.base import PREMIER_LEAGUE_SLUG, ProviderPageMissingError
from apps.providers.capabilities import MOCK_CAPABILITIES
from apps.providers.dto import MatchDetailsDTO
from apps.providers.factory import get_provider, get_provider_class
from apps.providers.fixtures.loader import load_fixtures, standings_from_matches
from apps.providers.mock import MockProvider
from apps.providers.models import ReplaySettings
from apps.providers.replay import (
    FIRST_HALF_MINUTES,
    HALFTIME_BREAK_MINUTES,
    LINEUP_LEAD_MINUTES,
    ReplayConfig,
    ReplayProvider,
    SpeedChange,
    load_replay_config,
)

SEASON = 2026
ROUND_1 = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)
ROUND_2 = datetime(2026, 10, 12, 12, 0, tzinfo=UTC)
GAP = timedelta(minutes=10)


def config(
    speed: float = 1.0,
    round_2: datetime | None = ROUND_2,
    history: tuple[SpeedChange, ...] | None = None,
) -> ReplayConfig:
    return ReplayConfig(
        round_starts={1: ROUND_1, 2: round_2},
        slot_gap=GAP,
        speed_history=history or (SpeedChange(since=ROUND_1 - timedelta(days=1), speed=speed),),
    )


def provider_at(now: datetime, replay_config: ReplayConfig | None = None) -> ReplayProvider:
    return ReplayProvider(config=replay_config or config(), now=lambda: now)


def fixture_details(external_id: str) -> MatchDetailsDTO:
    return load_fixtures().details[external_id]


def replayed_ids() -> list[str]:
    return sorted(load_fixtures().details)


def kickoff_of(external_id: str) -> datetime:
    kickoff = provider_at(ROUND_1).get_match_details(external_id).match.kickoff_at
    assert kickoff is not None
    return kickoff


def score_from(details: MatchDetailsDTO) -> tuple[int, int]:
    home = away = 0
    for event in details.events:
        is_home = event.team_external_id == details.match.home_team_external_id
        if event.event_type in {"goal", "penalty_goal"}:
            home, away = (home + 1, away) if is_home else (home, away + 1)
        elif event.event_type == "own_goal":
            home, away = (home, away + 1) if is_home else (home + 1, away)
    return home, away


# --- AC-1.1: до начала ---------------------------------------------------------------------


def test_before_kickoff_match_is_scheduled_without_score_and_events() -> None:
    for external_id in replayed_ids():
        before = kickoff_of(external_id) - timedelta(minutes=1)
        details = provider_at(before).get_match_details(external_id)

        assert details.match.status == "scheduled"
        assert details.match.home_score is None and details.match.away_score is None
        assert details.match.minute is None
        assert details.events == ()

    listed = provider_at(ROUND_1 - timedelta(hours=2)).get_matches(PREMIER_LEAGUE_SLUG, SEASON, 1)
    assert {match.status for match in listed} == {"scheduled"}
    assert all(match.home_score is None for match in listed)


def test_lineups_appear_only_within_lead_window_before_kickoff() -> None:
    external_id = replayed_ids()[0]
    kickoff = kickoff_of(external_id)
    lead = timedelta(minutes=LINEUP_LEAD_MINUTES)

    early = provider_at(kickoff - lead - timedelta(seconds=1)).get_match_details(external_id)
    in_window = provider_at(kickoff - lead).get_match_details(external_id)

    assert early.lineups == ()
    assert (early.home_formation, early.away_formation, early.home_kit_color) == ("", "", "")
    assert in_window.lineups == fixture_details(external_id).lineups
    assert in_window.match.status == "scheduled"
    assert in_window.home_formation == fixture_details(external_id).home_formation


# --- AC-1.2: идущий матч -------------------------------------------------------------------


@pytest.mark.parametrize("external_id", replayed_ids())
def test_live_minute_shows_exactly_events_up_to_it_and_their_score(external_id: str) -> None:
    """Каждая минута каждого тайма каждого матча: события ровно до неё, счёт из них."""
    original = fixture_details(external_id)
    kickoff = kickoff_of(external_id)
    first_half_end = max(FIRST_HALF_MINUTES, *(e.minute for e in original.events if e.half == 1), 0)
    full_time = max(90, *(e.minute for e in original.events if e.half == 2), 0)

    checkpoints = [(1, minute, minute - 1) for minute in range(1, first_half_end + 1)] + [
        (2, minute, first_half_end + HALFTIME_BREAK_MINUTES + minute - FIRST_HALF_MINUTES - 1)
        for minute in range(FIRST_HALF_MINUTES + 1, full_time + 1)
    ]
    for half, minute, elapsed in checkpoints:
        # Середина виртуальной минуты: граница минуты — не предмет этого теста.
        now = kickoff + timedelta(minutes=elapsed + 0.5)
        details = provider_at(now).get_match_details(external_id)

        assert details.match.status == "live", (half, minute)
        assert (details.match.half, details.match.minute) == (half, minute)
        expected = tuple(e for e in original.events if (e.half, e.minute) <= (half, minute))
        assert details.events == expected, (half, minute)
        assert (details.match.home_score, details.match.away_score) == score_from(details)


def test_own_goal_counts_for_the_opponent() -> None:
    """Матч 890 (1:1): автогол гостей — единственный гол хозяев."""
    finished = provider_at(ROUND_1 + timedelta(days=1)).get_match_details("890")
    own_goals = [e for e in finished.events if e.event_type == "own_goal"]

    assert [e.team_external_id for e in own_goals] == [finished.match.away_team_external_id]
    assert (finished.match.home_score, finished.match.away_score) == (1, 1)


# --- AC-1.3: перерыв и финал ---------------------------------------------------------------


def test_halftime_lasts_break_after_first_half_and_shows_first_half_events() -> None:
    external_id = "885"  # последнее событие 1-го тайма — на 49′, добавленное время
    original = fixture_details(external_id)
    kickoff = kickoff_of(external_id)
    first_half_end = max(e.minute for e in original.events if e.half == 1)
    assert first_half_end > FIRST_HALF_MINUTES

    last_live = provider_at(kickoff + timedelta(minutes=first_half_end - 0.5))
    assert last_live.get_match_details(external_id).match.status == "live"

    for offset in (0, HALFTIME_BREAK_MINUTES - 0.5):
        now = kickoff + timedelta(minutes=first_half_end + offset)
        details = provider_at(now).get_match_details(external_id)
        assert details.match.status == "halftime"
        assert details.match.live_phase == "halftime"
        assert details.events == tuple(e for e in original.events if e.half == 1)

    after = kickoff + timedelta(minutes=first_half_end + HALFTIME_BREAK_MINUTES)
    second_half = provider_at(after).get_match_details(external_id).match
    assert (second_half.status, second_half.half, second_half.minute) == ("live", 2, 46)
    assert second_half.live_phase == "second_half"


def test_every_replayed_match_finishes_with_fixture_score() -> None:
    """Все 16 матчей: после финального свистка счёт = счёту фикстуры, события — все."""
    after_everything = ROUND_2 + timedelta(days=1)
    provider = provider_at(after_everything)
    fixture_matches = {m.external_id: m for m in load_fixtures().matches}

    assert len(replayed_ids()) == 16
    for external_id in replayed_ids():
        details = provider.get_match_details(external_id)
        expected = fixture_matches[external_id]
        assert details.match.status == "finished"
        assert (details.match.home_score, details.match.away_score) == (
            expected.home_score,
            expected.away_score,
        )
        assert details.events == fixture_details(external_id).events
        full_time = max(90, *(e.minute for e in details.events if e.half == 2))
        # Финал несёт последнюю сыгранную минуту, а не пустоту: ingest не затирает известное
        # пустым, и пустая минута оставила бы в базе предпоследний тик.
        assert (details.match.half, details.match.minute) == (2, full_time)
        assert details.match.live_phase == "full_time"


def test_match_finishes_only_after_last_stoppage_time_event() -> None:
    external_id = "897"  # последнее событие — на 99′
    kickoff = kickoff_of(external_id)
    original = fixture_details(external_id)
    full_time = max(e.minute for e in original.events if e.half == 2)
    second_half_start = FIRST_HALF_MINUTES + HALFTIME_BREAK_MINUTES
    end = second_half_start + full_time - FIRST_HALF_MINUTES

    last_minute = provider_at(kickoff + timedelta(minutes=end - 0.5)).get_match_details(external_id)
    finished = provider_at(kickoff + timedelta(minutes=end)).get_match_details(external_id)

    assert (last_minute.match.status, last_minute.match.minute) == ("live", full_time)
    assert last_minute.events == original.events
    assert finished.match.status == "finished"


# --- AC-1.4: смена множителя ---------------------------------------------------------------


def test_speed_change_keeps_virtual_minute_continuous_and_events_shown() -> None:
    external_id = "884"
    start = config(speed=1.0)
    kickoff = kickoff_of(external_id)
    changed_at = kickoff + timedelta(minutes=30)
    faster = config(
        history=(
            *start.speed_history,
            SpeedChange(since=changed_at, speed=6.0),
        )
    )

    before = provider_at(changed_at, start).get_match_details(external_id)
    after = provider_at(changed_at, faster).get_match_details(external_id)
    assert after.match.minute == before.match.minute == 31
    assert after.events == before.events

    # Минута реального времени после смены — шесть виртуальных.
    later = provider_at(changed_at + timedelta(minutes=1), faster).get_match_details(external_id)
    assert later.match.minute == 37
    assert set(before.events) <= set(later.events)


def test_virtual_clock_integrates_speed_history() -> None:
    t0 = ROUND_1
    clock = config(
        history=(
            SpeedChange(since=t0 - timedelta(days=1), speed=1.0),
            SpeedChange(since=t0 + timedelta(minutes=10), speed=6.0),
            SpeedChange(since=t0 + timedelta(minutes=20), speed=2.0),
        )
    )

    assert clock.virtual_minutes(t0, t0 + timedelta(minutes=30)) == pytest.approx(10 + 60 + 20)
    assert clock.virtual_minutes(t0 + timedelta(minutes=30), t0) == pytest.approx(-90)


@pytest.mark.django_db
def test_saving_new_speed_appends_history_and_same_speed_does_not() -> None:
    row = ReplaySettings.objects.create(round_1_start=ROUND_1, speed=Decimal("1"))
    row.slot_gap_minutes = 5
    row.save()
    assert [item["speed"] for item in row.speed_history] == ["1"]

    row.speed = Decimal("6.00")
    row.save()
    row.refresh_from_db()
    assert [Decimal(item["speed"]) for item in row.speed_history] == [Decimal("1"), Decimal("6")]
    assert load_replay_config().speed_history[-1].speed == 6.0


# --- AC-1.5: прогон тура через ingest ------------------------------------------------------


def snapshot(external_ids: list[str]) -> dict[str, object]:
    matches = {m.external_id("mock"): m for m in Match.objects.all()}
    result: dict[str, object] = {}
    for external_id in external_ids:
        match = matches[external_id]
        result[external_id] = {
            "status": match.status,
            "score": (match.home_score, match.away_score),
            "events": sorted(
                MatchEvent.objects.filter(match=match).values_list(
                    "event_type",
                    "minute",
                    "half",
                    "player_id",
                    "assist_player_id",
                    "related_player_id",
                    "team_id",
                )
            ),
            "lineups": sorted(
                Lineup.objects.filter(match=match).values_list("player_id", "is_starter")
            ),
        }
    return result


@pytest.mark.django_db
def test_round_replayed_tick_by_tick_equals_loading_final_protocol() -> None:
    """Тур 1 по тикам через `apply_match_details` даёт ту же базу, что `seed_mock` разом."""
    call_command("seed_mock")
    round_1 = sorted(m.external_id for m in load_fixtures().matches if m.round == 1)
    final = snapshot(round_1)

    matches = {m.external_id("mock"): m for m in Match.objects.all()}
    for external_id in round_1:
        MatchEvent.objects.filter(match=matches[external_id]).delete()
        Lineup.objects.filter(match=matches[external_id]).delete()
    Match.objects.filter(pk__in=[matches[i].pk for i in round_1]).update(
        status=Match.Status.SCHEDULED, home_score=None, away_score=None
    )

    replay = config(speed=1.0)
    last_kickoff = max(kickoff_of(i) for i in round_1)
    now = ROUND_1 - timedelta(minutes=LINEUP_LEAD_MINUTES + 5)
    statuses_seen: set[str] = set()
    while now <= last_kickoff + timedelta(minutes=200):
        provider = provider_at(now, replay)
        for external_id in round_1:
            details = provider.get_live_match_details(external_id)
            statuses_seen.add(details.match.status)
            apply_match_details(details, provider.source_key)
            # Ingest не затирает известное пустотой — фаза, минута и тайм в базе обязаны
            # совпасть с отданными на каждом тике, иначе после перерыва там застрял бы `halftime`.
            stored = Match.objects.get(pk=matches[external_id].pk)
            assert (stored.status, stored.minute, stored.half, stored.live_phase) == (
                details.match.status,
                details.match.minute,
                details.match.half,
                details.match.live_phase,
            ), (external_id, now)
        now += timedelta(minutes=7)

    assert statuses_seen == {"scheduled", "live", "halftime", "finished"}
    assert snapshot(round_1) == final


# --- AC-1.6: конфигурация ------------------------------------------------------------------


@pytest.mark.django_db
@override_settings(QFL_DATA_PROVIDER="replay")
def test_replay_without_settings_fails_loudly() -> None:
    assert get_provider_class() is ReplayProvider
    with pytest.raises(ImproperlyConfigured, match="не заведены"):
        get_provider()


@pytest.mark.django_db
@override_settings(QFL_DATA_PROVIDER="replay")
def test_replay_without_round_1_start_fails_loudly() -> None:
    ReplaySettings.objects.create(round_1_start=None)
    with pytest.raises(ImproperlyConfigured, match="старт тура 1"):
        get_provider()


@pytest.mark.django_db
@override_settings(QFL_DATA_PROVIDER="replay")
def test_speed_changed_past_history_fails_loudly() -> None:
    ReplaySettings.objects.create(round_1_start=ROUND_1)
    ReplaySettings.objects.update(speed=Decimal("3"))
    with pytest.raises(ImproperlyConfigured, match="история множителя"):
        get_provider()


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"speed_history": (SpeedChange(since=ROUND_1, speed=0.0),)}, "больше нуля"),
        ({"slot_gap": timedelta(minutes=-1)}, "шаг"),
        ({"round_starts": {1: ROUND_1, 2: ROUND_1}}, "тура 2"),
    ],
)
def test_invalid_config_fails_loudly(kwargs: dict[str, object], message: str) -> None:
    base: dict[str, object] = {
        "round_starts": {1: ROUND_1, 2: ROUND_2},
        "slot_gap": GAP,
        "speed_history": (SpeedChange(since=ROUND_1, speed=1.0),),
    }
    with pytest.raises(ImproperlyConfigured, match=message):
        ReplayConfig(**{**base, **kwargs})  # type: ignore[arg-type]


@pytest.mark.django_db
@override_settings(QFL_DATA_PROVIDER="replay")
def test_provider_reads_settings_from_database() -> None:
    ReplaySettings.objects.create(round_1_start=ROUND_1, slot_gap_minutes=0)
    provider = get_provider()

    kickoffs = {m.kickoff_at for m in provider.get_matches(PREMIER_LEAGUE_SLUG, SEASON, 1)}
    assert kickoffs == {ROUND_1}


def test_round_2_without_start_stays_scheduled_and_tentative() -> None:
    far_future = ROUND_1 + timedelta(days=365)
    provider = provider_at(far_future, config(round_2=None))

    round_2 = provider.get_matches(PREMIER_LEAGUE_SLUG, SEASON, 2)
    assert {m.status for m in round_2} == {"scheduled"}
    assert all(m.kickoff_at is None and m.is_schedule_tentative for m in round_2)
    details = provider.get_match_details(round_2[0].external_id)
    assert details.events == () and details.lineups == ()
    assert {m.status for m in provider.get_matches(PREMIER_LEAGUE_SLUG, SEASON, 1)} == {"finished"}


# --- AC-1.7: раскладка по слотам -----------------------------------------------------------


@pytest.mark.parametrize(("round_number", "start"), [(1, ROUND_1), (2, ROUND_2)])
def test_round_kickoffs_follow_original_order_in_slots(round_number: int, start: datetime) -> None:
    originals = {
        m.external_id: m.kickoff_at for m in load_fixtures().matches if m.round == round_number
    }
    distinct = sorted({kickoff for kickoff in originals.values() if kickoff is not None})
    replayed = provider_at(ROUND_1).get_matches(PREMIER_LEAGUE_SLUG, SEASON, round_number)

    for match in replayed:
        slot = distinct.index(originals[match.external_id])  # type: ignore[arg-type]
        assert match.kickoff_at == start + slot * GAP, match.external_id
    # Матчи, начинавшиеся одновременно, и при повторе стартуют вместе.
    assert len({m.kickoff_at for m in replayed}) == len(distinct)


def test_later_rounds_shift_after_round_2_without_protocols() -> None:
    provider = provider_at(ROUND_1)
    all_matches = provider.get_matches(PREMIER_LEAGUE_SLUG, SEASON)
    later = [m for m in all_matches if m.round > 2]
    round_2_last = max(m.kickoff_at for m in all_matches if m.round == 2 and m.kickoff_at)

    assert later
    assert all(m.kickoff_at is not None and m.kickoff_at > round_2_last for m in later)
    assert {m.status for m in later} == {"scheduled"}
    with pytest.raises(ProviderPageMissingError):
        provider.get_match_details(later[0].external_id)


def test_replay_shares_mock_identifiers_and_capabilities() -> None:
    """Стенд, засеянный `seed_mock`, сопоставляется с повтором без переливки ключей."""
    assert ReplayProvider.source_key == MockProvider.source_key
    assert ReplayProvider.capabilities == MOCK_CAPABILITIES


def test_later_rounds_stay_a_day_after_round_2_even_with_large_slot_gap() -> None:
    """Шаг слота в сутки растягивает тур 2 дальше оригинального начала тура 23."""
    wide = ReplayConfig(
        round_starts={1: ROUND_1, 2: ROUND_2},
        slot_gap=timedelta(days=1),
        speed_history=(SpeedChange(since=ROUND_1, speed=1.0),),
    )
    all_matches = provider_at(ROUND_1, wide).get_matches(PREMIER_LEAGUE_SLUG, SEASON)
    round_2_last = max(m.kickoff_at for m in all_matches if m.round == 2 and m.kickoff_at)
    later = [m.kickoff_at for m in all_matches if m.round > 2]

    assert all(k is not None and k >= round_2_last + timedelta(days=1) for k in later)


def test_standings_before_round_1_are_zero() -> None:
    """AC-2.7: до начала тура 1 таблица нулевая, а не итог тура 2 из фикстуры."""
    rows = provider_at(ROUND_1 - timedelta(minutes=1)).get_standings(PREMIER_LEAGUE_SLUG, SEASON)

    assert len(rows) == 16
    assert {(row.played, row.points, row.goals_for) for row in rows} == {(0, 0, 0)}


def test_standings_ignore_matches_still_in_play() -> None:
    """Источник обновляет таблицу по финальному свистку — идущий матч в неё не входит."""
    rows = provider_at(ROUND_1 + timedelta(minutes=30)).get_standings(PREMIER_LEAGUE_SLUG, SEASON)

    assert {row.played for row in rows} == {0}


def test_standings_after_round_1_match_the_fixture_table_of_round_1() -> None:
    """AC-2.7: после тура 1 — таблица только по туру 1, тем же расчётом, что у фикстуры."""
    fixtures = load_fixtures()
    expected = standings_from_matches(
        fixtures.teams, [match for match in fixtures.matches if match.round == 1]
    )

    rows = provider_at(ROUND_1 + timedelta(days=1)).get_standings(PREMIER_LEAGUE_SLUG, SEASON)

    assert rows == expected
    assert {row.played for row in rows} == {1}
