"""Пуши матчей: гол любимого клуба, старт и конец, объявленные составы (§2.4, §3.1, §6.4).

Почти каждый тест здесь защищает решение kickoff этапа 5, а не строчку кода: «тот же гол» — это
счёт, а не строка события; отменённый гол молчит и в счёт не идёт; любимый клуб читается из
профиля у вошедшего и с телефона у гостя; старт, конец и составы уходят по «моим матчам», а не
всем устройствам.

Отчёт `MatchChanges` тесты собирают руками, а не через ingest: это контракт шва, и рассылка
обязана вести себя одинаково независимо от того, какой проход синхронизации её позвал. Что сам
маппер наполняет отчёт верно, проверяет `test_ingest_mappers.py`.
"""

from typing import Any

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Player, Team
from apps.devices import delivery
from apps.devices.models import Device, PushDelivery
from apps.devices.push_categories import PushCategory
from apps.fantasy.models import FantasyRound, FantasyRoundMatch, FantasySquad, FantasyTeam
from apps.ingest.mappers import MatchChanges
from apps.matches import notifications
from apps.matches.models import Lineup, Match, MatchEvent
from tests.conftest import RecordingSender


@pytest.fixture
def sender(monkeypatch: pytest.MonkeyPatch) -> RecordingSender:
    """Подменяет канал доставки на запоминающий — сеть в тестах не трогается."""
    recording = RecordingSender()
    monkeypatch.setattr(notifications, "get_push_sender", lambda: recording)
    monkeypatch.setattr(delivery, "send_telegram_alert", lambda *a, **k: True)
    return recording


def make_device(
    token: str = "fcm-token-aaa",
    *,
    user: Any = None,
    language: str = "kk",
    favorite_team: Team | None = None,
    push_settings: dict[str, bool] | None = None,
) -> Device:
    return Device.objects.create(
        push_token=token,
        platform=Device.Platform.ANDROID,
        user=user,
        language=language,
        favorite_team=favorite_team,
        push_settings=push_settings or {},
    )


def make_fan(username: str, team: Team | None) -> Any:
    return get_user_model().objects.create_user(username=username, password="x", favorite_team=team)


def goal(
    match: Match,
    team: Team,
    minute: int,
    *,
    event_type: str = MatchEvent.EventType.GOAL,
    voided: bool = False,
) -> MatchEvent:
    """Событие матча с игроком того клуба, за который оно записано."""
    player = Player.objects.create(
        first_name="Игрок",
        last_name=f"Минута{minute}",
        position=Player.Position.FORWARD,
        jersey_number=minute % 99,
        team=team,
    )
    return MatchEvent.objects.create(
        match=match,
        team=team,
        player=player,
        event_type=event_type,
        minute=minute,
        is_voided=voided,
    )


def live(match: Match, *, status: str = Match.Status.LIVE) -> Match:
    """Перевести матч в живой статус — состояние, в котором голы и есть новость."""
    match.status = status
    match.save(update_fields=["status"])
    return match


def changes(match: Match, **fields: Any) -> MatchChanges:
    """Отчёт прохода деталей матча — то, что рассылке отдаёт `apply_match_details`."""
    fields.setdefault("status_before", match.status)
    fields.setdefault("details_applied", True)
    return MatchChanges(match=match, **fields)


def notify(one: MatchChanges) -> notifications.MatchNotice | None:
    """Рассылка по одному матчу. `None` — поводов у прохода не было.

    Продакшн зовёт рассылку только пачкой (`ingest.tasks`), и единичной функции в модуле нет
    намеренно. Читаемость тестов от этого страдать не должна, поэтому разворот «список из
    одного» живёт здесь, а не в продакшн-коде без потребителя.
    """
    notices = notifications.notify_match_changes_many([one])
    return notices[0] if notices else None


