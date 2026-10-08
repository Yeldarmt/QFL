"""Критерии приёмки этапа 4 недели 13: алерты на задержку очереди и аномалии данных фэнтези.

Очередь проверяется на чистой логике (`check_queue_lag`) — то, что заголовок и правда доезжает
от beat до воркера, проверяется живьём на настоящем воркере (user-review этапа), а не здесь:
eager-запуск Celery минует брокер, и тест доказал бы только сам себя.

Сверка данных фэнтези — на настоящем пересчёте движка: «расхождений нет» имеет смысл, только
если с другой стороны стоит движок, а не подогнанные под проверку строки.
"""

import time
from io import StringIO
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django_celery_beat.models import IntervalSchedule, PeriodicTask
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Player, Team
from apps.fantasy.management.commands.setup_scoring_rules import starting_rules
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasySeries,
    PlayerRoundPoints,
    ScoringRules,
)
from apps.fantasy.recalculation import recalculate_round
from apps.matches.models import Match, MatchEvent
from apps.monitoring import fantasy_audit, queue
from apps.monitoring.alerts import SOURCE_FANTASY, SOURCE_QUEUE, AlertKind
from apps.monitoring.fantasy_audit import audit_fantasy_data
from apps.monitoring.queue import check_queue_lag
from apps.monitoring.tasks import probe_queue_lag
from config.celery import SENT_AT_HEADER, stamp_sent_at
from tests.conftest import Squad

GK = Player.Position.GOALKEEPER
DEF = Player.Position.DEFENDER
MID = Player.Position.MIDFIELDER
FWD = Player.Position.FORWARD

Alert = tuple[str, str, str, dict[str, object] | None]


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[Alert]:
    sent: list[Alert] = []

    def record(
        source: str, kind: str, message: str, *, context: dict[str, object] | None = None
    ) -> bool:
        sent.append((source, kind, message, context))
        return True

    monkeypatch.setattr(queue, "send_alert", record)
    monkeypatch.setattr(fantasy_audit, "send_alert", record)
    return sent


# --- Очередь задач ----------------------------------------------------------------------


class Clock:
    """Часы теста: пауза повтора — это TTL ключа в кеше, и двигать надо те же часы, по которым
    кеш считает истечение, а не передавать время параметром."""

    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def probe(self, *, at_minute: int, lag: float) -> queue.QueueLag:
        """Зонд, взятый воркером на минуте [at_minute] после [lag] секунд ожидания."""
        self.now = 1_800_000_000.0 + at_minute * 60
        return check_queue_lag(sent_at=self.now - lag)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    fake = Clock()
    monkeypatch.setattr(time, "time", lambda: fake.now)
    return fake


def test_publish_stamps_the_time_and_keeps_the_original_on_retry() -> None:
    headers: dict[str, Any] = {}
    stamp_sent_at(headers=headers)
    assert isinstance(headers[SENT_AT_HEADER], float)

    retried: dict[str, Any] = {SENT_AT_HEADER: 1.0}
    stamp_sent_at(headers=retried)
    assert retried[SENT_AT_HEADER] == 1.0, "ретрай не должен обнулять ожидание"


def test_lag_over_the_threshold_alerts_with_seconds_and_its_own_source(
    clock: Clock, alerts: list[Alert]
) -> None:
    """AC-1: алерт `source=celery`, в нём фактическая задержка."""
    result = clock.probe(at_minute=0, lag=150)

    assert result.alerted and result.seconds == 150
    assert [(source, kind) for source, kind, _, _ in alerts] == [
        (SOURCE_QUEUE, AlertKind.QUEUE_LAG)
    ]
    assert alerts[0][3] == {"lag_sec": 150}


def test_lag_under_the_threshold_is_silent(clock: Clock, alerts: list[Alert]) -> None:
    assert not clock.probe(at_minute=0, lag=119).alerted
    assert alerts == []


def test_threshold_is_a_setting(
    settings: SettingsWrapper, clock: Clock, alerts: list[Alert]
) -> None:
    settings.QFL_QUEUE_LAG_THRESHOLD_SEC = 30
    assert clock.probe(at_minute=0, lag=45).alerted


