"""Боевой канал: FCM HTTP v1 своими руками, без `firebase-admin` и `google-auth`.

Почему без библиотеки (§11 — не добавлять зависимость, если задача решается своим кодом):
`firebase-admin` притащил бы `google-api-core`, `google-auth` и grpc ради двух POST-запросов, а
всё, что нужно для доступа, в проекте уже есть — `PyJWT` и `cryptography` стоят с недели 5
(`requirements/base.txt:10-11`). Прецеденты в репозитории: `apps/accounts/apple.py` разбирает и
проверяет JWT руками, `config/alerts.py` ходит во внешний HTTP-канал на `httpx`.

Как получается доступ. Service account подписывает своим приватным ключом JWT (RS256) с областью
`firebase.messaging`, обменивает его в Google на access-токен и ходит с ним в
`messages:send`. Токен живёт час, поэтому кешируется на 55 минут — иначе каждый пуш стоил бы
двух запросов вместо одного, а в день тура пушей тысячи.

Что в лог не попадает НИКОГДА: push-токен устройства, подписанный JWT, access-токен и тело
ответа token-эндпоинта. Пуш-токен — идентификатор устройства человека (политика PII этапа 2), а
access-токен даёт право рассылать пуши всем нашим пользователям от нашего имени. По той же
причине здесь нет `raise_for_status()` с трейсбеком: `httpx` кладёт в текст ошибки URL, а
`response.text` — тело.
"""

import json
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import jwt
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured

from apps.devices.push.base import (
    PushMessage,
    PushRejectedError,
    PushSender,
    PushTokenInvalidError,
    PushUnavailableError,
)

logger = logging.getLogger(__name__)

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
JWT_BEARER = "urn:ietf:params:oauth:grant-type:jwt-bearer"

REQUEST_TIMEOUT_SEC = 10.0
# Access-токен Google выдаёт на час. Кешируем на 55 минут: запас закрывает и расхождение часов
# между нами и Google, и время в очереди Celery между получением токена и отправкой.
ACCESS_TOKEN_TTL_SEC = 3300
ACCESS_TOKEN_CACHE_KEY = "qfl:fcm:access-token"

# Коды FCM, означающие «получателя больше нет». `INVALID_ARGUMENT` здесь намеренно НЕТ: он
# приходит и на кривой payload, то есть на нашу собственную ошибку, и гасить из-за неё устройства
# значило бы одним неверным полем отписать от пушей всех живых пользователей.
DEAD_TOKEN_CODES = frozenset({"UNREGISTERED"})
# Исходы, при которых повторить имеет смысл: очередь FCM, перегрузка, сетевой сбой.
RETRIABLE_CODES = frozenset({"UNAVAILABLE", "INTERNAL", "QUOTA_EXCEEDED"})


@dataclass(frozen=True, slots=True)
class ServiceAccount:
    """Три поля из JSON service account, которые нужны для доступа к FCM."""

    project_id: str
    client_email: str
    private_key: str


def load_service_account(path: str | None = None) -> ServiceAccount:
    """Прочитать service account с диска.

    Файлом, а не набором переменных окружения: приватный ключ — это многострочный PEM, и в
    `.env` он живёт с экранированными переводами строк, которые ломаются молча. Файл монтируется
    секретом при деплое (неделя 8) и в репозиторий не попадает (§11).
    """
    resolved = path or settings.QFL_FCM_CREDENTIALS_FILE
    if not resolved:
        raise ImproperlyConfigured(
            "QFL_FCM_CREDENTIALS_FILE не задан: боевая отправка пушей невозможна. "
            "Нужен JSON service account того же проекта Firebase, что и google-services.json."
        )

    try:
        raw: dict[str, Any] = json.loads(Path(resolved).read_text(encoding="utf-8"))
    except OSError as error:
        raise ImproperlyConfigured(
            f"QFL_FCM_CREDENTIALS_FILE={resolved!r} не читается: {type(error).__name__}"
        ) from None
    except ValueError:
        raise ImproperlyConfigured(
            f"QFL_FCM_CREDENTIALS_FILE={resolved!r} — не JSON service account"
        ) from None

    missing = [key for key in ("project_id", "client_email", "private_key") if not raw.get(key)]
    if missing:
        raise ImproperlyConfigured(
            f"В service account {resolved!r} нет полей: {', '.join(missing)}"
        )

    return ServiceAccount(
        project_id=str(raw["project_id"]),
        client_email=str(raw["client_email"]),
        private_key=str(raw["private_key"]),
    )


