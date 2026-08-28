"""Критерии приёмки этапа 2 по справочнику: локализация и признак легионера."""

import pytest
from django.db import IntegrityError
from django.utils.translation import override

from apps.catalog.models import Player, Team
from apps.models_base import localized_name, localized_name_field


@pytest.mark.django_db
def test_team_requires_kazakh_name() -> None:
    """Клуб без казахского названия не сохраняется: у клубов источник даёт три языка."""
    with pytest.raises(IntegrityError):
        Team.objects.create(name_kk="", name_ru="Кайрат", name_en="Kairat", city="Алматы")


@pytest.mark.django_db
def test_team_name_follows_request_language() -> None:
    team = Team.objects.create(name_kk="Қайрат", name_ru="Кайрат", name_en="Kairat", city="Алматы")
    with override("kk"):
        assert team.name == "Қайрат"
    with override("ru"):
        assert team.name == "Кайрат"
    with override("en"):
        assert team.name == "Kairat"


@pytest.mark.django_db
def test_player_kazakh_name_stays_empty_instead_of_russian_fallback() -> None:
    """Источник казахских имён игроков не даёт (аудит §6) — поле пустое, а не подменённое."""
    player = Player.objects.create(
        first_name="Сагадат",
        last_name="Турсынбай",
        position=Player.Position.DEFENDER,
        country_code="KZ",
    )
    assert player.name_kk == ""
    assert player.full_name == "Сагадат Турсынбай"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("country_code", "expected"),
    [("KZ", False), ("BY", True), ("GE", True), ("", False)],
)
def test_legionnaire_derived_from_citizenship(country_code: str, expected: bool) -> None:
    """Отдельного флага легионера у источника нет — признак выводится из гражданства (§3.3)."""
    player = Player(
        first_name="Тест",
        last_name="Тестов",
        position=Player.Position.FORWARD,
        country_code=country_code,
    )
    assert player.is_legionnaire is expected


def test_sorting_field_and_displayed_name_use_one_language_map() -> None:
    """Сортировка и отображение названия обязаны согласовываться.

    Карта «язык → поле» жила в двух местах (`models_base` и вьюхи справочника): при
    появлении четвёртого языка список на казахском оказался бы отсортирован по русскому
    полю — ровно тот баг, от которого сортировка по языку и защищает (dedup-pass W2).
    """
    names = {"name_kk": "Қайрат", "name_ru": "Кайрат", "name_en": "Kairat"}

    for language, field in localized_name_field_map().items():
        with override(language):
            assert localized_name_field() == field
            assert (
                localized_name(names["name_kk"], names["name_ru"], names["name_en"])
                == (names[field])
            )


def localized_name_field_map() -> dict[str, str]:
    """Локальная копия карты нужна, чтобы тест ловил расхождение, а не повторял его."""
    return {"kk": "name_kk", "ru": "name_ru", "en": "name_en"}
