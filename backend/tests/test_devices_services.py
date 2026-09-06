"""То, у чего эндпоинта нет: деактивация мёртвого токена и проверка настройки мониторинга.

Оба входа проверяются здесь, а не через HTTP, потому что через HTTP их нет и не должно быть. О
мёртвом токене узнаёт не клиент, а отправитель — от FCM, в ответ на попытку доставки (этап 3
недели 7); эндпоинт «погаси моё устройство» дал бы знающему чужой токен ровно ту возможность,
которую закрывает правило владения.
"""

import pytest
from django.contrib.auth import get_user_model
from pytest_django.fixtures import SettingsWrapper

from apps.devices import services
from apps.devices.checks import SENTRY_NOT_CONFIGURED, check_monitoring_config
from apps.devices.models import Device

TOKEN = "fcm-token-aaa"


@pytest.mark.django_db
def test_a_dead_token_is_deactivated_but_kept() -> None:
    """Запись не удаляется вместе с токеном.

    Тот же токен FCM возвращает приложению после переустановки, и удаление потеряло бы вместе с
    ним тихие часы и тумблеры категорий — то есть человек получил бы ночной пуш, который
    выключал.
    """
    device = Device.objects.create(push_token=TOKEN, platform=Device.Platform.ANDROID)

    deactivated = services.deactivate_device(TOKEN)

    assert deactivated is not None
    device.refresh_from_db()
    assert device.is_active is False
    assert Device.objects.count() == 1


@pytest.mark.django_db
def test_deactivating_an_unknown_token_is_not_an_error() -> None:
    """Отправитель не обязан знать, что устройство уже удалили из админки.

    Исключение здесь уронило бы рассылку целиком на одном мёртвом токене из тысячи.
    """
    assert services.deactivate_device("fcm-token-never-seen") is None


@pytest.mark.django_db
def test_a_deactivated_device_keeps_its_owner() -> None:
    """Деактивация — не отвязка: аккаунт за устройством остаётся.

    Иначе вернувшийся человек получал бы устройство ничьим и терял фэнтези-пуши до следующего
    входа, хотя из аккаунта он не выходил.
    """
    user = get_user_model().objects.create_user(username="fan", password="x")
    Device.objects.create(push_token=TOKEN, platform=Device.Platform.IOS, user=user)

    services.deactivate_device(TOKEN)

    assert Device.objects.get().user_id == user.pk


def test_an_empty_dsn_outside_debug_is_reported(settings: SettingsWrapper) -> None:
    """`manage.py check` говорит человеку, что аварии в бою никто не увидит (§7)."""
    settings.DEBUG = False
    settings.SENTRY_DSN = ""

    ids = [message.id for message in check_monitoring_config(None)]

    assert ids == [SENTRY_NOT_CONFIGURED]


def test_an_empty_dsn_in_debug_is_silent(settings: SettingsWrapper) -> None:
    """В разработке Sentry не нужен, и предупреждение о нём было бы шумом на каждой команде."""
    settings.DEBUG = True
    settings.SENTRY_DSN = ""

    assert check_monitoring_config(None) == []


def test_a_configured_dsn_is_silent(settings: SettingsWrapper) -> None:
    settings.DEBUG = False
    settings.SENTRY_DSN = "https://key@example.invalid/1"

    assert check_monitoring_config(None) == []