def test_lasting_lag_repeats_no_more_than_every_30_minutes(
    clock: Clock, alerts: list[Alert]
) -> None:
    """AC-2: пока задержка держится, зонд срабатывает ежеминутно — чат получает два алерта за 30
    минут, а не тридцать."""
    for minute in range(31):
        clock.probe(at_minute=minute, lag=300)

    assert [kind for _, kind, _, _ in alerts] == [AlertKind.QUEUE_LAG, AlertKind.QUEUE_LAG]


def test_recovery_is_reported_once(clock: Clock, alerts: list[Alert]) -> None:
    """AC-2: закрытие инцидента — одно сообщение, дальше снова тишина."""
    clock.probe(at_minute=0, lag=300)
    first = clock.probe(at_minute=1, lag=10)
    second = clock.probe(at_minute=2, lag=10)

    assert first.recovered and not second.recovered
    assert [kind for _, kind, _, _ in alerts] == [AlertKind.QUEUE_LAG, AlertKind.QUEUE_RECOVERED]


def test_lag_hovering_at_the_threshold_does_not_flap(clock: Clock, alerts: list[Alert]) -> None:
    """Задержка у самого порога: 121, 119, 121, 119… — один алерт и одно «восстановилась» за
    полчаса, а не пара сообщений каждую минуту (pro-review этапа 4)."""
    for minute in range(30):
        clock.probe(at_minute=minute, lag=121 if minute % 2 == 0 else 119)

    assert [kind for _, kind, _, _ in alerts] == [AlertKind.QUEUE_LAG, AlertKind.QUEUE_RECOVERED]


