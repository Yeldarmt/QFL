"""Смоук-тесты скелета: окружение поднимается и контракт отдаётся."""

from typing import Any

from django.conf import settings
from django.test import Client
from django.urls import reverse


def test_openapi_schema_is_served() -> None:
    response = Client().get(reverse("schema"))
    assert response.status_code == 200


def test_default_language_is_kazakh() -> None:
    from django.conf import settings

    assert settings.LANGUAGE_CODE == "kk"
    assert settings.TIME_ZONE == "Asia/Almaty"


def test_cache_and_broker_use_different_redis_databases() -> None:
    """`cache.clear()` в Redis-бэкенде — это `FLUSHDB`.

    Находка security-review W2: кеш и брокер Celery делили базу 0, то есть очистка кеша
    снесла бы очередь ещё не выполненных задач ingest.
    """
    cache_location: str = settings.CACHES["default"]["LOCATION"]

    assert cache_location != settings.CELERY_BROKER_URL
    assert cache_location.rsplit("/", 1)[-1] != settings.CELERY_BROKER_URL.rsplit("/", 1)[-1]


def test_throttling_is_actually_enabled() -> None:
    """Ставки без классов не работают, а API публичный (`AllowAny`)."""
    rest: dict[str, Any] = settings.REST_FRAMEWORK

    assert rest["DEFAULT_THROTTLE_CLASSES"], "объявлены ставки, но не классы — троттлинга нет"
    rates: dict[str, str] = rest["DEFAULT_THROTTLE_RATES"]
    for scope in ("anon", "user", "sms_code"):
        assert scope in rates


def test_viewsets_declare_queryset_so_schema_does_not_need_a_database() -> None:
    """Схема — источник правды контракта, и она не должна зависеть от окружения.

    `get_queryset()` во вьюхах ходит в БД (подставляет текущий сезон). Пока модель не
    объявлена атрибутом класса, `drf-spectacular` пытается получить queryset вызовом и
    без доступной базы не выводит тип параметра пути: в CI схема получалась с
    `type: string`, а на машине разработчика — с `type: integer`. Поймано новым шагом CI.
    """
    from config.api_urls import router

    missing = [
        prefix
        for prefix, viewset, _ in router.registry
        if getattr(viewset, "queryset", None) is None
    ]

    assert not missing, f"вьюхи без атрибута queryset: {missing}"
