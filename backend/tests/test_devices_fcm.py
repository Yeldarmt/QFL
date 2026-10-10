"""Боевой канал FCM: доступ по service account, форма сообщения, разбор отказов.

Своя реализация вместо `firebase-admin` (§11, решение kickoff 5) означает, что за корректность
доступа отвечаем мы, — поэтому здесь проверяется то, что библиотека делала бы за нас: клеймы
подписанного JWT, кеш access-токена, отличие «токен мёртв» от «мы прислали кривой payload» и
отсутствие секретов в логах.

Сеть не трогается: `respx` подменяет и token-эндпоинт Google, и `messages:send`.
"""

import json
import logging
from pathlib import Path
from typing import Any

import httpx
import jwt
import pytest
import respx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.core.exceptions import ImproperlyConfigured

from apps.devices.push.base import (
    PushMessage,
    PushRejectedError,
    PushTokenInvalidError,
    PushUnavailableError,
)
from apps.devices.push.fcm import (
    SCOPE,
    TOKEN_URL,
    FcmPushSender,
    ServiceAccount,
    load_service_account,
)
from apps.devices.push_categories import ANDROID_CHANNELS, PushCategory, android_channel

PROJECT = "qfl-fantasy"
SEND_URL = f"https://fcm.googleapis.com/v1/projects/{PROJECT}/messages:send"
PUSH_TOKEN = "fcm-token-of-a-real-phone"

MESSAGE = PushMessage(
    token=PUSH_TOKEN,
    title="12-тур: 1 сағат қалды",
    body="Дедлайннан кейін құрам бекітіледі.",
    data={"event": "deadline_1h_set", "link": "qfl://fantasy/team"},
    urgent=True,
)


