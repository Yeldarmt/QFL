"""Абстракция поставщика SMS и проверки конфигурации входа.

Поставщик заказчиком не выбран (§12), поэтому неделя 5 закрывается консольной реализацией.
Проверяется то, что делает такой обход безопасным: переключение — переменная окружения, а не
правка кода; опечатка в ней громкая; фиксированные коды не уезжают в прод; тестовому номеру
сообщение не отправляется вовсе.
"""

from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured
from pytest_django.fixtures import SettingsWrapper

from apps.accounts import services
from apps.accounts.checks import (
    APPLE_NOT_CONFIGURED,
    CONSOLE_PROVIDER_IN_PROD,
    INVALID_SMS_PROVIDER,
    TEST_CODES_ALLOWED_IN_PROD,
    TEST_CODES_IN_PROD,
    check_accounts_config,
)
from apps.accounts.sms.base import SmsProvider
from apps.accounts.sms.console import ConsoleSmsProvider
from apps.accounts.sms.factory import get_sms_provider

PHONE = "+77012345678"


class RecordingProvider(SmsProvider):
    """Поставщик, который ничего не отправляет, но помнит, о чём его просили."""

    code = "recording"

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    def send(self, phone: str, text: str) -> None:
        self.sent.append((phone, text))


def test_provider_is_chosen_by_environment(settings: SettingsWrapper) -> None:
    """Переключение поставщика — переменная, а не правка кода (§5.1, тот же приём)."""
    settings.QFL_SMS_PROVIDER = "console"
    assert isinstance(get_sms_provider(), ConsoleSmsProvider)


def test_unknown_provider_fails_loudly_instead_of_falling_back(settings: SettingsWrapper) -> None:
    """Опечатка в переменной не откатывается на консоль молча.

    Тихий фолбэк означал бы прод, где коды видны только в логах, а войти не может никто.
    """
    settings.QFL_SMS_PROVIDER = "mobizone"
    with pytest.raises(ImproperlyConfigured):
        get_sms_provider()


def test_message_carries_the_code_to_the_canonical_number() -> None:
    """Сервис отправляет код на КАНОН, а не на то, что ввёл пользователь."""
    provider = RecordingProvider()

    services.request_phone_code("8 701 234 56 78", provider=provider)

    ((phone, text),) = provider.sent
    assert phone == PHONE
    assert text.endswith(_issued_code())


def test_test_number_costs_nothing(settings: SettingsWrapper) -> None:
    """Тестовому номеру сообщение не шлётся.

    Код у него фиксированный и заранее известен тому, кто его завёл; отправка была бы просто
    потраченными деньгами (§6.3).
    """
    settings.DEBUG = True
    settings.QFL_SMS_TEST_CODES = f"{PHONE}:123456"
    provider = RecordingProvider()

    services.request_phone_code(PHONE, provider=provider)

    assert provider.sent == []
    assert _issued_code() == "123456"


class TestStartupChecks:
    """`manage.py check` ловит то, что иначе всплыло бы первым упавшим запросом."""

    def test_unknown_provider_is_an_error(self, settings: SettingsWrapper) -> None:
        settings.QFL_SMS_PROVIDER = "smsc"
        assert INVALID_SMS_PROVIDER in _ids(check_accounts_config(None))

    def test_console_provider_outside_debug_is_an_error(self, settings: SettingsWrapper) -> None:
        """Консольный поставщик в бою — вход для всякого, кто читает логи.

        Реализация для разработки живёт в репозитории постоянно, поэтому единственное, что
        мешает ей уехать в прод, — эта проверка.
        """
        settings.DEBUG = False
        settings.QFL_SMS_PROVIDER = "console"
        assert CONSOLE_PROVIDER_IN_PROD in _ids(check_accounts_config(None))

        settings.DEBUG = True
        assert CONSOLE_PROVIDER_IN_PROD not in _ids(check_accounts_config(None))

    def test_deliberate_test_codes_in_prod_are_a_warning_not_an_error(
        self, settings: SettingsWrapper
    ) -> None:
        """Включённый явно тестовый вход обязан работать — и обязан быть виден."""
        settings.DEBUG = False
        settings.QFL_SMS_TEST_CODES = f"{PHONE}:123456"
        settings.QFL_SMS_TEST_CODES_PROD = True

        ids = _ids(check_accounts_config(None))
        assert TEST_CODES_ALLOWED_IN_PROD in ids
        assert TEST_CODES_IN_PROD not in ids

    def test_fixed_codes_outside_debug_are_an_error(self, settings: SettingsWrapper) -> None:
        """Заполненная переменная в бою — это работающий обходной путь входа."""
        settings.DEBUG = False
        settings.QFL_SMS_TEST_CODES = f"{PHONE}:123456"
        assert TEST_CODES_IN_PROD in _ids(check_accounts_config(None))

        settings.QFL_SMS_TEST_CODES = ""
        assert TEST_CODES_IN_PROD not in _ids(check_accounts_config(None))

    def test_missing_apple_ids_are_only_a_warning(self, settings: SettingsWrapper) -> None:
        """Ключей Apple у заказчика нет (§12) — старт из-за этого запрещать нельзя.

        `DEBUG` включён, чтобы в выборку не попала ошибка про консольный поставщик: тест про
        Apple, и ловить им заодно чужую проверку значило бы, что он падает по двум причинам.
        """
        settings.DEBUG = True
        settings.QFL_APPLE_CLIENT_IDS = []
        warnings = [message for message in check_accounts_config(None) if message.is_serious()]
        assert warnings == []
        assert APPLE_NOT_CONFIGURED in _ids(check_accounts_config(None))


def _ids(messages: list[Any]) -> set[str]:
    return {message.id for message in messages}


def _issued_code() -> str:
    from django.core.cache import cache

    return str(cache.get(f"auth:code:{PHONE}"))
