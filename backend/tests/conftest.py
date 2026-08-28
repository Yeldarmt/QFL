"""Общие фикстуры тестов.

Фикстура турнира была побайтово продублирована в двух файлах — здесь она одна.
"""

import pytest
from django.core.cache import cache
from pytest_django.fixtures import SettingsWrapper

from apps.catalog.models import Team, Tournament


@pytest.fixture(autouse=True)
def isolated_cache(settings: SettingsWrapper) -> None:
    """Тесты не должны писать в Redis рабочего окружения.

    Клиент источника кеширует страницы в общем кеше, и тестовые строки уже один раз
    подменили реальный ответ при ручной проверке: `/ru/matches` вернул `«ок»` из теста.
    Локальный кеш на процесс убирает и это, и зависимость тестов друг от друга.
    """
    settings.CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "qfl-tests",
        }
    }
    cache.clear()


@pytest.fixture
def tournament() -> Tournament:
    return Tournament.objects.create(
        slug="premier-league",
        name_kk="Қазақстан Премьер-Лигасы",
        name_ru="Премьер-Лига",
        name_en="Kazakhstan Premier League",
    )


@pytest.fixture
def home_team() -> Team:
    return Team.objects.create(name_kk="Жеңіс", name_ru="Женис", name_en="Zhenis", city="Астана")


@pytest.fixture
def away_team() -> Team:
    return Team.objects.create(name_kk="Ақтөбе", name_ru="Актобе", name_en="Aktobe", city="Актобе")