@pytest.fixture(scope="module")
def private_key() -> str:
    """Ключ генерируется один раз на модуль: RSA-2048 дорог, а тестам нужна только подпись."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()


@pytest.fixture
def account(private_key: str) -> ServiceAccount:
    return ServiceAccount(
        project_id=PROJECT,
        client_email="pusher@qfl-fantasy.iam.gserviceaccount.com",
        private_key=private_key,
    )


@pytest.fixture
def sender(account: ServiceAccount) -> FcmPushSender:
    return FcmPushSender(account)


def mock_token(access_token: str = "ya29.access", expires_in: int = 3600) -> respx.Route:
    return respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(
            200, json={"access_token": access_token, "expires_in": expires_in}
        )
    )


class TestServiceAccount:
    def test_credentials_are_read_from_the_file(self, tmp_path: Path, private_key: str) -> None:
        path = tmp_path / "service-account.json"
        path.write_text(
            json.dumps(
                {
                    "project_id": PROJECT,
                    "client_email": "pusher@example.iam.gserviceaccount.com",
                    "private_key": private_key,
                }
            )
        )

        loaded = load_service_account(str(path))

        assert loaded.project_id == PROJECT

    def test_missing_setting_says_what_to_do(self, settings: Any) -> None:
        """Неделя 8 приносит ключ; до неё отказ обязан объяснять, чего не хватает."""
        settings.QFL_FCM_CREDENTIALS_FILE = ""
        with pytest.raises(ImproperlyConfigured, match="QFL_FCM_CREDENTIALS_FILE"):
            load_service_account()

    def test_unreadable_file_is_a_configuration_error(self, tmp_path: Path) -> None:
        with pytest.raises(ImproperlyConfigured):
            load_service_account(str(tmp_path / "нет-такого.json"))

    def test_json_without_the_key_is_a_configuration_error(self, tmp_path: Path) -> None:
        """Половина service account хуже его отсутствия: ошибка вылезла бы на первом пуше."""
        path = tmp_path / "half.json"
        path.write_text(json.dumps({"project_id": PROJECT}))

        with pytest.raises(ImproperlyConfigured, match="client_email"):
            load_service_account(str(path))


class TestAccess:
    @respx.mock
    def test_assertion_asks_google_for_the_messaging_scope(
        self, sender: FcmPushSender, private_key: str
    ) -> None:
        """JWT собираем сами, поэтому клеймы проверяются буквально: ошибка в `aud` или `scope`
        даёт отказ Google, который в логах виден только как «HTTP 400»."""
        route = mock_token()
        respx.post(SEND_URL).mock(return_value=httpx.Response(200, json={"name": "projects/x"}))

        sender.send(MESSAGE)

        assertion = dict(httpx.QueryParams(route.calls[0].request.content.decode()))["assertion"]
        claims = jwt.decode(assertion, options={"verify_signature": False})
        assert claims["scope"] == SCOPE
        assert claims["aud"] == TOKEN_URL
        assert claims["iss"] == "pusher@qfl-fantasy.iam.gserviceaccount.com"
        assert claims["exp"] > claims["iat"]

    @respx.mock
    def test_access_token_is_reused_between_messages(self, sender: FcmPushSender) -> None:
        """Токен живёт час. Без кеша каждый пуш стоил бы двух запросов вместо одного, а в день
        тура пушей тысячи."""
        token_route = mock_token()
        respx.post(SEND_URL).mock(return_value=httpx.Response(200, json={"name": "projects/x"}))

        sender.send(MESSAGE)
        sender.send(MESSAGE)

        assert token_route.call_count == 1

    @respx.mock
    def test_message_goes_with_the_bearer_token(self, sender: FcmPushSender) -> None:
        mock_token(access_token="ya29.secret")
        send_route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(MESSAGE)

        assert send_route.calls[0].request.headers["Authorization"] == "Bearer ya29.secret"

    @respx.mock
    def test_refused_access_does_not_leak_the_response_body(
        self, sender: FcmPushSender, caplog: pytest.LogCaptureFixture
    ) -> None:
        """В ответе token-эндпоинта при частичном успехе лежит сам токен — в лог он не идёт."""
        respx.post(TOKEN_URL).mock(
            return_value=httpx.Response(400, json={"error": "invalid_grant", "secret": "ya29.x"})
        )

        with caplog.at_level(logging.DEBUG), pytest.raises(PushRejectedError):
            sender.send(MESSAGE)

        assert "ya29.x" not in caplog.text


class TestMessageShape:
    @respx.mock
    def test_notification_carries_ready_text_and_data_carries_the_link(
        self, sender: FcmPushSender
    ) -> None:
        """Готовый `notification` — условие того, что пуш виден в закрытом приложении: там
        нотификацию рисует система (решение kickoff 3)."""
        mock_token()
        route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(MESSAGE)

        message = json.loads(route.calls[0].request.content)["message"]
        assert message["token"] == PUSH_TOKEN
        assert message["notification"] == {"title": MESSAGE.title, "body": MESSAGE.body}
        assert message["data"]["link"] == "qfl://fantasy/team"

    @respx.mock
    def test_urgent_push_asks_for_immediate_delivery(self, sender: FcmPushSender) -> None:
        """`deadline_1h` пробивает не только тихие часы, но и энергосбережение телефона:
        сообщение обычного приоритета FCM вправе придержать, а дедлайн ждать не будет."""
        mock_token()
        route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(MESSAGE)
        sender.send(PushMessage(token=PUSH_TOKEN, title="t", body="b", urgent=False))

        urgent = json.loads(route.calls[0].request.content)["message"]
        ordinary = json.loads(route.calls[1].request.content)["message"]
        assert urgent["android"]["priority"] == "high"
        assert urgent["apns"]["headers"]["apns-priority"] == "10"
        assert ordinary["android"]["priority"] == "normal"


    @respx.mock
    def test_ios_push_plays_the_default_sound(self, sender: FcmPushSender) -> None:
        """Без `aps.sound` iOS показывает пуш беззвучно (сухой прогон 2 этапа 6); на Android
        звук задаёт канал, и оба канала звучат — значит, звук у любого пуша."""
        mock_token()
        route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(MESSAGE)
        sender.send(PushMessage(token=PUSH_TOKEN, title="t", body="b", urgent=False))

        for call in route.calls:
            message = json.loads(call.request.content)["message"]
            assert message["apns"]["payload"]["aps"]["sound"] == "default"


class TestAndroidChannel:
    """AC-3a.11: канал уведомлений Android выбирается по категории пуша."""

    @pytest.mark.parametrize(
        ("category", "channel"),
        [
            (PushCategory.FAVORITE_TEAM_GOALS, "qfl_match"),
            (PushCategory.MATCH_START_END, "qfl_match"),
            (PushCategory.LINEUPS, "qfl_match"),
            (PushCategory.DEADLINE_24H, "qfl_fantasy"),
            (PushCategory.DEADLINE_1H, "qfl_fantasy"),
            (PushCategory.MY_PLAYERS_POINTS, "qfl_fantasy"),
        ],
    )
    @respx.mock
    def test_channel_id_follows_category(
        self, sender: FcmPushSender, category: PushCategory, channel: str
    ) -> None:
        mock_token()
        route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(
            PushMessage(token=PUSH_TOKEN, title="t", body="b", channel_id=android_channel(category))
        )

        message = json.loads(route.calls[0].request.content)["message"]
        assert message["android"]["notification"]["channel_id"] == channel
        assert message["android"]["priority"] == "normal"

    def test_every_category_has_a_channel(self) -> None:
        assert set(ANDROID_CHANNELS) == set(PushCategory.values)

    @respx.mock
    def test_no_channel_means_no_notification_block(self, sender: FcmPushSender) -> None:
        mock_token()
        route = respx.post(SEND_URL).mock(
            return_value=httpx.Response(200, json={"name": "projects/x"})
        )

        sender.send(PushMessage(token=PUSH_TOKEN, title="t", body="b"))

        message = json.loads(route.calls[0].request.content)["message"]
        assert "notification" not in message["android"]


class TestFailures:
    @respx.mock
    def test_unregistered_token_is_reported_as_dead(self, sender: FcmPushSender) -> None:
        mock_token()
        respx.post(SEND_URL).mock(
            return_value=httpx.Response(
                404,
                json={
                    "error": {
                        "status": "NOT_FOUND",
                        "details": [{"errorCode": "UNREGISTERED"}],
                    }
                },
            )
        )

        with pytest.raises(PushTokenInvalidError):
            sender.send(MESSAGE)

    @respx.mock
    def test_invalid_argument_is_not_treated_as_a_dead_token(self, sender: FcmPushSender) -> None:
        """Главный тест этого класса. `INVALID_ARGUMENT` приходит и на кривой payload, то есть
        на нашу собственную ошибку, — и приняв его за мёртвый токен, одна неверная строка кода
        отписала бы от пушей всех живых пользователей за один проход рассылки."""
        mock_token()
        respx.post(SEND_URL).mock(
            return_value=httpx.Response(
                400,
                json={
                    "error": {
                        "status": "INVALID_ARGUMENT",
                        "details": [{"errorCode": "INVALID_ARGUMENT"}],
                    }
                },
            )
        )

        with pytest.raises(PushRejectedError):
            sender.send(MESSAGE)

    @respx.mock
    def test_server_error_is_retriable(self, sender: FcmPushSender) -> None:
        mock_token()
        respx.post(SEND_URL).mock(return_value=httpx.Response(503, json={}))

        with pytest.raises(PushUnavailableError):
            sender.send(MESSAGE)

    @respx.mock
    def test_network_failure_does_not_leak_the_push_token(
        self, sender: FcmPushSender, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Push-токен — идентификатор устройства человека (политика PII этапа 2)."""
        mock_token()
        respx.post(SEND_URL).mock(side_effect=httpx.ConnectTimeout("таймаут"))

        with caplog.at_level(logging.DEBUG), pytest.raises(PushUnavailableError) as failure:
            sender.send(MESSAGE)

        assert PUSH_TOKEN not in caplog.text
        assert PUSH_TOKEN not in str(failure.value)
