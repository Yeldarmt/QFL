"""Задачи ingest: порядок, идемпотентность, алерты, поведение вне дней туров.

Провайдер подставляется поддельным — сеть не дёргается, зато видно, сколько раз задача
к источнику обратилась. Это и есть предмет проверки: §6.4 требует ходить за live-матчами
«только при наличии live-матча».
"""

import dataclasses
from datetime import datetime, timedelta
from typing import Any

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.devices.models import Device
from apps.ingest import tasks
from apps.ingest.alerts import AlertKind
from apps.matches import notifications
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.base import DataProvider, ProviderFormatError, ProviderUnavailableError
from apps.providers.capabilities import MOCK_CAPABILITIES
from apps.providers.dto import (
    LineupSlotDTO,
    MatchDetailsDTO,
    MatchDTO,
    MatchEventDTO,
    PlayerDTO,
    PlayerStatsDTO,
    StandingDTO,
    TeamDTO,
)
from apps.standings.models import Standing
from tests.conftest import RecordingSender


class CountingProvider(DataProvider):
    """Поддельный источник: считает обращения и умеет ломаться по заказу."""

    code = "counting"
    source_key = "kff"
    capabilities = MOCK_CAPABILITIES

    def __init__(self, **overrides: Any) -> None:
        self.calls: list[str] = []
        self.overrides: dict[str, Any] = overrides

    def _record(self, name: str) -> None:
        self.calls.append(name)
        error = self.overrides.get(f"{name}_error")
        if error is not None:
            raise error

    def get_matches(self, tournament: str, season: int, round: int | None = None) -> list[MatchDTO]:
        self._record("get_matches")
        matches: list[MatchDTO] = self.overrides.get("matches", [])
        return matches

    def get_match_details(self, external_id: str) -> MatchDetailsDTO:
        self._record("get_match_details")
        details: MatchDetailsDTO = self.overrides["details"][external_id]
        return details

    def get_live_match_details(self, external_id: str) -> MatchDetailsDTO:
        self._record("get_live_match_details")
        details: MatchDetailsDTO = self.overrides["details"][external_id]
        return details

    def get_standings(self, tournament: str, season: int) -> list[StandingDTO]:
        self._record("get_standings")
        standings: list[StandingDTO] = self.overrides.get("standings", [])
        return standings

    def get_team(self, external_id: str) -> TeamDTO:
        self._record("get_team")
        team: TeamDTO = self.overrides["teams"][external_id]
        return team

    def get_teams(self, season: int) -> list[TeamDTO]:
        self._record("get_teams")
        return list(self.overrides.get("teams", {}).values())

    def get_squad(self, external_id: str) -> list[PlayerDTO]:
        self._record("get_squad")
        squad: list[PlayerDTO] = self.overrides.get("squads", {}).get(external_id, [])
        return squad

    def get_player_stats(self, season: int) -> list[PlayerStatsDTO]:
        return []

    def slow_requests(self) -> int:
        count: int = self.overrides.get("slow_requests", 0)
        return count


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []

    def fake_send(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
        sent.append((kind, message))
        return True

    monkeypatch.setattr(tasks, "send_alert", fake_send)
    return sent


def use_provider(monkeypatch: pytest.MonkeyPatch, provider: DataProvider) -> None:
    monkeypatch.setattr(tasks, "get_provider", lambda *args, **kwargs: provider)


def team_dto(external_id: str, name_ru: str, name_kk: str) -> TeamDTO:
    return TeamDTO(external_id=external_id, name_ru=name_ru, name_kk=name_kk)


def match_dto(external_id: str, round_number: int, kickoff: datetime | None = None) -> MatchDTO:
    return MatchDTO(
        external_id=external_id,
        tournament_slug="premier-league",
        season=2026,
        round=round_number,
        home_team_external_id="92",
        away_team_external_id="51",
        status="scheduled",
        kickoff_at=kickoff,
    )


@pytest.fixture
def seeded(tournament: Tournament, home_team: Team, away_team: Team) -> None:
    home_team.external_ids = {"kff": "92"}
    home_team.save(update_fields=["external_ids"])
    away_team.external_ids = {"kff": "51"}
    away_team.save(update_fields=["external_ids"])


@pytest.mark.django_db
def test_sync_matches_is_idempotent(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Повторный прогон не создаёт дублей — требование DoD недели 2."""
    provider = CountingProvider(matches=[match_dto("932", 6), match_dto("933", 7)])
    use_provider(monkeypatch, provider)

    tasks.sync_matches()
    cache.delete(tasks.MATCHES_THROTTLE_KEY)  # вне дня тура задача иначе притормозит
    tasks.sync_matches()

    assert Match.objects.count() == 2
    assert not alerts


@pytest.mark.django_db
def test_sync_live_matches_does_not_touch_source_without_live(
    monkeypatch: pytest.MonkeyPatch, seeded: None
) -> None:
    """§6.4: ходить за live-матчами только когда они есть."""
    provider = CountingProvider()
    use_provider(monkeypatch, provider)

    assert tasks.sync_live_matches() == {"live": 0}
    assert provider.calls == [], "к источнику не должно быть ни одного обращения"


@pytest.mark.django_db
def test_sync_live_matches_loads_lineup_before_events(
    monkeypatch: pytest.MonkeyPatch, tournament: Tournament, home_team: Team, away_team: Team
) -> None:
    """Событие без идентификатора игрока привязывается через состав — значит состав первый.

    Если бы задача писала события раньше состава, событие с пустым `player_external_id`
    не нашло бы игрока и упало бы: источник оставляет его пустым в 22 % событий.
    """
    home_team.external_ids = {"kff": "92"}
    home_team.save(update_fields=["external_ids"])
    away_team.external_ids = {"kff": "51"}
    away_team.save(update_fields=["external_ids"])
    player = Player.objects.create(
        first_name="Сагадат",
        last_name="Турсынбай",
        position="DEF",
        jersey_number=13,
        team=home_team,
        external_ids={"kff": "886"},
    )
    live = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=home_team,
        away_team=away_team,
        status=Match.Status.LIVE,
        kickoff_at=timezone.now(),
        external_ids={"kff": "932"},
    )
    details = MatchDetailsDTO(
        match=match_dto("932", 23, timezone.now()),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="886",
                jersey_number=13,
                position="DEF",
                is_starter=True,
            ),
        ),
        events=(
            MatchEventDTO(
                team_external_id="92",
                event_type="goal",
                minute=10,
                player_number=13,
                player_external_id=None,
            ),
        ),
    )
    provider = CountingProvider(details={"932": details})
    use_provider(monkeypatch, provider)

    result = tasks.sync_live_matches()

    assert result == {"live": 1, "synced": 1}
    assert provider.calls == ["get_live_match_details"], "live-синк обязан идти мимо кеша"
    assert Lineup.objects.filter(match=live).count() == 1
    event = MatchEvent.objects.get(match=live)
    assert event.player_id == player.pk, "событие без id привязалось к игроку через состав"


@pytest.mark.django_db
def test_empty_standings_raise_and_alert(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Пустая таблица — сломанный парсер, а не пустая лига (§11). База не перезаписывается."""
    provider = CountingProvider(standings=[])
    use_provider(monkeypatch, provider)

    with pytest.raises(Exception, match="пустой"):
        tasks.sync_standings()

    assert Standing.objects.count() == 0
    assert alerts and alerts[0][0] == AlertKind.INGEST_FAILED


@pytest.mark.django_db
def test_structure_change_and_outage_give_different_alerts(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Изменение структуры чинится правкой парсера, недоступность — ожиданием.

    Поддельный источник ломается контрактной `ProviderFormatError`, а не ошибкой
    конкретного скрапера: задачи ingest различают алерты по типу из абстракции
    `DataProvider` и не должны знать про модули `kff` (whole-branch ревью W2).
    """
    use_provider(monkeypatch, CountingProvider(get_standings_error=ProviderFormatError("маркер X")))
    with pytest.raises(ProviderFormatError):
        tasks.sync_standings()

    use_provider(
        monkeypatch, CountingProvider(get_standings_error=ProviderUnavailableError("нет сети"))
    )
    with pytest.raises(ProviderUnavailableError):
        tasks.sync_standings()

    # Упавший прогон не должен съедать окно притормаживания: метка ставится после успеха.
    assert cache.get(tasks.STANDINGS_THROTTLE_KEY) is None

    assert [kind for kind, _ in alerts] == [
        AlertKind.STRUCTURE_CHANGED,
        AlertKind.SOURCE_UNAVAILABLE,
    ]


@pytest.mark.django_db
def test_sync_standings_saves_rows(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    provider = CountingProvider(
        standings=[
            StandingDTO(
                team_external_id="92",
                position=1,
                played=22,
                wins=16,
                draws=4,
                losses=2,
                goals_for=43,
                goals_against=16,
                points=52,
                form="WLWWW",
                zone="champion",
            )
        ]
    )
    use_provider(monkeypatch, provider)

    assert tasks.sync_standings() == {"rows": 1}
    assert Standing.objects.get().zone == "champion"


@pytest.mark.django_db
def test_matches_sync_throttles_outside_matchdays(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Вне дней туров календарь не меняется — ходим реже (решение заказчика 2026-08-28)."""
    provider = CountingProvider(matches=[match_dto("932", 6)])
    use_provider(monkeypatch, provider)

    first = tasks.sync_matches()
    second = tasks.sync_matches()

    assert first == {"window": 1, "updated": 0}
    assert second == {"skipped": 1}, "второй прогон вне дня тура должен быть пропущен"
    assert provider.calls.count("get_matches") == 1


@pytest.mark.django_db
def test_matchday_disables_throttle(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """В день тура задача работает на полной частоте."""
    provider = CountingProvider(matches=[match_dto("932", 23, timezone.now() + timedelta(days=1))])
    use_provider(monkeypatch, provider)
    tasks.sync_matches()

    # Матч с началом сегодня делает день днём тура.
    Match.objects.update(kickoff_at=timezone.now())
    provider.calls.clear()

    assert tasks.sync_matches()["window"] == 1
    assert provider.calls.count("get_matches") == 1


@pytest.mark.django_db
def test_sync_catalog_alerts_on_empty_teams(
    monkeypatch: pytest.MonkeyPatch, alerts: list[tuple[str, str]]
) -> None:
    use_provider(monkeypatch, CountingProvider(teams={}))

    with pytest.raises(Exception, match="пустой список клубов"):
        tasks.sync_catalog()

    assert alerts and alerts[0][0] == AlertKind.EMPTY_DATA


@pytest.mark.django_db
def test_schedule_command_is_idempotent() -> None:
    """Расписание §6.4 живёт в БД и правится из админки без релиза."""
    from django_celery_beat.models import PeriodicTask

    call_command("setup_ingest_schedule")
    call_command("setup_ingest_schedule")

    tasks_in_db = PeriodicTask.objects.filter(task__startswith="ingest.")
    assert tasks_in_db.count() == 5
    live = tasks_in_db.get(task="ingest.sync_live_matches")
    assert live.interval is not None
    assert live.interval.every == 30, "интервал live-синка — 30 секунд, см. решение kickoff"


@pytest.mark.django_db
def test_slow_source_raises_alert(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Алерт приходит от счётчика медленных ответов источника, а не от секундомера задачи."""
    provider = CountingProvider(
        standings=[
            StandingDTO(
                team_external_id="92",
                position=1,
                played=1,
                wins=1,
                draws=0,
                losses=0,
                goals_for=1,
                goals_against=0,
                points=3,
            )
        ],
        slow_requests=3,
    )
    use_provider(monkeypatch, provider)

    tasks.sync_standings()

    assert (
        AlertKind.SLOW_RESPONSE,
        "медленных ответов источника за последние 15 минут: 3",
    ) in alerts


@pytest.mark.django_db
def test_slow_source_alert_has_cooldown(
    monkeypatch: pytest.MonkeyPatch, seeded: None, alerts: list[tuple[str, str]]
) -> None:
    """Счётчик общий для всех задач, поэтому алерт по нему шлём не чаще раза в 15 минут.

    Без кулдауна live-синк повторял бы его каждые 30 секунд, пока окно не истечёт.
    """
    standings = [
        StandingDTO(
            team_external_id="92",
            position=1,
            played=1,
            wins=1,
            draws=0,
            losses=0,
            goals_for=1,
            goals_against=0,
            points=3,
        )
    ]
    use_provider(monkeypatch, CountingProvider(standings=standings, slow_requests=3))
    tasks.sync_standings()

    cache.delete(tasks.STANDINGS_THROTTLE_KEY)
    use_provider(monkeypatch, CountingProvider(standings=standings, slow_requests=5))
    tasks.sync_standings()

    slow_alerts = [kind for kind, _ in alerts if kind == AlertKind.SLOW_RESPONSE]
    assert len(slow_alerts) == 1, "второй алерт должен быть погашен кулдауном"


@pytest.mark.django_db
def test_live_sync_hands_the_goal_to_the_push_sender(
    monkeypatch: pytest.MonkeyPatch,
    tournament: Tournament,
    home_team: Team,
    away_team: Team,
) -> None:
    """Проводка этапа 5: шов маппера → задача → рассылка, целиком и на живом проходе.

    Тесты `test_matches_notifications.py` зовут рассылку напрямую, поэтому именно здесь
    проверяется то, что они проверить не могут: задача действительно отдаёт ей отчёт прохода.
    Без этой связи все три категории §2.4 молчали бы при зелёных тестах рассылки.
    """
    recording = RecordingSender()
    monkeypatch.setattr(notifications, "get_push_sender", lambda: recording)
    home_team.external_ids = {"kff": "92"}
    home_team.save(update_fields=["external_ids"])
    away_team.external_ids = {"kff": "51"}
    away_team.save(update_fields=["external_ids"])
    Player.objects.create(
        first_name="Сагадат",
        last_name="Турсынбай",
        position="DEF",
        jersey_number=13,
        team=home_team,
        external_ids={"kff": "886"},
    )
    Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=home_team,
        away_team=away_team,
        status=Match.Status.LIVE,
        kickoff_at=timezone.now(),
        external_ids={"kff": "932"},
    )
    Device.objects.create(
        push_token="fan-phone",
        platform=Device.Platform.ANDROID,
        language="kk",
        favorite_team=home_team,
    )
    details = MatchDetailsDTO(
        # Статус в DTO именно `live`: живой проход отдаёт идущий матч, а по доигранному или
        # ещё не начавшемуся голы не объявляются вовсе — гол новость, пока идёт игра.
        match=dataclasses.replace(match_dto("932", 23, timezone.now()), status="live"),
        lineups=(
            LineupSlotDTO(
                team_external_id="92",
                player_external_id="886",
                jersey_number=13,
                position="DEF",
                is_starter=True,
            ),
        ),
        events=(
            MatchEventDTO(
                team_external_id="92",
                event_type="goal",
                minute=10,
                player_number=13,
                player_external_id=None,
            ),
        ),
    )
    use_provider(monkeypatch, CountingProvider(details={"932": details}))

    tasks.sync_live_matches()

    assert [message.token for message in recording.sent] == ["fan-phone"]
    assert recording.sent[0].title == "Гол: Жеңіс"


@pytest.mark.django_db
def test_a_dirty_match_does_not_swallow_the_pushes_of_the_clean_ones(
    monkeypatch: pytest.MonkeyPatch,
    tournament: Tournament,
    home_team: Team,
    away_team: Team,
) -> None:
    """Находка `pro-review` этапа 5: авария прохода не должна уносить уже собранные пуши.

    Переход «матч начался» виден ТОЛЬКО на том проходе, где случился: после записи статус в
    базе уже `live`, и `status_before` следующего прохода покажет `live` → `live`. Значит
    потерянный из-за чужой ошибки пуш теряется навсегда и без следа — в отличие от голов,
    которые `sync_live_matches` выводит из событий на каждом проходе заново.
    """
    recording = RecordingSender()
    monkeypatch.setattr(notifications, "get_push_sender", lambda: recording)
    home_team.external_ids = {"kff": "92"}
    home_team.save(update_fields=["external_ids"])
    away_team.external_ids = {"kff": "51"}
    away_team.save(update_fields=["external_ids"])
    Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=home_team,
        away_team=away_team,
        status=Match.Status.SCHEDULED,
        kickoff_at=timezone.now(),
        external_ids={"kff": "932"},
    )
    Device.objects.create(
        push_token="fan-phone",
        platform=Device.Platform.ANDROID,
        language="kk",
        favorite_team=home_team,
    )
    # Календарь отдаёт матч начавшимся, а деталями того же матча источник давится: ровно тот
    # порядок, в котором `sync_matches` успевает собрать повод и упасть после него.
    provider = CountingProvider(
        matches=[dataclasses.replace(match_dto("932", 23, timezone.now()), status="live")],
        get_match_details_error=ProviderUnavailableError("источник недоступен"),
    )
    use_provider(monkeypatch, provider)

    with pytest.raises(ProviderUnavailableError):
        tasks.sync_matches()

    assert [message.title for message in recording.sent] == ["Матч басталды"]


@pytest.mark.django_db
def test_a_broken_push_channel_does_not_break_the_sync(
    monkeypatch: pytest.MonkeyPatch, seeded: None
) -> None:
    """Обратная сторона той же починки: рассылка стоит в `finally` и не вытесняет причину.

    Сломанный канал (ненастроенный FCM в бою) обязан остаться проблемой пушей, а не
    остановить синхронизацию с источником. Причина не теряется — уезжает в Sentry логом.
    """

    def refuse() -> None:
        raise RuntimeError("service account не настроен")

    monkeypatch.setattr(notifications, "get_push_sender", refuse)
    # Матч из окна календаря попадает и в выборку «скоро начнётся», поэтому деталями его
    # обеспечиваем: иначе тест упал бы на отсутствии фикстуры, а не на канале.
    kickoff = timezone.now()
    provider = CountingProvider(
        matches=[match_dto("932", 23, kickoff)],
        details={"932": MatchDetailsDTO(match=match_dto("932", 23, kickoff))},
    )
    use_provider(monkeypatch, provider)

    assert tasks.sync_matches() == {"window": 1, "updated": 1}
