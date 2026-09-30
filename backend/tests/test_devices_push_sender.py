"""Канал доставки пушей: выбор, консольная реализация, отказ боевого старта, проверки старта.

Firebase-проекта у недели 7 нет (`.gitignore:4-5` — секреты приносит владелец), поэтому этап
закрывается консольным каналом. Проверяется то, что делает такой обход безопасным: переключение
переменной окружения, громкая опечатка, невозможность увезти консольный канал в бой — там пуши
«уходили» бы в лог без единой ошибки в логах, а узнали бы об этом от пользователей.
"""

import importlib
import logging
import sys
from types import ModuleType
from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured
from pytest_django.fixtures import SettingsWrapper

from apps.devices.checks import (
    CONSOLE_PUSH_PROVIDER_IN_PROD,
    FCM_NOT_CONFIGURED,
    INVALID_PUSH_PROVIDER,
    check_push_config,
)
from apps.devices.push.base import PushMessage
from apps.devices.push.console import ConsolePushSender
from apps.devices.push.factory import get_push_sender
from apps.devices.push.fcm import FcmPushSender
from config.settings import base as base_settings
from config.settings.guards import DEV_ONLY_PUSH_PROVIDERS

MESSAGE = PushMessage(
    token="fcm-token-aaa",
    title="12-тур: 1 сағат қалды",
    body="Дедлайннан кейін құрам бекітіледі.",
    data={"event": "deadline_1h_set", "link": "qfl://fantasy/team"},
    urgent=True,
)


def test_channel_is_chosen_by_environment(settings: SettingsWrapper) -> None:
    settings.QFL_PUSH_PROVIDER = "console"
    assert isinstance(get_push_sender(), ConsolePushSender)


def test_unknown_channel_fails_loudly_instead_of_falling_back(settings: SettingsWrapper) -> None:
    """Опечатка не откатывается на консоль молча.

    Тихий фолбэк здесь опаснее, чем у SMS: непришедший код входа человек замечает сам и жмёт
    «отправить снова», а не пришедший пуш не замечает никто.
    """
    settings.QFL_PUSH_PROVIDER = "fcmm"
    with pytest.raises(ImproperlyConfigured):
        get_push_sender()


def test_console_channel_prints_the_whole_push(caplog: pytest.LogCaptureFixture) -> None:
    """Критерий приёмки: заголовок, текст, payload и адресат — в логе целиком.

    Смысл канала в том, чтобы разработчик видел пуш до появления Firebase, поэтому токен здесь
    печатается полностью. В бой канал не попадёт: боевые настройки с ним не поднимаются.
    """
    with caplog.at_level(logging.WARNING, logger="apps.devices.push.console"):
        ConsolePushSender().send(MESSAGE)

    printed = caplog.text
    assert MESSAGE.token in printed
    assert MESSAGE.title in printed
    assert MESSAGE.body in printed
    assert "qfl://fantasy/team" in printed
    assert "срочный" in printed


class TestStartupChecks:
    def test_unknown_channel_is_an_error(self, settings: SettingsWrapper) -> None:
        settings.QFL_PUSH_PROVIDER = "telegram"
        assert INVALID_PUSH_PROVIDER in _ids(check_push_config(None))

    def test_console_channel_outside_debug_is_an_error(self, settings: SettingsWrapper) -> None:
        settings.DEBUG = False
        settings.QFL_PUSH_PROVIDER = ConsolePushSender.code
        assert CONSOLE_PUSH_PROVIDER_IN_PROD in _ids(check_push_config(None))

    def test_console_channel_in_debug_is_fine(self, settings: SettingsWrapper) -> None:
        """Разработка на консольном канале — норма, а не повод ругаться."""
        settings.DEBUG = True
        settings.QFL_PUSH_PROVIDER = ConsolePushSender.code
        assert check_push_config(None) == []

    def test_fcm_without_credentials_is_only_a_warning(self, settings: SettingsWrapper) -> None:
        """Service account появится на неделе 8 — старт из-за него запрещать нельзя.

        Отличие от консольного канала: с `fcm` без ключа отправка падает громко, первой же
        попыткой, а с `console` она молча «работает».
        """
        settings.DEBUG = False
        settings.QFL_PUSH_PROVIDER = FcmPushSender.code
        settings.QFL_FCM_CREDENTIALS_FILE = ""

        messages = check_push_config(None)

        assert FCM_NOT_CONFIGURED in _ids(messages)
        assert [message for message in messages if message.is_serious()] == []


class TestProductionStartup:
    """`manage.py check` в бою никто не выполняет, а настройки выполняются всегда."""

    def test_console_channel_is_the_one_named_dev_only(self) -> None:
        """Список в настройках и код класса — одно и то же, иначе они разойдутся молча."""
        assert ConsolePushSender.code in DEV_ONLY_PUSH_PROVIDERS

    def test_production_does_not_start_with_the_console_channel(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Поставщик SMS здесь боевой намеренно: иначе старт отверг бы гард SMS, и тест прошёл
        # бы, ничего не проверив про пуши.
        monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", "mobizon")
        monkeypatch.setattr(base_settings, "QFL_PUSH_PROVIDER", ConsolePushSender.code)

        with pytest.raises(ImproperlyConfigured, match="QFL_PUSH_PROVIDER"):
            _reimport_production_settings()

    def test_production_starts_with_the_real_channel(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", "mobizon")
        monkeypatch.setattr(base_settings, "QFL_PUSH_PROVIDER", FcmPushSender.code)
        # С недели 13 боевые настройки требуют ещё и файловое хранилище
        # (`refuse_missing_media_storage`) — этот тест про push, гейт хранилища не должен мешать.
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ENDPOINT_URL", "http://seaweedfs:8333")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ACCESS_KEY", "key")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_SECRET_KEY", "secret")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_BUCKET", "qfl-media")

        production = _reimport_production_settings()

        # Модуль дошёл до конца — гард не сработал, боевые настройки поднялись как прежде.
        assert production.DEBUG is False


def _ids(messages: list[Any]) -> set[str]:
    return {message.id for message in messages}


def _reimport_production_settings() -> ModuleType:
    """Выполнить модуль боевых настроек заново — то же, что делает старт процесса."""
    module = sys.modules.get("config.settings.prod")
    if module is None:
        return importlib.import_module("config.settings.prod")
    return importlib.reload(module)
