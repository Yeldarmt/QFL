"""Общие фикстуры тестов.

Фикстура турнира была побайтово продублирована в двух файлах — здесь она одна.
"""

import pytest

from apps.catalog.models import Team, Tournament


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
