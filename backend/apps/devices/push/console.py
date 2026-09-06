"""Консольный канал: пуш уезжает в лог, а не на телефон.

Живёт в репозитории постоянно, как `ConsoleSmsProvider`: Firebase-проект приносит владелец
(`google-services.json` и service account в репозиторий не кладутся, §11), а до его появления
логика тихих часов, тумблеров, журнала и текстов обязана быть проверяемой — и глазами, и тестами.

Токен получателя печатается целиком, и это осознанно: смысл канала в том, чтобы разработчик
видел, КОМУ ушёл пуш, а в боевое окружение канал не попадёт — с ним процесс не поднимается
(`config/settings/guards.py`). У боевого канала правило обратное: там токен в лог не идёт.
"""

import json
import logging

from apps.devices.push.base import PushMessage, PushSender

logger = logging.getLogger(__name__)


class ConsolePushSender(PushSender):
    code = "console"

    def send(self, message: PushMessage) -> None:
        # WARNING, а не INFO: строку ищут в `make logs` глазами, ради неё сюда и смотрят.
        logger.warning(
            "PUSH → %s%s\n  %s\n  %s\n  data: %s",
            message.token,
            " [срочный]" if message.urgent else "",
            message.title,
            message.body,
            json.dumps(message.data, ensure_ascii=False, sort_keys=True),
        )
