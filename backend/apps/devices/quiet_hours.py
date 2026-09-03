"""Тихие часы устройства (§2.4, §6.4).

Проверка на бэкенде и по таймзоне УСТРОЙСТВА, как требует §6.4: сервер живёт в Asia/Almaty, а
человек в поездке — нет, и «не буди меня с 23:00» это про его ночь, а не про нашу.

Что делает НЕ этот модуль: срочность. `deadline_1h` пробивает тишину, и решает это реестр
категорий (`push_categories.is_urgent`), а не проверка времени, — иначе правило «что важнее
тишины» жило бы в двух местах.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings

from apps.devices.models import Device

logger = logging.getLogger(__name__)


def is_quiet(device: Device, moment: datetime) -> bool:
    """Попадает ли `moment` в тихие часы устройства.

    Половина настройки окна не образует: одно поле без второго — это «начало есть, конца нет», и
    считать такое сутками тишины значило бы погасить человеку пуши насовсем из-за недозаполненной
    формы. Совпадение границ (`23:00`–`23:00`) — нулевое окно по той же причине: «молчать
    круглосуточно» выражается тумблерами категорий, а не тихими часами.
    """
    start = device.quiet_hours_start
    end = device.quiet_hours_end
    if start is None or end is None or start == end:
        return False

    local = moment.astimezone(_zone(device)).time()
    if start < end:
        return start <= local < end
    # Окно через полночь (22:00–08:00) — обычный случай, а не краевой.
    return local >= start or local < end


def _zone(device: Device) -> ZoneInfo:
    """Таймзона устройства; при неизвестном имени — серверная.

    Значение приходит от клиента строкой, то есть переживёт и опечатку, и переименование зоны в
    tzdata. Отказ отправлять был бы хуже: человек остался бы без пушей из-за поля, которого он не
    заполнял руками. Асимметрия осознанная — ошибиться в границе окна дешевле, чем промолчать.
    """
    try:
        return ZoneInfo(device.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        logger.warning(
            "Устройство %s: неизвестная таймзона %r, тихие часы считаются по %s",
            device.pk,
            device.timezone,
            settings.TIME_ZONE,
        )
        return ZoneInfo(settings.TIME_ZONE)
