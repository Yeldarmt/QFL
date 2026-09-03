"""Кому, когда и на каком языке уходит пуш: тумблеры, тихие часы, журнал, аудитория (§2.4, §6.4).

Это ядро этапа, и почти каждый тест здесь защищает решение kickoff, а не строчку кода: отправка
адресная, а не топиками; `deadline_1h` пробивает тишину, остальное отбрасывается; один пуш уходит
один раз; выход из аккаунта не гасит справочные пуши.
"""

from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalog.models import Team
from apps.devices import delivery
from apps.devices.delivery import Audience, PushRequest
from apps.devices.models import Device, PushDelivery
from apps.devices.push.base import (
    PushMessage,
    PushSender,
    PushTokenInvalidError,
    PushUnavailableError,
)
from apps.devices.push_categories import PushCategory

DEADLINE_PARAMS = {"round": 12}
GOAL_PARAMS = {
    "match_id": 88,
    "team_id": 13,
    "team": "Қайрат",
    "team_genitive": "Қайраттың",
    "score": "Қайрат 1:0 Астана",
}


class RecordingSender(PushSender):
    """Канал, который ничего не отправляет, но помнит, о чём его просили."""

    code = "recording"

    def __init__(self, error: Exception | None = None) -> None:
        self.sent: list[PushMessage] = []
        self._error = error

    def send(self, message: PushMessage) -> None:
        self.sent.append(message)
        if self._error is not None:
            raise self._error


@pytest.fixture
def sender(monkeypatch: pytest.MonkeyPatch) -> RecordingSender:
    """Подменяет канал доставки на запоминающий — сеть в тестах не трогается."""
    recording = RecordingSender()
    monkeypatch.setattr(delivery, "get_push_sender", lambda: recording)
    return recording


@pytest.fixture
def no_alerts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """Перехватывает алерты: их отправку проверяет свой тест, остальным она мешает."""
    raised: list[tuple[str, str]] = []

    def record(source: str, kind: str, message: str, **kwargs: Any) -> bool:
        raised.append((kind, message))
        return True

    monkeypatch.setattr(delivery, "send_telegram_alert", record)
    return raised


def make_user(username: str = "fan", **fields: Any) -> Any:
    return get_user_model().objects.create_user(username=username, password="x", **fields)


def make_device(
    token: str = "fcm-token-aaa",
    *,
    user: Any = None,
    language: str = "kk",
    push_settings: dict[str, bool] | None = None,
    quiet: tuple[time, time] | None = None,
    is_active: bool = True,
) -> Device:
    return Device.objects.create(
        push_token=token,
        platform=Device.Platform.ANDROID,
        user=user,
        language=language,
        push_settings=push_settings or {},
        quiet_hours_start=quiet[0] if quiet else None,
        quiet_hours_end=quiet[1] if quiet else None,
        is_active=is_active,
    )


def deadline(dedup_key: str = "deadline_1h:round:12", **audience: Any) -> PushRequest:
    return PushRequest(
        event="deadline_1h",
        dedup_key=dedup_key,
        audience=audience.pop("audience", Audience.all_devices()),
        params=DEADLINE_PARAMS,
    )


def almaty(hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 9, 3, hour, minute, tzinfo=ZoneInfo("Asia/Almaty")).astimezone(UTC)


