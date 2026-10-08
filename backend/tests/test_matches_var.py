"""Отмена события по VAR из админки — критерии этапа 3 закрытого теста (AC-3.1…3.6).

Движок очков отмену уже уважает (`test_fantasy_recalculation.py`); здесь проверяется то,
что добавил этап: сервис `apps/matches/var.py` ставит и снимает флаг, сразу пересчитывает
туры матча и рассказывает о поправке тем, кому итог уже уходил. Что ingest флаг не стирает
(AC-3.3), проверяет `test_ingest_mappers.py` — там живут фикстуры источника.
"""

from collections.abc import Callable
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.catalog.models import Player, Team
from apps.devices.models import Device
from apps.fantasy import notifications
from apps.fantasy.leagues import setup_series_leagues, standings
from apps.fantasy.models import (
    FantasyLeague,
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.recalculation import recalculate_round
from apps.matches.models import Match, MatchEvent
from apps.matches.var import VarReasonRequiredError, restore_event, void_event
from tests.conftest import RecordingSender, Squad


@pytest.fixture
def sender(monkeypatch: pytest.MonkeyPatch) -> RecordingSender:
    recording = RecordingSender()
    monkeypatch.setattr(notifications, "get_push_sender", lambda: recording)
    return recording


class Scene:
    """Сыгранный тур: гол с ассистом и команда, у которой в составе только автор и ассистент.

    Такой состав нужен ради критерия в буквальном виде: падение итога должно равняться
    стоимости гола и ассиста — ни на очко больше, — а чужие игроки размыли бы разницу.
    """

    def __init__(
        self,
        match: Match,
        fantasy_round: FantasyRound,
        squad: Squad,
        home_team: Team,
        make_team: Callable[..., FantasyTeam],
    ) -> None:
        FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
        self.round = fantasy_round
        self.scorer = squad.add(home_team, Player.Position.FORWARD)
        self.assistant = squad.add(home_team, Player.Position.MIDFIELDER)
        self.goal = MatchEvent.objects.create(
            match=match,
            team=home_team,
            player=self.scorer,
            assist_player=self.assistant,
            event_type=MatchEvent.EventType.GOAL,
            minute=30,
            half=1,
        )
        self.team = make_team(fantasy_round, (self.scorer, self.assistant))
        Device.objects.create(
            push_token="token-owner",
            platform=Device.Platform.ANDROID,
            user=self.team.user,
            language="ru",
        )

    def total(self) -> int:
        return FantasyRoundScore.objects.get(round=self.round, team=self.team).total

    def goal_price(self) -> int:
        """Стоимость гола и ассиста — сумма начислений, привязанных к событию."""
        return sum(
            FantasyPointsEntry.objects.filter(
                round=self.round, team=self.team, event=self.goal, is_voided=False
            ).values_list("points", flat=True)
        )


@pytest.fixture
def scene(
    match: Match,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> Scene:
    return Scene(match, fantasy_round, squad, home_team, fantasy_team_factory)


def _events(sender: RecordingSender) -> list[str]:
    return [message.data["event"] for message in sender.sent]


@pytest.mark.django_db
class TestVoid:
    def test_void_lowers_the_total_by_exactly_the_goal_and_assist(
        self, scene: Scene, sender: RecordingSender, django_capture_on_commit_callbacks: Any
    ) -> None:
        """AC-3.1: флаг, причина, пересчёт сразу и падение ровно на стоимость события."""
        recalculate_round(scene.round)
        before, price = scene.total(), scene.goal_price()
        assert price > 0

        with django_capture_on_commit_callbacks(execute=True):
            outcome = void_event(scene.goal, "  офсайд по VAR ")

        scene.goal.refresh_from_db()
        assert scene.goal.is_voided
        assert scene.goal.voided_reason == "офсайд по VAR"
        assert outcome.changed and outcome.frozen == ()
        assert outcome.recalculated[scene.round.pk].changed == {scene.team.pk: -price}
        assert scene.total() == before - price

    def test_correction_push_goes_only_after_the_summary(
        self, scene: Scene, sender: RecordingSender, django_capture_on_commit_callbacks: Any
    ) -> None:
        """AC-3.1: итог тура уже уходил — поправка уходит вслед, тем же путём, что у тика."""
        notifications.notify_round_points(scene.round, recalculate_round(scene.round))
        assert _events(sender) == ["round_points"]

        with django_capture_on_commit_callbacks(execute=True):
            void_event(scene.goal, "офсайд по VAR")

        assert _events(sender) == ["round_points", "round_points_corrected"]

    def test_live_round_changes_points_without_a_push(
        self,
        scene: Scene,
        match: Match,
        sender: RecordingSender,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """AC-3.1: в идущем туре очки меняются тихо — итога ещё не было, поправлять нечего."""
        Match.objects.filter(pk=match.pk).update(status=Match.Status.LIVE)
        recalculate_round(scene.round)
        before, price = scene.total(), scene.goal_price()

        with django_capture_on_commit_callbacks(execute=True):
            void_event(scene.goal, "офсайд по VAR")

        assert scene.total() == before - price
        assert sender.sent == []

    def test_reason_is_required(self, scene: Scene) -> None:
        with pytest.raises(VarReasonRequiredError):
            void_event(scene.goal, "   ")
        scene.goal.refresh_from_db()
        assert not scene.goal.is_voided

    def test_repeated_void_changes_nothing(self, scene: Scene) -> None:
        void_event(scene.goal, "офсайд по VAR")
        again = void_event(scene.goal, "офсайд по VAR")
        assert not again.changed


@pytest.mark.django_db
def test_restore_returns_the_totals_and_tells_the_owner(
    scene: Scene, sender: RecordingSender, django_capture_on_commit_callbacks: Any
) -> None:
    """AC-3.2: снятие отмены возвращает итог к прежнему и чистит причину."""
    notifications.notify_round_points(scene.round, recalculate_round(scene.round))
    before = scene.total()
    void_event(scene.goal, "офсайд по VAR")

    with django_capture_on_commit_callbacks(execute=True):
        outcome = restore_event(scene.goal)

    scene.goal.refresh_from_db()
    assert not scene.goal.is_voided and scene.goal.voided_reason == ""
    assert outcome.changed
    assert scene.total() == before
    assert _events(sender)[-1] == "round_points_corrected"


@pytest.mark.django_db
def test_final_round_keeps_points_and_names_itself(
    scene: Scene, sender: RecordingSender, django_capture_on_commit_callbacks: Any
) -> None:
    """AC-3.6: зафиксированный тур очки не меняет, но отмена записана и тур назван."""
    recalculate_round(scene.round)
    before = scene.total()
    FantasyRound.objects.filter(pk=scene.round.pk).update(status=FantasyRound.Status.FINAL)

    with django_capture_on_commit_callbacks(execute=True):
        outcome = void_event(scene.goal, "офсайд по VAR")

    scene.goal.refresh_from_db()
    assert scene.goal.is_voided
    assert [r.pk for r in outcome.frozen] == [scene.round.pk]
    assert outcome.recalculated == {}
    assert scene.total() == before
    assert sender.sent == []


@pytest.mark.django_db
class TestAdmin:
    @pytest.fixture
    def admin_client(self) -> Client:
        client = Client()
        client.force_login(
            get_user_model().objects.create_user(
                username="admin", password="x", is_staff=True, is_superuser=True
            )
        )
        return client

    def _url(self, event: MatchEvent) -> str:
        return f"/admin/matches/matchevent/{event.pk}/change/"

    def test_void_from_the_form_recalculates_and_locks_source_fields(
        self, admin_client: Client, scene: Scene, django_capture_on_commit_callbacks: Any
    ) -> None:
        recalculate_round(scene.round)
        before, price = scene.total(), scene.goal_price()

        with django_capture_on_commit_callbacks(execute=True):
            response = admin_client.post(
                self._url(scene.goal),
                {"is_voided": "on", "voided_reason": "офсайд по VAR", "minute": 99},
                follow=True,
            )

        assert response.status_code == 200
        scene.goal.refresh_from_db()
        assert scene.goal.is_voided and scene.goal.minute == 30
        assert scene.total() == before - price
        assert "Отмена по VAR записана" in response.content.decode()

    def test_form_without_reason_is_rejected(self, admin_client: Client, scene: Scene) -> None:
        response = admin_client.post(self._url(scene.goal), {"is_voided": "on"})

        assert response.status_code == 200
        assert "Укажите причину отмены" in response.content.decode()
        scene.goal.refresh_from_db()
        assert not scene.goal.is_voided

    def test_final_round_warns_in_the_form(self, admin_client: Client, scene: Scene) -> None:
        recalculate_round(scene.round)
        FantasyRound.objects.filter(pk=scene.round.pk).update(status=FantasyRound.Status.FINAL)

        response = admin_client.post(
            self._url(scene.goal),
            {"is_voided": "on", "voided_reason": "офсайд по VAR"},
            follow=True,
        )

        assert "Очки тура зафиксированы — правьте корректировкой" in response.content.decode()

    def test_restore_action(self, admin_client: Client, scene: Scene) -> None:
        recalculate_round(scene.round)
        before = scene.total()
        void_event(scene.goal, "офсайд по VAR")

        admin_client.post(
            "/admin/matches/matchevent/",
            {"action": "restore_events", "_selected_action": [scene.goal.pk]},
        )

        scene.goal.refresh_from_db()
        assert not scene.goal.is_voided
        assert scene.total() == before

    def test_events_cannot_be_added_or_deleted(self, admin_client: Client, scene: Scene) -> None:
        assert admin_client.get("/admin/matches/matchevent/add/").status_code == 403
        delete = f"/admin/matches/matchevent/{scene.goal.pk}/delete/"
        assert admin_client.get(delete).status_code == 403


@pytest.mark.django_db
def test_team_without_a_single_appearance_stays_in_the_tables_last(
    match: Match,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """AC-3.5: состав, где никто не вышел на поле, — ноль и последнее место, а не пропажа.

    Найдено на прогоне AC-2.5: боты стенда с пятнадцатью неиспользованными запасными не
    получали строки итога за тур и выпадали из итогов тура.
    """
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    scorer = squad.add(home_team, Player.Position.FORWARD)
    benched = squad.add(home_team, Player.Position.FORWARD, starter=False)
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=scorer,
        event_type=MatchEvent.EventType.GOAL,
        minute=30,
    )
    scoring = fantasy_team_factory(fantasy_round, (scorer,))
    idle = fantasy_team_factory(fantasy_round, (benched,))
    setup_series_leagues(series)

    recalculate_round(fantasy_round)

    row = FantasyRoundScore.objects.get(round=fantasy_round, team=idle)
    assert row.total == 0
    assert row.rank == 2
    league = FantasyLeague.objects.get(series=series, kind=FantasyLeague.Kind.GLOBAL)
    # `total` и `place` — аннотации запроса `standings`, у модели их нет.
    table = [
        (team.pk, team.total, team.place)  # type: ignore[attr-defined]
        for team in standings(league)
    ]
    assert table[0][0] == scoring.pk
    assert table[1] == (idle.pk, 0, 2)
