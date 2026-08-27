"""Смоук-тесты скелета: окружение поднимается и контракт отдаётся."""

from django.test import Client
from django.urls import reverse


def test_openapi_schema_is_served() -> None:
    response = Client().get(reverse("schema"))
    assert response.status_code == 200


def test_default_language_is_kazakh() -> None:
    from django.conf import settings

    assert settings.LANGUAGE_CODE == "kk"
    assert settings.TIME_ZONE == "Asia/Almaty"