def test_backlog_drained_by_several_processes_alerts_once(
    clock: Clock, alerts: list[Alert], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Найдено на user-review этапа 4: после трёх минут простоя накопленные зонды разобрали два
    процесса воркера разом, и каждый прочитал «алерта ещё не было» до того, как другой записал.

    Гонку здесь изображает кеш, чьё чтение всегда отстаёт от записи: каждый процесс видит
    «паузы нет, инцидент открыт». Решение обязано опираться на атомарную запись (`add`,
    `delete`), а не на прочитанное — тогда исход один при любом отставании чтения.
    """
    monkeypatch.setattr(
        cache, "get", lambda key, default=None: True if key.endswith(":open") else None
    )
    for lag in (237, 177, 121):
        clock.probe(at_minute=0, lag=lag)
    for lag in (60, 0):
        clock.probe(at_minute=0, lag=lag)

    assert [kind for _, kind, _, _ in alerts] == [AlertKind.QUEUE_LAG, AlertKind.QUEUE_RECOVERED]


def test_probe_without_the_header_measures_nothing(alerts: list[Alert]) -> None:
    assert probe_queue_lag.apply().get() is None
    assert alerts == []


# --- Данные фэнтези ---------------------------------------------------------------------


def _event(
    match: Match, team: Team, player: Player, event_type: str, minute: int, **extra: Any
) -> MatchEvent:
    return MatchEvent.objects.create(
        match=match, team=team, player=player, event_type=event_type, minute=minute, **extra
    )


@pytest.fixture
def played_round(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    fantasy_team_factory: Any,
) -> FantasyRound:
    """Сыгранный тур, где сработали гол, ассист, замена и карточка, а игроков держит команда.

    Счёт 1:0 сходится с событиями, составы у обоих клубов есть — данные чистые, и после
    пересчёта движка сверке не на что жаловаться.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    home = squad.eleven(home_team)
    away = squad.eleven(away_team)
    sub = squad.add(home_team, MID, starter=False)
    scorer, assistant = home[-1], home[-3]
    _event(match, home_team, scorer, MatchEvent.EventType.GOAL, 30, assist_player=assistant)
    _event(match, home_team, home[5], MatchEvent.EventType.SUBSTITUTION, 70, related_player=sub)
    _event(match, away_team, away[2], MatchEvent.EventType.YELLOW_CARD, 50)
    match.home_score, match.away_score = 1, 0
    match.save()

    fantasy_team_factory(fantasy_round, tuple(home[:7] + away[:4]), bench=(sub,))
    recalculate_round(fantasy_round)
    return fantasy_round


def _passes(times: int) -> None:
    for _ in range(times):
        audit_fantasy_data()


@pytest.mark.django_db
def test_engine_and_independent_count_agree_on_a_played_round(
    played_round: FantasyRound, alerts: list[Alert]
) -> None:
    """AC-4: на честном пересчёте ни расхождений, ни алертов — иначе AC-3 шумел бы всегда."""
    result = audit_fantasy_data()
    _passes(2)

    assert result.rounds_checked == 1
    assert result.mismatched_rounds == [] and result.incomplete_matches == []
    assert alerts == []


@pytest.mark.django_db
def test_lasting_points_mismatch_alerts_once(
    played_round: FantasyRound, squad: Squad, alerts: list[Alert]
) -> None:
    """AC-3: расхождение очков игрока — алерт на втором проходе подряд, и только один."""
    row = PlayerRoundPoints.objects.filter(round=played_round).order_by("player_id").first()
    assert row is not None
    row.points += 3
    row.save()

    _passes(1)
    assert alerts == [], "первый проход может попасть между ingest и пересчётом"
    _passes(2)

    assert [(source, kind) for source, kind, _, _ in alerts] == [
        (SOURCE_FANTASY, AlertKind.POINTS_MISMATCH)
    ]
    message = alerts[0][2]
    assert f"тур {played_round.round}" in message
    assert f"движок {row.points}, расчёт {row.points - 3}" in message


@pytest.mark.django_db
def test_mismatch_that_went_away_does_not_alert(
    played_round: FantasyRound, alerts: list[Alert]
) -> None:
    """Гонка с пересчётом: расхождение одного прохода исчезло на следующем — чат молчит."""
    row = PlayerRoundPoints.objects.filter(round=played_round).first()
    assert row is not None
    row.points += 3
    row.save()
    _passes(1)

    recalculate_round(played_round)
    _passes(2)

    assert alerts == []


@pytest.mark.django_db
def test_team_entries_are_checked_not_only_player_totals(
    played_round: FantasyRound, alerts: list[Alert]
) -> None:
    """Итог пользователя складывается из начислений команде — их расхождение тоже алерт."""
    entry = FantasyPointsEntry.objects.filter(round=played_round, is_voided=False).first()
    assert entry is not None
    entry.points += 1
    entry.save()

    _passes(2)

    assert len(alerts) == 1
    assert f"команда {entry.team_id}" in alerts[0][2]


@pytest.mark.django_db
def test_round_with_a_live_match_is_not_audited(
    played_round: FantasyRound, match: Match, alerts: list[Alert]
) -> None:
    PlayerRoundPoints.objects.filter(round=played_round).update(points=99)
    match.status = Match.Status.LIVE
    match.minute = 60
    match.save()

    result = audit_fantasy_data()
    _passes(1)

    assert result.rounds_skipped == 1 and result.rounds_checked == 0
    assert alerts == []


@pytest.mark.django_db
def test_final_round_is_not_audited(played_round: FantasyRound, alerts: list[Alert]) -> None:
    PlayerRoundPoints.objects.filter(round=played_round).update(points=99)
    played_round.status = FantasyRound.Status.FINAL
    played_round.save()

    _passes(2)

    assert alerts == []


@pytest.mark.django_db
def test_finished_match_without_one_lineup_alerts(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    away_team: Team,
    alerts: list[Alert],
) -> None:
    """AC-5: составов одного клуба нет — его игроки молча получили бы ноль."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    squad.eleven(home_team)
    recalculate_round(fantasy_round)

    _passes(2)

    assert [(source, kind) for source, kind, _, _ in alerts] == [
        (SOURCE_FANTASY, AlertKind.MATCH_INCOMPLETE)
    ]
    assert f"нет состава «{away_team.name_ru}»" in alerts[0][2]


@pytest.mark.django_db
def test_goals_short_of_the_score_alert(
    played_round: FantasyRound, match: Match, alerts: list[Alert]
) -> None:
    """AC-5: гол без события (ingest не сохраняет неразрешённое) — счёт с событиями не сходится."""
    match.home_score = 2
    match.save()

    _passes(2)

    assert any("голов в событиях 1:0, а счёт 2:0" in message for _, _, message, _ in alerts)


@pytest.mark.django_db
def test_var_void_with_the_source_score_unchanged_is_not_an_alert(
    played_round: FantasyRound, match: Match, alerts: list[Alert]
) -> None:
    """Отмена по VAR из админки табло не трогает (этап 3 закрытого теста) — это не неполный матч."""
    MatchEvent.objects.filter(match=match, event_type=MatchEvent.EventType.GOAL).update(
        is_voided=True, voided_reason="офсайд по VAR"
    )
    recalculate_round(played_round)

    assert fantasy_audit.match_problems(match) == []
    _passes(2)
    assert alerts == []


@pytest.mark.django_db
def test_own_goal_counts_for_the_opponent_and_voided_goal_does_not_count(
    played_round: FantasyRound,
    match: Match,
    squad: Squad,
    away_team: Team,
    alerts: list[Alert],
) -> None:
    home_goal = MatchEvent.objects.get(match=match, event_type=MatchEvent.EventType.GOAL)
    home_goal.is_voided = True
    home_goal.save()
    defender = match.lineups.filter(team=away_team, position=DEF).first()
    assert defender is not None
    _event(match, away_team, defender.player, MatchEvent.EventType.OWN_GOAL, 80)
    recalculate_round(played_round)

    assert fantasy_audit.match_problems(match) == []
    _passes(2)
    assert alerts == []


@pytest.mark.django_db
def test_match_audit_runs_without_telegram(
    match: Match, fantasy_round: FantasyRound, settings: SettingsWrapper
) -> None:
    """AC-6: без бота алерт уходит в лог, а проверка не падает."""
    settings.TELEGRAM_ALERT_BOT_TOKEN = ""
    settings.TELEGRAM_ALERT_CHAT_ID = ""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)

    _passes(2)

    assert cache.get(f"monitoring:match:{match.pk}") == {
        "alerted": f"нет состава «{match.home_team.name_ru}»; "
        f"нет состава «{match.away_team.name_ru}»"
    }


@pytest.mark.django_db
def test_match_in_two_series_is_confirmed_by_passes_not_by_rounds(
    match: Match, fantasy_round: FantasyRound, series: FantasySeries, alerts: list[Alert]
) -> None:
    """Матч в турах двух серий за один проход смотрится один раз: иначе второй взгляд
    засчитывался бы вторым проходом, и алерт уходил бы без подтверждения."""
    other = FantasySeries.objects.create(
        tournament=series.tournament,
        name_kk="Екінші",
        name_ru="Вторая серия",
        name_en="Second",
        season=series.season,
        start_round=series.start_round - 1,
        end_round=series.end_round,
        budget=series.budget,
    )
    ScoringRules.objects.create(series=other, rules=starting_rules())
    other_round = FantasyRound.objects.create(
        series=other, round=fantasy_round.round, deadline_at=fantasy_round.deadline_at
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    FantasyRoundMatch.objects.create(round=other_round, match=match)

    _passes(1)
    assert [kind for _, kind, _, _ in alerts if kind == AlertKind.MATCH_INCOMPLETE] == []
    _passes(1)
    assert [kind for _, kind, _, _ in alerts if kind == AlertKind.MATCH_INCOMPLETE] == [
        AlertKind.MATCH_INCOMPLETE
    ]


@pytest.mark.django_db
def test_schedule_command_is_idempotent() -> None:
    """Интервалы — часть критериев: зонд раз в минуту (AC-1), сверка раз в 15 минут (AC-3)."""
    call_command("setup_monitoring_schedule", stdout=StringIO())
    call_command("setup_monitoring_schedule", stdout=StringIO())

    tasks = PeriodicTask.objects.filter(task__startswith="monitoring.")
    assert sorted(
        (task.task, task.interval.every, task.interval.period, task.expire_seconds)
        for task in tasks
    ) == [
        # Накопленные за простой сверки истекают, а не разбираются двумя процессами разом.
        ("monitoring.audit_fantasy_data", 15, IntervalSchedule.MINUTES, 14 * 60),
        # Зонду срок не ставится: его опоздание и есть измеряемая величина.
        ("monitoring.probe_queue_lag", 1, IntervalSchedule.MINUTES, None),
    ]
