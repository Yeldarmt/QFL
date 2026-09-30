"""Абстракция поставщика SMS и проверки конфигурации входа.

Поставщик заказчиком не выбран (§12), поэтому неделя 5 закрывается консольной реализацией.
Проверяется то, что делает такой обход безопасным: переключение — переменная окружения, а не
правка кода; опечатка в ней громкая; фиксированные коды не уезжают в прод; тестовому номеру
сообщение не отправляется вовсе.
"""

import importlib
import sys
from types import ModuleType
from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured
from pytest_django.fixtures import SettingsWrapper

from apps.accounts import services
from apps.accounts.checks import (
    APPLE_NOT_CONFIGURED,
    CONSOLE_PROVIDER_IN_PROD,
    INVALID_SMS_PROVIDER,
    TELEGRAM_NOT_CONFIGURED,
    TEST_CODES_ALLOWED_IN_PROD,
    TEST_CODES_IN_PROD,
    check_accounts_config,
)
from apps.accounts.sms.base import SmsProvider
from apps.accounts.sms.console import ConsoleSmsProvider
from apps.accounts.sms.factory import get_sms_provider
from config.settings import base as base_settings
from config.settings.guards import DEV_ONLY_SMS_PROVIDERS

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

    def test_missing_telegram_client_id_is_only_a_warning(self, settings: SettingsWrapper) -> None:
        """Пустой Client ID бота — предупреждение, как и у Apple, а не запрет старта.

        Разница с проверкой SMS содержательная: без поставщика SMS не войдёт никто, а без
        Telegram — просто одной кнопкой меньше, и `/config/` честно отдаёт пустой список
        платформ.
        """
        settings.DEBUG = True
        settings.QFL_TELEGRAM_CLIENT_ID = ""
        warnings = [message for message in check_accounts_config(None) if message.is_serious()]
        assert warnings == []
        assert TELEGRAM_NOT_CONFIGURED in _ids(check_accounts_config(None))


def _ids(messages: list[Any]) -> set[str]:
    return {message.id for message in messages}


def _issued_code() -> str:
    from django.core.cache import cache

    return str(cache.get(f"auth:code:{PHONE}"))


def _reimport_production_settings() -> ModuleType:
    """Выполнить модуль боевых настроек заново — то же, что делает старт процесса."""
    module = sys.modules.get("config.settings.prod")
    if module is None:
        return importlib.import_module("config.settings.prod")
    return importlib.reload(module)


class TestProductionStartup:
    """Чего `manage.py check` не заменяет.

    Проверки старта из `checks.py` выполняются командой, а команду в бою никто не запускает:
    ни gunicorn, ни celery её не вызывают. Настройки же выполняются всегда — поэтому то, что
    означает не неудобство, а открытый вход (коды подтверждения в логе сервера), запрещено
    самим модулем боевых настроек.
    """

    def test_console_provider_is_the_one_named_dev_only(self) -> None:
        """Список в настройках и код класса — одно и то же, иначе они разойдутся молча."""
        assert ConsoleSmsProvider.code in DEV_ONLY_SMS_PROVIDERS

    def test_production_does_not_start_with_the_console_provider(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", ConsoleSmsProvider.code)

        with pytest.raises(ImproperlyConfigured):
            _reimport_production_settings()

    def test_production_starts_with_a_real_provider(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Обратная сторона запрета: с боевым поставщиком настройки поднимаются как прежде.

        Канал пушей и файловое хранилище здесь тоже боевые: с недели 7 боевые настройки
        отказываются подниматься с консольным каналом доставки
        (`refuse_dev_only_push_provider`), а с недели 13 — без адреса и ключей хранилища
        (`refuse_missing_media_storage`); этот тест — про SMS, оба остальных гейта просто не
        должны мешать ему пройти.
        """
        monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", "mobizon")
        monkeypatch.setattr(base_settings, "QFL_PUSH_PROVIDER", "fcm")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ENDPOINT_URL", "http://seaweedfs:8333")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ACCESS_KEY", "key")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_SECRET_KEY", "secret")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_BUCKET", "qfl-media")

        production = _reimport_production_settings()

        assert production.DEBUG is False
        assert production.SECURE_SSL_REDIRECT is True
        assert (
            production.STORAGES["default"]["BACKEND"] == "storages.backends.s3boto3.S3Boto3Storage"
        )

    @pytest.mark.parametrize(
        "missing",
        [
            "QFL_MEDIA_S3_ENDPOINT_URL",
            "QFL_MEDIA_S3_ACCESS_KEY",
            "QFL_MEDIA_S3_SECRET_KEY",
            "QFL_MEDIA_S3_BUCKET",
        ],
    )
    def test_production_does_not_start_without_media_storage_credentials(
        self, monkeypatch: pytest.MonkeyPatch, missing: str
    ) -> None:
        """Любое из четырёх значений хранилища пустое — отказ, а не попытка с неполным адресом.

        Параметризовано по каждому из четырёх: `refuse_missing_media_storage` проверяет их
        вместе, и тест обязан показать, что дыры нет ни у одного поодиночке, а не только у
        всех четырёх пустых разом.
        """
        monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", "mobizon")
        monkeypatch.setattr(base_settings, "QFL_PUSH_PROVIDER", "fcm")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ENDPOINT_URL", "http://seaweedfs:8333")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_ACCESS_KEY", "key")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_SECRET_KEY", "secret")
        monkeypatch.setattr(base_settings, "QFL_MEDIA_S3_BUCKET", "qfl-media")
        monkeypatch.setattr(base_settings, missing, "")

        with pytest.raises(ImproperlyConfigured):
            _reimport_production_settings()
