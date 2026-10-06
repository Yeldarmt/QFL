"""Алерты §11: без токена задача не падает, разные причины различимы."""

import logging

import httpx
import pytest
import respx
from django.conf import settings
from pytest_django.fixtures import SettingsWrapper

from apps.ingest.alerts import AlertKind, send_alert
from config.alerts import TELEGRAM_API


def test_without_token_alert_goes_to_log_only(settings: SettingsWrapper) -> None:
    """Отсутствие канала доставки не должно останавливать синхронизацию данных."""
    settings.TELEGRAM_ALERT_BOT_TOKEN = ""
    settings.TELEGRAM_ALERT_CHAT_ID = ""

    assert send_alert(AlertKind.EMPTY_DATA, "таблица пуста") is False


@respx.mock
def test_alert_is_sent_to_telegram(settings: SettingsWrapper) -> None:
    settings.TELEGRAM_ALERT_BOT_TOKEN = "test-token"
    settings.TELEGRAM_ALERT_CHAT_ID = "-100500"
    route = respx.post(f"{TELEGRAM_API}/bottest-token/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )

    assert (
        send_alert(AlertKind.STRUCTURE_CHANGED, "маркер не найден", context={"task": "x"}) is True
    )
    assert route.call_count == 1
    body = route.calls[0].request.content.decode()
    assert "структура источника изменилась" in body
    assert "task=x" in body


@respx.mock
def test_telegram_failure_does_not_break_task(settings: SettingsWrapper) -> None:
    """Падение доставки алерта не превращается в падение ingest."""
    settings.TELEGRAM_ALERT_BOT_TOKEN = "test-token"
    settings.TELEGRAM_ALERT_CHAT_ID = "-100500"
    respx.post(f"{TELEGRAM_API}/bottest-token/sendMessage").mock(
        side_effect=httpx.ConnectError("нет сети")
    )

    assert send_alert(AlertKind.SOURCE_UNAVAILABLE, "источник лежит") is False


def test_telegram_rejection_does_not_leak_token(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Токен бота не должен попадать в логи ни при какой ошибке доставки.

    Находка security-review W2: `httpx` кладёт в сообщение `HTTPStatusError` полный URL,
    а токен лежит в его пути. Логирование самой ошибки печатало боевой токен в stdout
    при первом же 401 или 429 — то есть именно тогда, когда логи читают.
    """
    token = "1234567:SECRET-TOKEN-VALUE"  # тестовое значение, не секрет
    monkeypatch.setattr(settings, "TELEGRAM_ALERT_BOT_TOKEN", token, raising=False)
    monkeypatch.setattr(settings, "TELEGRAM_ALERT_CHAT_ID", "-100500", raising=False)

    def reject(*args: object, **kwargs: object) -> httpx.Response:
        request = httpx.Request("POST", f"https://api.telegram.org/bot{token}/sendMessage")
        return httpx.Response(401, request=request, json={"description": "Unauthorized"})

    monkeypatch.setattr(httpx, "post", reject)

    with caplog.at_level(logging.DEBUG):
        assert send_alert(AlertKind.STRUCTURE_CHANGED, "маркер X") is False

    assert token not in caplog.text
    assert "SECRET-TOKEN-VALUE" not in caplog.text
    assert "401" in caplog.text


@respx.mock
def test_delivered_alert_does_not_leak_token(
    settings: SettingsWrapper, caplog: pytest.LogCaptureFixture
) -> None:
    """Успешная отправка тоже не пишет токен: строку запроса с полным URL печатает сама httpx.

    Найдено на user-review этапа 4 недели 13: с корневым логгером на INFO каждый доставленный
    алерт клал боевой токен в `docker logs` воркера. Закрыто уровнем логгера `httpx` в
    `LOGGING`, поэтому тест идёт через настоящий клиент httpx (respx подменяет только сеть).
    """
    token = "1234567:SECRET-TOKEN-VALUE"  # тестовое значение, не секрет
    settings.TELEGRAM_ALERT_BOT_TOKEN = token
    settings.TELEGRAM_ALERT_CHAT_ID = "-100500"
    respx.post(f"{TELEGRAM_API}/bot{token}/sendMessage").mock(
        return_value=httpx.Response(200, json={"ok": True})
    )

    with caplog.at_level(logging.INFO):
        assert send_alert(AlertKind.STRUCTURE_CHANGED, "маркер X") is True

    assert "SECRET-TOKEN-VALUE" not in caplog.text
