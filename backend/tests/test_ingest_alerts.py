"""Алерты §11: без токена задача не падает, разные причины различимы."""

import httpx
import respx
from pytest_django.fixtures import SettingsWrapper

from apps.ingest.alerts import TELEGRAM_API, AlertKind, send_alert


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