@pytest.mark.django_db
class TestAddressing:
    """Решение kickoff 1: отправка адресная, и решение 7: кому какая категория."""

    def test_addressed_category_skips_devices_without_an_account(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Дедлайн и очки нечем адресовать гостю: у него нет фэнтези-команды."""
        make_device("guest-token")
        make_device("owner-token", user=make_user())

        report = delivery.deliver(deadline(audience=Audience.all_devices()))

        assert [message.token for message in sender.sent] == ["owner-token"]
        assert report.sent == 1

    def test_reference_category_reaches_guests(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """§2.4/§4.5: старт матча приходит и без аккаунта.

        Это и есть правило из блока подтверждений: выход из аккаунта отвязывает устройство, но
        не гасит его, — иначе выход стал бы тихой отпиской от справочных пушей.
        """
        make_device("guest-token")

        report = delivery.deliver(
            PushRequest(
                event="match_started",
                dedup_key="match_started:match:88",
                audience=Audience.all_devices(),
                params={"match_id": 88, "match": "Қайрат — Астана"},
            )
        )

        assert report.sent == 1

    def test_goal_reaches_only_the_fans_of_that_club(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        kairat = Team.objects.create(name_ru="Кайрат", name_kk="Қайрат")
        astana = Team.objects.create(name_ru="Астана", name_kk="Астана")
        make_device("kairat-fan", user=make_user("one", favorite_team=kairat))
        make_device("astana-fan", user=make_user("two", favorite_team=astana))

        delivery.deliver(
            PushRequest(
                event="favorite_team_goal",
                dedup_key="favorite_team_goal:event:8842",
                audience=Audience.fans_of(kairat.pk),
                params=GOAL_PARAMS,
            )
        )

        assert [message.token for message in sender.sent] == ["kairat-fan"]

    def test_deactivated_devices_are_not_touched(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Токен, признанный мёртвым, второй раз не пробуется — иначе FCM отвечал бы отказом
        на каждую рассылку до конца сезона."""
        make_device("dead-token", user=make_user(), is_active=False)

        assert delivery.deliver(deadline()).sent == 0

    def test_empty_audience_is_a_programming_error(self, sender: RecordingSender) -> None:
        """«Никому не адресовано» не должно молча означать «всем»."""
        with pytest.raises(ValueError, match="Аудитория"):
            delivery.deliver(PushRequest(event="deadline_1h", dedup_key="x", audience=Audience()))


@pytest.mark.django_db
class TestToggles:
    def test_disabled_category_is_not_sent(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        make_device(user=make_user(), push_settings={PushCategory.DEADLINE_1H: False})

        report = delivery.deliver(deadline())

        assert sender.sent == []
        assert report.disabled == 1

    def test_a_missing_key_means_enabled(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Хранится только то, что человек менял (`resolve_push_settings`): пустая карта — всё
        включено, иначе новая категория пришла бы выключенной всем старым устройствам."""
        make_device(user=make_user(), push_settings={PushCategory.LINEUPS: False})

        assert delivery.deliver(deadline()).sent == 1

    def test_another_category_toggle_does_not_mute_this_one(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        make_device(user=make_user(), push_settings={PushCategory.DEADLINE_24H: False})

        assert delivery.deliver(deadline()).sent == 1


@pytest.mark.django_db
class TestQuietHours:
    """Решение kickoff 2: `deadline_1h` пробивает тишину, остальное отбрасывается."""

    def test_urgent_deadline_breaks_through(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Отложить пуш за час до дедлайна некуда: к концу тишины тур уже заморожен."""
        make_device(user=make_user(), quiet=(time(22, 0), time(8, 0)))

        report = delivery.deliver(deadline(), now=almaty(23, 30))

        assert report.sent == 1
        assert sender.sent[0].urgent is True

    def test_non_urgent_push_is_dropped_in_quiet_hours(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        make_device(user=make_user(), quiet=(time(22, 0), time(8, 0)))

        report = delivery.deliver(
            PushRequest(
                event="deadline_24h",
                dedup_key="deadline_24h:round:12",
                audience=Audience.all_devices(),
                params=DEADLINE_PARAMS,
            ),
            now=almaty(23, 30),
        )

        assert sender.sent == []
        assert report.quiet_hours == 1

    def test_a_dropped_push_leaves_no_trace_and_can_be_retried(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Отброшенный в тишину `deadline_24h` возвращается сам — следующим ежечасным проходом.

        Именно поэтому отброшенная отправка НЕ пишется в журнал: запись означала бы «уже
        отправляли», и напоминание за сутки исчезло бы у всех, у кого тихие часы совпали с
        одним проходом задачи.
        """
        make_device(user=make_user(), quiet=(time(22, 0), time(8, 0)))
        request = PushRequest(
            event="deadline_24h",
            dedup_key="deadline_24h:round:12",
            audience=Audience.all_devices(),
            params=DEADLINE_PARAMS,
        )

        delivery.deliver(request, now=almaty(23, 30))
        assert PushDelivery.objects.count() == 0

        assert delivery.deliver(request, now=almaty(9, 0)).sent == 1


@pytest.mark.django_db
class TestJournal:
    """Критерий приёмки: один и тот же пуш не уходит дважды (R2)."""

    def test_the_same_push_is_not_sent_twice(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Задача §6.4 идёт ежечасно, а окно до дедлайна шире одного прохода."""
        make_device(user=make_user())

        first = delivery.deliver(deadline())
        second = delivery.deliver(deadline())

        assert (first.sent, second.sent) == (1, 0)
        assert second.duplicates == 1
        assert len(sender.sent) == 1

    def test_a_different_reason_is_a_different_push(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Корректирующий пуш §4.3 обязан прийти вторым сообщением — у него свой ключ."""
        make_device(user=make_user())

        delivery.deliver(deadline(dedup_key="deadline_1h:round:12"))
        report = delivery.deliver(deadline(dedup_key="deadline_1h:round:13"))

        assert report.sent == 1

    def test_the_journal_records_what_was_sent(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        make_device(user=make_user())

        delivery.deliver(deadline())

        record = PushDelivery.objects.get()
        assert record.status == PushDelivery.Status.SENT
        assert record.event == "deadline_1h"
        assert record.category == PushCategory.DEADLINE_1H
        assert record.sent_at is not None

    def test_an_abandoned_reservation_is_released(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Воркер, убитый между резервацией и отправкой, не должен уносить пуш с собой.

        Резервация ставится ДО обращения к FCM (иначе два воркера отправят по разу), поэтому
        смерть процесса ровно между двумя строками оставляет `pending`. Без освобождения такой
        записи журнал считал бы пуш отправленным, и человек не получил бы его никогда.
        """
        device = make_device(user=make_user())
        abandoned = PushDelivery.objects.create(
            device=device,
            category=PushCategory.DEADLINE_1H,
            event="deadline_1h",
            dedup_key="deadline_1h:round:12",
            status=PushDelivery.Status.PENDING,
        )
        PushDelivery.objects.filter(pk=abandoned.pk).update(
            created_at=timezone.now() - delivery.STALE_RESERVATION - timedelta(minutes=1)
        )

        report = delivery.deliver(deadline())

        assert report.sent == 1
        abandoned.refresh_from_db()
        assert abandoned.status == PushDelivery.Status.FAILED

    def test_a_fresh_reservation_still_blocks_a_second_send(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Обратная сторона: свежая резервация — это отправка в полёте, и второй пуш не уходит.

        Окно освобождения (5 минут) заведомо больше таймаута запроса к FCM (10 секунд), иначе
        одна медленная отправка превратилась бы в два одинаковых пуша.
        """
        device = make_device(user=make_user())
        PushDelivery.objects.create(
            device=device,
            category=PushCategory.DEADLINE_1H,
            event="deadline_1h",
            dedup_key="deadline_1h:round:12",
            status=PushDelivery.Status.PENDING,
        )

        assert delivery.deliver(deadline()).duplicates == 1
        assert sender.sent == []

    def test_a_failed_attempt_does_not_block_a_retry(
        self, monkeypatch: pytest.MonkeyPatch, no_alerts: list[tuple[str, str]]
    ) -> None:
        """FCM лежал минуту — тур ждать не будет.

        Полная уникальность в журнале превратила бы любой сетевой сбой в потерянный навсегда
        пуш, поэтому ограничение частичное: неудача остаётся историей и повтору не мешает.
        """
        make_device(user=make_user())
        broken = RecordingSender(error=PushUnavailableError("UNAVAILABLE"))
        monkeypatch.setattr(delivery, "get_push_sender", lambda: broken)

        failed = delivery.deliver(deadline())
        assert failed.failed == 1
        assert PushDelivery.objects.get().status == PushDelivery.Status.FAILED

        working = RecordingSender()
        monkeypatch.setattr(delivery, "get_push_sender", lambda: working)
        assert delivery.deliver(deadline()).sent == 1


@pytest.mark.django_db
class TestFailures:
    def test_a_dead_token_deactivates_the_device_without_an_alert(
        self, monkeypatch: pytest.MonkeyPatch, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Приложение удалили — это не авария. Алерт на каждое удаление обесценил бы чат."""
        make_device("dead-token", user=make_user())
        monkeypatch.setattr(
            delivery,
            "get_push_sender",
            lambda: RecordingSender(error=PushTokenInvalidError("UNREGISTERED")),
        )

        report = delivery.deliver(deadline())

        assert report.deactivated == 1
        assert Device.objects.get().is_active is False
        assert no_alerts == []

    def test_delivery_failure_raises_one_alert_for_the_whole_batch(
        self, monkeypatch: pytest.MonkeyPatch, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Авария FCM касается всех сразу: тысяча сообщений в чат означала бы, что следующую
        аварию там уже никто не заметит (§11 требует громкости, а не шума)."""
        for index in range(3):
            make_device(f"token-{index}", user=make_user(f"fan{index}"))
        monkeypatch.setattr(
            delivery,
            "get_push_sender",
            lambda: RecordingSender(error=PushUnavailableError("UNAVAILABLE")),
        )

        report = delivery.deliver(deadline())

        assert report.failed == 3
        assert len(no_alerts) == 1

    def test_the_task_does_not_fall_because_of_a_dead_token(
        self, monkeypatch: pytest.MonkeyPatch, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Критерий приёмки: рассылка продолжается, а не обрывается на первом отказе."""
        make_device("dead-token", user=make_user("one"))
        make_device("live-token", user=make_user("two"))
        sent: list[str] = []

        class HalfBroken(PushSender):
            code = "half-broken"

            def send(self, message: PushMessage) -> None:
                if message.token == "dead-token":
                    raise PushTokenInvalidError("UNREGISTERED")
                sent.append(message.token)

        monkeypatch.setattr(delivery, "get_push_sender", lambda: HalfBroken())

        report = delivery.deliver(deadline())

        assert sent == ["live-token"]
        assert (report.sent, report.deactivated) == (1, 1)


@pytest.mark.django_db
class TestMessage:
    def test_text_is_built_in_the_language_of_the_device(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Язык пуша — свойство устройства (решение kickoff этапа 2): у человека их два."""
        make_device("kk-token", user=make_user("one"), language="kk")
        make_device("ru-token", user=make_user("two"), language="ru")

        delivery.deliver(deadline())

        by_token = {message.token: message.title for message in sender.sent}
        assert by_token["kk-token"] == "12-тур: 1 сағат қалды"
        assert by_token["ru-token"] == "12-й тур: остался час"

    def test_payload_carries_the_deep_link_and_the_event_code(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """Диплинк и код события читает уже клиент — этап 6 и аналитика §9 (R11)."""
        make_device(user=make_user())

        delivery.deliver(deadline())

        data = sender.sent[0].data
        assert data["link"] == "qfl://fantasy"
        assert data["event"] == "deadline_1h"
        assert data["category"] == PushCategory.DEADLINE_1H
        assert data["topic"] == "fantasy_deadline"

    def test_events_without_a_topic_do_not_invent_one(
        self, sender: RecordingSender, no_alerts: list[tuple[str, str]]
    ) -> None:
        """§6.4 называет три топика; четвёртое имя было бы строкой без слушателя."""
        make_device()

        delivery.deliver(
            PushRequest(
                event="match_started",
                dedup_key="match_started:match:88",
                audience=Audience.all_devices(),
                params={"match_id": 88, "match": "Қайрат — Астана"},
            )
        )

        assert "topic" not in sender.sent[0].data
