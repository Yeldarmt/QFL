"""Консольный поставщик: код уезжает в лог, а не абоненту.

Реализация для разработки и тестов. Живёт в репозитории постоянно, а не «до появления
боевого»: без неё поднять окружение с нуля нельзя без чужого платного ключа, а значит и
новый разработчик, и CI упирались бы в §12.
"""

import logging

from apps.accounts.sms.base import SmsProvider

logger = logging.getLogger(__name__)


class ConsoleSmsProvider(SmsProvider):
    code = "console"

    def send(self, phone: str, text: str) -> None:
        # Уровень WARNING, а не INFO: в `make logs` строка обязана быть видна без поиска —
        # ради неё сюда и смотрят.
        logger.warning("SMS %s: %s", phone, text)