class FcmPushSender(PushSender):
    code = "fcm"

    def __init__(self, service_account: ServiceAccount | None = None) -> None:
        # Ключ читается при создании канала, а не при каждой отправке: рассылка тура создаёт
        # канал один раз и шлёт им тысячи сообщений (`delivery.deliver`).
        self._account = service_account or load_service_account()

    def send(self, message: PushMessage) -> None:
        response = self._post(
            SEND_URL.format(project_id=self._account.project_id),
            json={"message": self._payload(message)},
            headers={"Authorization": f"Bearer {self._access_token()}"},
        )
        if response.status_code < 400:
            return

        error_code = _error_code(response)
        if error_code in DEAD_TOKEN_CODES or response.status_code == 404:
            raise PushTokenInvalidError(error_code or "NOT_FOUND")
        if error_code in RETRIABLE_CODES or response.status_code >= 500:
            raise PushUnavailableError(error_code or f"HTTP {response.status_code}")
        raise PushRejectedError(error_code or f"HTTP {response.status_code}")

    def _payload(self, message: PushMessage) -> dict[str, Any]:
        """Сообщение в форме HTTP v1.

        `notification` с готовым текстом — не дублирование `data`, а условие того, что пуш
        виден в закрытом приложении: там нотификацию рисует система (решение kickoff 3).
        `data` несёт диплинк и код события — их читает уже наш код, когда человек нажал.
        """
        priority = "high" if message.urgent else "normal"
        android: dict[str, Any] = {"priority": priority}
        if message.channel_id:
            android["notification"] = {"channel_id": message.channel_id}
        return {
            "token": message.token,
            "notification": {"title": message.title, "body": message.body},
            "data": message.data,
            "android": android,
            # `apns-priority: 10` — доставить сразу, `5` — можно придержать ради батареи.
            # Без `aps.sound` iOS показывает пуш беззвучно; на Android звук задаёт канал,
            # и оба наших канала звучат — звук здесь у всех пушей, как там.
            "apns": {
                "headers": {"apns-priority": "10" if message.urgent else "5"},
                "payload": {"aps": {"sound": "default"}},
            },
        }

    def _access_token(self) -> str:
        cached = cache.get(ACCESS_TOKEN_CACHE_KEY)
        if cached:
            return str(cached)

        response = self._post(
            TOKEN_URL,
            data={"grant_type": JWT_BEARER, "assertion": self._assertion()},
            headers={},
        )
        if response.status_code >= 400:
            # Тело ответа не логируем: при частичном успехе в нём лежит сам токен.
            raise PushRejectedError(
                f"Google не выдал access-токен для FCM: HTTP {response.status_code}"
            )

        try:
            granted = response.json()
            token = str(granted["access_token"])
            expires_in = int(granted.get("expires_in", ACCESS_TOKEN_TTL_SEC))
        except (ValueError, KeyError, TypeError):
            raise PushRejectedError("Ответ token-эндпоинта Google не разобран") from None

        # Минута запаса на дорогу до FCM: токен, истекающий в полёте, дал бы 401 на пуше.
        cache.set(ACCESS_TOKEN_CACHE_KEY, token, min(expires_in - 60, ACCESS_TOKEN_TTL_SEC))
        return token

    def _assertion(self) -> str:
        issued_at = int(time.time())
        return jwt.encode(
            {
                "iss": self._account.client_email,
                "scope": SCOPE,
                "aud": TOKEN_URL,
                "iat": issued_at,
                "exp": issued_at + 3600,
            },
            self._account.private_key,
            algorithm="RS256",
        )

    def _post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        json: dict[str, Any] | None = None,
        data: dict[str, str] | None = None,
    ) -> httpx.Response:
        try:
            return httpx.post(
                url, json=json, data=data, headers=headers, timeout=REQUEST_TIMEOUT_SEC
            )
        except httpx.HTTPError as error:
            # Ни объект ошибки, ни трейсбек: `httpx` кладёт в сообщение полный URL, а в URL
            # отправки — идентификатор проекта; тип исключения говорит ровно столько, сколько
            # нужно, чтобы отличить таймаут от отказа DNS.
            raise PushUnavailableError(type(error).__name__) from None


def _error_code(response: httpx.Response) -> str:
    """Код ошибки FCM из тела ответа. Пустая строка — тело не разобрано.

    Тело не логируется целиком: в ответе на отправку FCM повторяет присланный токен.
    """
    try:
        error: dict[str, Any] = response.json().get("error", {})
    except ValueError:
        return ""

    for detail in error.get("details", []):
        if isinstance(detail, dict) and detail.get("errorCode"):
            return str(detail["errorCode"])
    return str(error.get("status", ""))
