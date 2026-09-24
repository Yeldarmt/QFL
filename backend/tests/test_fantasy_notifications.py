"""Критерии приёмки этапа 4 недели 7: пуши о дедлайне тура и об очках за тур (§4.3, §6.4, §10).

Этап трогает периметр очков, и CLAUDE.md требует тестов на всё, что к нему относится: цена ошибки
здесь не «некрасивый текст», а сообщение о чужом результате или молчание там, где человек ждал
напоминания и потерял тур.

Почти каждый тест защищает решение kickoff, а не строчку кода: три состояния состава вместо двух,
итог тура по факту «доигран» вместо непустого `changed`, окно часового горизонта шире часа,
повторов не допускает журнал отправок, зафиксированный тур молчит.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Player, Team
from apps.devices.models import Device, PushDelivery
from apps.fantasy import notifications
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
)
from apps.fantasy.notifications import notify_round_points, send_deadline_reminders
from apps.fantasy.recalculation import RoundRecalculation, recalculate_round
from apps.matches.models import Match, MatchEvent
from tests.conftest import RecordingSender, Squad

# Момент, от которого отсчитываются все окна напоминаний. Дедлайн намеренно не на круглом часе:
# ежечасная задача §6.4 попадает в него только окном, и это ровно то, что проверяется.
DEADLINE = datetime(2026, 9, 5, 18, 5, tzinfo=UTC)


@pytest.fixture
def sender(monkeypatch: pytest.MonkeyPatch) -> RecordingSender:
    """Подменяет канал доставки на запоминающий — сеть в тестах не трогается."""
    recording = RecordingSender()
    monkeypatch.setattr(notifications, "get_push_sender", lambda: recording)
    return recording


def _before(deadline: datetime, **left: float) -> datetime:
    """Момент за указанный срок до дедлайна — читается как условие критерия приёмки."""
    return deadline - timedelta(**left)


def _owner(series: FantasySeries, username: str, *, language: str = "ru") -> FantasyTeam:
    """Владелец команды с живым устройством: без устройства пуш некуда нести."""
    user = get_user_model().objects.create_user(username=username, password="x")
    Device.objects.create(
        push_token=f"token-{username}",
        platform=Device.Platform.ANDROID,
        user=user,
        language=language,
    )
    return FantasyTeam.objects.create(user=user, series=series, name=f"Команда {username}")


def _put_squad(team: FantasyTeam, fantasy_round: FantasyRound, player: Player) -> None:
    FantasySquad.objects.create(team=team, round=fantasy_round, player=player, is_starter=True)


def _titles(sender: RecordingSender) -> list[str]:
    return [message.title for message in sender.sent]


def _bodies(sender: RecordingSender) -> list[str]:
    return [message.body for message in sender.sent]


def _events(sender: RecordingSender) -> list[str]:
    return [message.data["event"] for message in sender.sent]


@pytest.mark.django_db
class TestDeadlineReminders:
    """§6.4: ежечасная задача напоминает о дедлайне за сутки и за час."""

    def test_daily_reminder_goes_once_and_the_next_pass_does_not_repeat_it(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Окно «за сутки» шире одного прохода — без журнала пуш ушёл бы 22 раза подряд."""
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        team = _owner(series, "one")
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])

        send_deadline_reminders(now=_before(DEADLINE, hours=24))
        send_deadline_reminders(now=_before(DEADLINE, hours=23))
        send_deadline_reminders(now=_before(DEADLINE, hours=5))

        assert len(sender.sent) == 1
        assert _events(sender) == ["deadline_24h_set"]

    def test_hour_reminder_is_a_second_push_with_its_own_text(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Второй пуш — не повтор первого: у горизонтов разные ключи журнала и разные слова."""
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        team = _owner(series, "one")
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])

        send_deadline_reminders(now=_before(DEADLINE, hours=20))
        send_deadline_reminders(now=_before(DEADLINE, minutes=65))

        assert _events(sender) == ["deadline_24h_set", "deadline_1h_set"]
        assert _titles(sender)[0] != _titles(sender)[1]

    def test_three_states_of_the_squad_get_three_different_texts(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Решение kickoff 1: «состав перенесётся» и «состава нет вовсе» — разное будущее.

        Перенос делает заморозка, то есть уже после дедлайна, поэтому до дедлайна отсутствие
        строк состава само по себе ничего не говорит: смотреть надо на прошлый тур.
        """
        played = FantasyRound.objects.create(
            series=series, round=23, deadline_at=DEADLINE - timedelta(days=7)
        )
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        player = series_roster[Player.Position.FORWARD][0]

        ready = _owner(series, "ready")
        _put_squad(ready, upcoming, player)
        carried = _owner(series, "carried")
        _put_squad(carried, played, player)
        _owner(series, "empty")

        send_deadline_reminders(now=_before(DEADLINE, hours=20))

        assert set(_events(sender)) == {
            "deadline_24h_set",
            "deadline_24h_carried",
            "deadline_24h_empty",
        }
        assert len(set(_bodies(sender))) == 3

    def test_owner_who_assembled_the_squad_between_passes_is_not_reminded_twice(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Ключ журнала назван горизонтом, а не событием.

        Иначе человек, собравший состав между проходами, получил бы «состава нет» и следом
        «состав готов» — два напоминания об одном дедлайне.
        """
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        team = _owner(series, "late")

        send_deadline_reminders(now=_before(DEADLINE, hours=20))
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])
        send_deadline_reminders(now=_before(DEADLINE, hours=19))

        assert _events(sender) == ["deadline_24h_empty"]

    def test_hour_window_is_ninety_minutes_wide(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Решение kickoff 5: буквальные 60 минут при ежечасной задаче означают пуш за 5 минут.

        Дедлайн 18:05: проход в 17:00 оставляет 65 минут — буквальное окно его пропустило бы, и
        следующий проход пришёлся бы на 18:00, когда собирать состав уже поздно.
        """
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        team = _owner(series, "one")
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])

        send_deadline_reminders(now=_before(DEADLINE, minutes=65))

        assert _events(sender) == ["deadline_1h_set"]

    def test_nothing_is_sent_between_the_two_windows(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Полтора-два часа до дедлайна — не повод: суточный пуш уже ушёл, часовой ещё рано."""
        upcoming = FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        team = _owner(series, "one")
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])

        send_deadline_reminders(now=_before(DEADLINE, minutes=110))

        assert sender.sent == []

    def test_round_that_is_no_longer_upcoming_is_not_reminded_about(
        self, series: FantasySeries, series_roster: dict[str, list[Player]], sender: RecordingSender
    ) -> None:
        """Замороженный тур напоминать не о чем: состав уже закрыт."""
        upcoming = FantasyRound.objects.create(
            series=series,
            round=24,
            deadline_at=DEADLINE,
            status=FantasyRound.Status.LOCKED,
        )
        team = _owner(series, "one")
        _put_squad(team, upcoming, series_roster[Player.Position.FORWARD][0])

        send_deadline_reminders(now=_before(DEADLINE, hours=20))

        assert sender.sent == []

    def test_reminder_names_the_round_and_opens_the_squad_screen(
        self, series: FantasySeries, sender: RecordingSender
    ) -> None:
        """DoD недели: пуш о дедлайне открывает экран команды."""
        FantasyRound.objects.create(series=series, round=24, deadline_at=DEADLINE)
        _owner(series, "one")

        send_deadline_reminders(now=_before(DEADLINE, hours=20))

        assert "24" in _titles(sender)[0]
        assert sender.sent[0].data["link"] == "qfl://fantasy/team"


@pytest.mark.django_db
class TestRoundPoints:
    """§4.3: итог за тур и корректирующий пуш после правки протокола."""

    def test_summary_goes_to_every_owner_with_a_squad_when_the_round_is_played(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """Решение kickoff 3: адресат — состав на тур, а не непустой `changed`.

        Второй владелец в этом проходе очков не менял (его игроки отыграли раньше), и по
        `changed` он не получил бы итог вовсе.
        """
        played, silent = _owner(series, "played"), _owner(series, "silent")
        for team, total in ((played, 57), (silent, 31)):
            _put_squad_row(team, fantasy_round)
            FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=total)

        notice = notify_round_points(fantasy_round, _provisional(changed={played.pk: 4}))

        assert notice is not None
        assert notice.summary_sent == 2
        assert sorted(_bodies(sender)) == ["Ваш результат: 31", "Ваш результат: 57"]

    def test_owner_without_a_squad_hears_nothing(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """«Ваш результат: 0» тому, кто в туре не играл, — не итог, а напоминание о пропуске."""
        _owner(series, "absent")

        assert notify_round_points(fantasy_round, _provisional()) is None
        assert sender.sent == []

    def test_live_round_stays_silent_however_much_the_points_move(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """Решение kickoff 2: пересчёт ходит раз в пять минут весь игровой день."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=12)

        live = RoundRecalculation(status=FantasyRound.Status.LIVE, entries=1, changed={team.pk: 12})

        assert notify_round_points(fantasy_round, live) is None
        assert sender.sent == []

    def test_final_round_stays_silent(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """Решение kickoff 6: разбор спора на зафиксированном туре объявляет администратор."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=12)

        fixed = RoundRecalculation(status=FantasyRound.Status.FINAL, entries=1, skipped=True)

        assert notify_round_points(fantasy_round, fixed) is None
        assert sender.sent == []

    def test_second_pass_does_not_repeat_the_summary(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """§4.3 об идемпотентности распространяется и на доставку."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=57)

        for _ in range(3):
            notify_round_points(fantasy_round, _provisional())

        assert len(sender.sent) == 1

    def test_correction_is_not_sent_together_with_the_first_summary(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """На первом проходе `changed` — это подсчёт, а не исправление протокола."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=57)

        notify_round_points(fantasy_round, _provisional(changed={team.pk: 57}))

        assert _events(sender) == ["round_points"]

    def test_correction_after_the_summary_names_the_new_total(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """§4.3: молчаливое изменение уже начисленных очков бьёт прямо в метрику доверия §1.3."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        score = FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=57)

        notify_round_points(fantasy_round, _provisional())
        score.total = 50
        score.save(update_fields=["total"])
        notify_round_points(fantasy_round, _provisional(changed={team.pk: -7}))

        assert _events(sender) == ["round_points", "round_points_corrected"]
        assert _bodies(sender)[1].startswith("Новый результат: 50")

    def test_repeated_recalculation_on_the_same_data_corrects_only_once(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """Ключ поправки несёт новый итог, поэтому повтор того же итога не проходит журнал."""
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        score = FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=57)

        notify_round_points(fantasy_round, _provisional())
        score.total = 50
        score.save(update_fields=["total"])
        for _ in range(3):
            notify_round_points(fantasy_round, _provisional(changed={team.pk: -7}))

        assert _events(sender) == ["round_points", "round_points_corrected"]

    def test_summary_missed_in_quiet_hours_arrives_on_a_later_pass(
        self, series: FantasySeries, fantasy_round: FantasyRound, sender: RecordingSender
    ) -> None:
        """Итог тура — не гол в 23:40: наутро он всё ещё новость.

        Тихие часы отбрасывают пуш, а не откладывают (решение 2 этапа 3), но записи в журнале
        после этого не остаётся — значит следующий проход пересчёта донесёт итог.
        """
        team = _owner(series, "one")
        _put_squad_row(team, fantasy_round)
        FantasyRoundScore.objects.create(round=fantasy_round, team=team, total=57)
        Device.objects.filter(user=team.user).update(
            quiet_hours_start=datetime(2026, 9, 5, 0, 0).time(),
            quiet_hours_end=datetime(2026, 9, 5, 23, 59).time(),
        )

        assert notify_round_points(fantasy_round, _provisional()) is None
        assert PushDelivery.objects.count() == 0

        Device.objects.filter(user=team.user).update(quiet_hours_start=None, quiet_hours_end=None)
        notify_round_points(fantasy_round, _provisional())

        assert _events(sender) == ["round_points"]


@pytest.mark.django_db
class TestAgainstTheRealEngine:
    """Сквозной прогон: движок пересчёта и рассылка соединены задачей, а не подделкой.

    Узкие тесты выше подставляют `RoundRecalculation` руками — здесь проверяется, что настоящий
    результат настоящего пересчёта попадает в те же ветки, и что VAR-отмена §4.3 доезжает до
    человека вторым сообщением.
    """

    def test_var_cancellation_reaches_the_owner_as_a_correction(
        self,
        match: Match,
        series: FantasySeries,
        fantasy_round: FantasyRound,
        squad: Squad,
        home_team: Team,
        fantasy_team_factory: Any,
        sender: RecordingSender,
    ) -> None:
        FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
        scorer = squad.add(home_team, Player.Position.FORWARD)
        goal = MatchEvent.objects.create(
            match=match,
            team=home_team,
            player=scorer,
            event_type=MatchEvent.EventType.GOAL,
            minute=30,
        )
        team = fantasy_team_factory(fantasy_round, (scorer,))
        Device.objects.create(
            push_token="token-owner",
            platform=Device.Platform.ANDROID,
            user=team.user,
            language="ru",
        )

        played = recalculate_round(fantasy_round)
        notify_round_points(fantasy_round, played)

        goal.is_voided = True
        goal.voided_reason = "офсайд по VAR"
        goal.save(update_fields=["is_voided", "voided_reason"])
        corrected = recalculate_round(fantasy_round)
        notify_round_points(fantasy_round, corrected)

        assert played.status == FantasyRound.Status.PROVISIONAL
        assert corrected.changed == {team.pk: -4}
        assert _events(sender) == ["round_points", "round_points_corrected"]
        assert _bodies(sender)[1].startswith("Новый результат: ")


def _provisional(changed: dict[int, int] | None = None) -> RoundRecalculation:
    """Результат пересчёта доигранного тура — то, при котором итог и уходит."""
    return RoundRecalculation(
        status=FantasyRound.Status.PROVISIONAL, entries=1, changed=changed or {}
    )


def _put_squad_row(team: FantasyTeam, fantasy_round: FantasyRound) -> None:
    """Состав команды на тур — одним игроком: адресата определяет факт состава, а не его полнота."""
    player = Player.objects.create(
        first_name="Игрок",
        last_name=f"Тура{team.pk}",
        position=Player.Position.FORWARD,
        jersey_number=team.pk,
        team=Squad.own_club(team.pk),
    )
    FantasySquad.objects.create(team=team, round=fantasy_round, player=player, is_starter=True)
