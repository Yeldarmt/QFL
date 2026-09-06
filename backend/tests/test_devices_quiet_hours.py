"""Тихие часы устройства: окно, полночь, таймзона, недозаполненная настройка (§6.4).

Ошибка здесь двусторонняя и обе стороны плохи: лишний пуш будит человека ночью, пропущенный —
отнимает у него тур. Поэтому границы окна проверяются буквально, а не «примерно».
"""

from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

import pytest

from apps.devices import quiet_hours
from apps.devices.models import Device


def device(start: time | None, end: time | None, timezone_name: str = "Asia/Almaty") -> Device:
    """Устройство без записи в БД: проверка времени в базу не ходит."""
    return Device(
        push_token="fcm-token-aaa",
        platform=Device.Platform.ANDROID,
        timezone=timezone_name,
        quiet_hours_start=start,
        quiet_hours_end=end,
    )


def almaty(hour: int, minute: int = 0) -> datetime:
    """Момент, заданный по Алматы, но переданный в UTC — так он и приходит из `timezone.now()`.

    Именно в UTC: проверка обязана сама привести момент к зоне устройства, а получив время уже в
    нужной зоне, тест не заметил бы, если бы она этого не делала.
    """
    return datetime(2026, 9, 3, hour, minute, tzinfo=ZoneInfo("Asia/Almaty")).astimezone(UTC)


class TestWindow:
    def test_night_window_across_midnight(self) -> None:
        """22:00–08:00 — обычный случай настройки, а не краевой."""
        night = device(time(22, 0), time(8, 0))

        assert quiet_hours.is_quiet(night, almaty(23, 30)) is True
        assert quiet_hours.is_quiet(night, almaty(3)) is True
        assert quiet_hours.is_quiet(night, almaty(12)) is False

    def test_window_inside_one_day(self) -> None:
        """Днём человек на работе — окно без перехода через полночь тоже допустимо."""
        workday = device(time(9, 0), time(18, 0))

        assert quiet_hours.is_quiet(workday, almaty(10)) is True
        assert quiet_hours.is_quiet(workday, almaty(20)) is False

    def test_boundaries_are_inclusive_at_the_start_and_open_at_the_end(self) -> None:
        """Начало включено, конец нет: иначе в 08:00 пуш и уходил бы, и не уходил."""
        night = device(time(22, 0), time(8, 0))

        assert quiet_hours.is_quiet(night, almaty(22, 0)) is True
        assert quiet_hours.is_quiet(night, almaty(8, 0)) is False


class TestTimezone:
    def test_window_is_counted_in_the_timezone_of_the_device(self) -> None:
        """§6.4 требует таймзоны УСТРОЙСТВА: у человека в Лиссабоне ночь не по Алматы.

        Один и тот же момент попадает в тишину алматинского телефона и не попадает в тишину
        лиссабонского — 23:30 в Алматы это 19:30 в Лиссабоне.
        """
        moment = almaty(23, 30)

        assert quiet_hours.is_quiet(device(time(22, 0), time(8, 0)), moment) is True
        assert (
            quiet_hours.is_quiet(
                device(time(22, 0), time(8, 0), timezone_name="Europe/Lisbon"), moment
            )
            is False
        )

    def test_unknown_timezone_falls_back_to_the_server_one(self) -> None:
        """Клиент присылает зону строкой — опечатка не должна лишать человека пушей вовсе."""
        broken = device(time(22, 0), time(8, 0), timezone_name="Asia/Almatty")

        assert quiet_hours.is_quiet(broken, almaty(23, 30)) is True


class TestHalfConfigured:
    @pytest.mark.parametrize(
        ("start", "end"),
        [(time(22, 0), None), (None, time(8, 0)), (None, None)],
    )
    def test_half_a_window_is_no_window(self, start: time | None, end: time | None) -> None:
        """«Начало есть, конца нет» — недозаполненная форма, а не сутки тишины."""
        assert quiet_hours.is_quiet(device(start, end), almaty(23, 30)) is False

    def test_equal_bounds_are_no_window(self) -> None:
        """Круглосуточная тишина выражается тумблерами категорий, а не нулевым окном."""
        assert quiet_hours.is_quiet(device(time(22, 0), time(22, 0)), almaty(22, 0)) is False