@pytest.mark.django_db
class TestGoalOfTheFavoriteClub:
    def test_goal_reaches_the_fans_once(self, match: Match, sender: RecordingSender) -> None:
        """Первый критерий этапа: один гол — один пуш, следующий проход его не повторяет."""
        make_device("fan", user=make_fan("one", match.home_team))
        make_device("stranger", user=make_fan("two", match.away_team))
        goal(match, match.home_team, 12)
        live(match)

        first = notify(changes(match))
        second = notify(changes(match))

        assert first is not None and first.goals_sent == 1
        assert second is None
        assert [message.token for message in sender.sent] == ["fan"]

    def test_each_goal_gets_its_own_push(self, match: Match, sender: RecordingSender) -> None:
        """Счёт монотонен: второй гол даёт другой ключ и проходит журнал."""
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)
        live(match)
        notify(changes(match))

        goal(match, match.home_team, 40)
        notice = notify(changes(match))

        assert notice is not None and notice.goals_sent == 1
        assert [message.body for message in sender.sent] == [
            "Жеңіс 1:0 Ақтөбе",
            "Жеңіс 2:0 Ақтөбе",
        ]

    def test_same_goal_reported_again_under_a_new_id_is_not_repeated(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Решение kickoff 2: ключ описывает СЛЕДСТВИЕ гола, а не строку в базе.

        Источник, пересоздавший событие (удалил и вставил заново — обычная форма правки
        протокола), даёт тому же голу новый `pk`. Дедупликация по `pk` принесла бы человеку
        дубль; по счёту — нет, потому что счёт от пересоздания не меняется.
        """
        make_device("fan", user=make_fan("one", match.home_team))
        scored = goal(match, match.home_team, 45)
        live(match)
        notify(changes(match))

        scored.delete()
        goal(match, match.home_team, 45)
        notice = notify(changes(match))

        assert notice is None
        assert len(sender.sent) == 1

    def test_stale_duplicate_event_inflates_the_score_it_announces(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Известное следствие ingest, а НЕ желаемое поведение — зафиксировано тестом нарочно.

        `apply_match_details` события не удаляет: строку, исчезнувшую из выдачи источника, никто
        не гасит. Значит источник, поправивший минуту гола с 45 на 46, оставляет в базе ДВЕ
        строки одного гола — ключ `matchevent_dedup` включает минуту, — и счёт по событиям
        становится 2:0 там, где на табло 1:0. Второй пуш при этом уходит.

        Дедупликация тут ни при чём: любой ключ соврал бы одинаково, потому что соврали данные.
        Та же лишняя строка удваивает и фэнтези-очки за гол, то есть чинится это в ingest —
        сверкой событий матча с выдачей, — а не в рассылке. Периметр очков этап не трогает
        (CLAUDE.md), поэтому находка вынесена в блок подтверждений задачи.
        """
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 45)
        live(match)
        notify(changes(match))

        goal(match, match.home_team, 46)
        notify(changes(match))

        assert [message.body for message in sender.sent] == [
            "Жеңіс 1:0 Ақтөбе",
            "Жеңіс 2:0 Ақтөбе",
        ]

    def test_voided_goal_is_neither_announced_nor_counted(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Решение kickoff 3: отменённый гол — не гол, и счёт следующего он не сдвигает."""
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 20, voided=True)
        goal(match, match.home_team, 30)
        live(match)

        notice = notify(changes(match))

        assert notice is not None and notice.goals_sent == 1
        assert sender.sent[0].body == "Жеңіс 1:0 Ақтөбе"

    def test_own_goal_is_credited_to_the_other_club(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Автогол увеличивает счёт противника, и пуш обязан назвать именно его клуб.

        Иначе «Жеңістің голы» ушло бы болельщикам «Жеңіс» об автоголе их собственного игрока.
        """
        make_device("home-fan", user=make_fan("one", match.home_team))
        make_device("away-fan", user=make_fan("two", match.away_team))
        goal(match, match.home_team, 55, event_type=MatchEvent.EventType.OWN_GOAL)
        live(match)

        notify(changes(match))

        assert [message.token for message in sender.sent] == ["away-fan"]
        assert sender.sent[0].body == "Жеңіс 0:1 Ақтөбе"

    def test_scored_penalty_counts_and_missed_one_does_not(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 60, event_type=MatchEvent.EventType.PENALTY_MISSED)
        goal(match, match.home_team, 70, event_type=MatchEvent.EventType.PENALTY_GOAL)
        live(match)

        notify(changes(match))

        assert [message.body for message in sender.sent] == ["Жеңіс 1:0 Ақтөбе"]

    def test_kazakh_uses_the_genitive_form_of_the_club(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """§3.1: «Қайраттың голы» — заголовок склоняется, когда у клуба есть форма."""
        match.home_team.name_kk_genitive = "Жеңістің"
        match.home_team.save(update_fields=["name_kk_genitive"])
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        assert sender.sent[0].title == "Жеңістің голы"

    def test_club_without_a_genitive_form_gets_the_caseless_phrase(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        assert sender.sent[0].title == "Гол: Жеңіс"

    def test_goals_are_silent_on_a_calendar_pass(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Проход календаря событий не видит, и объявлять по нему голы нельзя.

        Иначе ближайший `sync_matches` после перепарса сезона объявил бы все голы доигранного
        тура: в базе они есть, а в журнале отправок их нет.
        """
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)
        live(match)

        notice = notify(changes(match, details_applied=False))

        assert notice is None
        assert sender.sent == []

    def test_goals_of_an_already_finished_match_are_not_announced(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Гол — новость, пока идёт игра. О доигранном матче говорит итоговый счёт."""
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)

        notice = notify(changes(match))

        assert notice is None

    def test_last_goal_still_goes_out_on_the_final_whistle_pass(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Проход, на котором матч закончился, ещё обязан объявить последний гол."""
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 90)

        notice = notify(changes(match, status_before=Match.Status.LIVE))

        assert notice is not None and notice.goals_sent == 1


@pytest.mark.django_db
class TestFavoriteClubOfAGuest:
    def test_guest_gets_goals_of_the_club_chosen_on_the_phone(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Решение kickoff 4: без этого поля крючок роли «болельщик клуба» (§1.2) не работает."""
        make_device("guest", favorite_team=match.home_team)
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        assert [message.token for message in sender.sent] == ["guest"]

    def test_signed_in_person_takes_the_club_from_the_profile(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Поле телефона у вошедшего НЕ читается — иначе он получал бы голы двух клубов.

        Ровно тот случай, ради которого правило «совпало хотя бы по одному полю» отвергнуто:
        гость выбрал хозяев, вошёл с гостями в профиле, и голы хозяев ему уже не адресованы.
        """
        make_device(
            "was-a-guest",
            user=make_fan("one", match.away_team),
            favorite_team=match.home_team,
        )
        goal(match, match.home_team, 12)
        live(match)

        notice = notify(changes(match))

        assert notice is not None and notice.goals_sent == 0
        assert sender.sent == []

    def test_guest_with_no_club_chosen_gets_nothing(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("guest")
        goal(match, match.home_team, 12)
        live(match)

        notice = notify(changes(match))

        assert notice is not None and notice.goals_sent == 0
        assert sender.sent == []


@pytest.mark.django_db
class TestStartAndEnd:
    def test_kick_off_reaches_the_fans_of_both_clubs(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("home-fan", user=make_fan("one", match.home_team))
        make_device("away-fan", user=make_fan("two", match.away_team))
        match.status = Match.Status.LIVE

        notice = notify(changes(match, status_before=Match.Status.SCHEDULED))

        assert notice is not None and notice.status_sent == 2
        assert {message.title for message in sender.sent} == {"Матч басталды"}

    def test_full_time_names_the_final_score(self, match: Match, sender: RecordingSender) -> None:
        make_device("fan", user=make_fan("one", match.home_team))
        match.home_score, match.away_score = 2, 1

        notify(changes(match, status_before=Match.Status.LIVE))

        assert sender.sent[0].title == "Матч бітті"
        assert sender.sent[0].body == "Жеңіс 2:1 Ақтөбе"

    def test_halftime_is_not_an_event(self, match: Match, sender: RecordingSender) -> None:
        """Перерыв — часть игры, а не её начало или конец: `LIVE_STATUSES` включает оба."""
        make_device("fan", user=make_fan("one", match.home_team))
        match.status = Match.Status.HALFTIME

        assert notify(changes(match, status_before=Match.Status.LIVE)) is None

    def test_postponed_match_is_not_full_time(self, match: Match, sender: RecordingSender) -> None:
        """Перенос и техническое поражение — отсутствие игры, о них рассказывает календарь."""
        make_device("fan", user=make_fan("one", match.home_team))
        match.status = Match.Status.POSTPONED

        assert notify(changes(match, status_before=Match.Status.SCHEDULED)) is None

    def test_first_load_of_a_running_match_is_not_a_kick_off(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Перепарс сезона и `seed_mock` не объявляют начало матча, который идёт второй час."""
        make_device("fan", user=make_fan("one", match.home_team))
        match.status = Match.Status.LIVE

        assert notify(changes(match, status_before=None)) is None

    def test_stranger_match_stays_silent(self, match: Match, sender: RecordingSender) -> None:
        """Решение kickoff 5: матч, который человеку никак не свой, пуша не даёт."""
        other = Team.objects.create(name_kk="Тобыл", name_ru="Тобол", city="Костанай")
        make_device("fan", user=make_fan("one", other))
        match.status = Match.Status.LIVE

        notice = notify(changes(match, status_before=Match.Status.SCHEDULED))

        # Повод есть — начало матча, — а адресата нет: пуш не уходит никому.
        assert notice is not None and notice.status_sent == 0
        assert sender.sent == []

    def test_squad_owner_hears_about_the_match_of_their_players(
        self,
        match: Match,
        series: Any,
        fantasy_round: FantasyRound,
        sender: RecordingSender,
    ) -> None:
        """Фэнтези-игрок без любимого клуба узнаёт о матче, где играют его игроки.

        Половина смысла категории: «мой матч» — это и матч моих игроков, а фэнтези — ядро
        продукта, и оставить его владельца без пуша значило бы обслужить только болельщика.
        """
        owner = make_fan("owner", None)
        make_device("owner-phone", user=owner)
        player = Player.objects.create(
            first_name="Игрок", last_name="Состава", jersey_number=9, team=match.home_team
        )
        fantasy_team = FantasyTeam.objects.create(user=owner, series=series, name="Құрам")
        FantasySquad.objects.create(
            team=fantasy_team, round=fantasy_round, player=player, is_starter=True
        )
        FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
        match.status = Match.Status.LIVE

        notice = notify(changes(match, status_before=Match.Status.SCHEDULED))

        assert notice is not None and notice.status_sent == 1
        assert [message.token for message in sender.sent] == ["owner-phone"]


@pytest.mark.django_db
class TestLineups:
    def test_announced_when_both_clubs_are_in(self, match: Match, sender: RecordingSender) -> None:
        make_device("fan", user=make_fan("one", match.home_team))

        notice = notify(changes(match, lineup_teams_before=0, lineup_teams_after=2))

        assert notice is not None and notice.lineups_sent == 1
        assert sender.sent[0].title == "Құрамдар жарияланды"
        assert sender.sent[0].body == "Жеңіс — Ақтөбе"

    def test_one_club_alone_is_not_an_announcement(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Источник вправе отдать заявку одного клуба: объявление половины — пуш ни о чём."""
        make_device("fan", user=make_fan("one", match.home_team))

        assert notify(changes(match, lineup_teams_before=0, lineup_teams_after=1)) is None

    def test_second_club_completes_the_announcement(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("fan", user=make_fan("one", match.home_team))

        notice = notify(changes(match, lineup_teams_before=1, lineup_teams_after=2))

        assert notice is not None and notice.lineups_sent == 1

    def test_repeat_pass_does_not_repeat_the_announcement(
        self, match: Match, sender: RecordingSender
    ) -> None:
        make_device("fan", user=make_fan("one", match.home_team))

        assert notify(changes(match, lineup_teams_before=2, lineup_teams_after=2)) is None


@pytest.mark.django_db
class TestDeviceLanguage:
    def test_club_names_follow_the_language_of_the_device(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Русскому устройству не приходит «Гол: Жеңіс».

        Справочник держит явные `name_kk / name_ru / name_en` (§6.1) ровно для этого, а текст
        собирается на языке устройства — значит и название клуба обязано быть его.
        """
        fan = make_fan("one", match.home_team)
        make_device("kk-phone", user=fan, language="kk")
        Device.objects.create(
            push_token="ru-phone",
            platform=Device.Platform.IOS,
            user=fan,
            language="ru",
        )
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        by_token = {message.token: message for message in sender.sent}
        assert by_token["kk-phone"].title == "Гол: Жеңіс"
        assert by_token["ru-phone"].title == "Гол: Женис"
        assert by_token["ru-phone"].body == "Женис 1:0 Актобе"

    def test_missing_translation_falls_back_to_russian(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Английского названия у клуба может не быть — как и у `models_base.localized_name`."""
        match.home_team.name_en = ""
        match.home_team.save(update_fields=["name_en"])
        make_device("en-phone", user=make_fan("one", match.home_team), language="en")
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        assert sender.sent[0].title == "Goal: Женис"


@pytest.mark.django_db
class TestToggles:
    def test_disabled_category_is_not_delivered(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Критерий этапа: выключенная категория не уходит ни одним пушем."""
        make_device(
            "fan",
            user=make_fan("one", match.home_team),
            push_settings={PushCategory.FAVORITE_TEAM_GOALS: False},
        )
        goal(match, match.home_team, 12)
        live(match)

        notice = notify(changes(match))

        assert notice is not None and notice.goals_sent == 0
        assert sender.sent == []

    def test_start_and_lineups_share_one_toggle(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Старт и конец — одна категория, составы — другая: §2.4 разводит их тумблерами."""
        make_device(
            "fan",
            user=make_fan("one", match.home_team),
            push_settings={PushCategory.MATCH_START_END: False},
        )
        match.status = Match.Status.LIVE

        notice = notify(
            changes(
                match,
                status_before=Match.Status.SCHEDULED,
                lineup_teams_before=1,
                lineup_teams_after=2,
            )
        )

        assert notice is not None
        assert notice.status_sent == 0
        assert notice.lineups_sent == 1


@pytest.mark.django_db
class TestBatch:
    def test_a_pass_without_news_creates_no_channel(
        self, match: Match, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Проход календаря не должен трогать service account ради матчей без поводов.

        Иначе ненастроенный FCM ронял бы саму синхронизацию: канал читает ключ в конструкторе.
        """

        def refuse() -> None:
            raise AssertionError("канал создан ради прохода без поводов")

        monkeypatch.setattr(notifications, "get_push_sender", refuse)

        assert notifications.notify_match_changes_many([changes(match)]) == []

    def test_one_channel_serves_the_whole_pass(
        self,
        match: Match,
        tournament: Any,
        sender: RecordingSender,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """В туре восемь матчей, и каждый заново брал бы access-токен у Google."""
        created = 0

        def count() -> RecordingSender:
            nonlocal created
            created += 1
            return sender

        monkeypatch.setattr(notifications, "get_push_sender", count)
        make_device("fan", user=make_fan("one", match.home_team))
        second = Match.objects.create(
            tournament=tournament,
            season=2026,
            round=23,
            home_team=match.home_team,
            away_team=Team.objects.create(name_kk="Тобыл", name_ru="Тобол", city="Костанай"),
            status=Match.Status.LIVE,
        )
        match.status = Match.Status.LIVE

        notices = notifications.notify_match_changes_many(
            [
                changes(match, status_before=Match.Status.SCHEDULED),
                changes(second, status_before=Match.Status.SCHEDULED),
            ]
        )

        assert len(notices) == 2
        assert created == 1


@pytest.mark.django_db
class TestJournal:
    def test_the_journal_remembers_the_score_not_the_event(
        self, match: Match, sender: RecordingSender
    ) -> None:
        """Ключ читается человеком: по нему разбирают спор «почему пуш не пришёл»."""
        make_device("fan", user=make_fan("one", match.home_team))
        goal(match, match.home_team, 12)
        live(match)

        notify(changes(match))

        assert PushDelivery.objects.get().dedup_key == (
            f"favorite_team_goal:match:{match.pk}:score:1-0"
        )

    def test_lineup_rows_are_not_what_makes_the_announcement(
        self, match: Match, squad: Any, sender: RecordingSender
    ) -> None:
        """Объявление решает отчёт прохода, а не число строк заявки в базе.

        Строки к этому моменту уже записаны — «их не было» после записи неотличимо от «были
        всегда», и ровно поэтому счёт клубов до и после несёт отчёт.
        """
        make_device("fan", user=make_fan("one", match.home_team))
        squad.add(match.home_team, Player.Position.FORWARD)
        squad.add(match.away_team, Player.Position.DEFENDER)
        assert Lineup.objects.filter(match=match).count() == 2

        assert notify(changes(match, lineup_teams_before=2, lineup_teams_after=2)) is None
