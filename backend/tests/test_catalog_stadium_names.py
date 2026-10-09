"""Казахские названия стадионов: `setup_stadium_names` (AC-6.6 закрытого теста).

Без `name_kk` экран матча в казахском интерфейсе показывает стадион по-русски. Проверяется
полнота списка на все стадионы фикстуры, идемпотентность (команда идёт из `seed_mock`), то, что
правка из админки не затирается, и громкость по незнакомому стадиону.
"""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.management.commands.setup_stadium_names import NAMES_KK
from apps.catalog.models import Stadium
from apps.providers.fixtures.loader import load_fixtures


def test_the_list_covers_every_stadium_of_the_fixture() -> None:
    fixture_names = {stadium.name_ru for stadium in load_fixtures().stadiums.values()}

    assert fixture_names == set(NAMES_KK)


@pytest.mark.django_db
def test_seeded_stand_has_no_stadium_without_kazakh_name() -> None:
    call_command("seed_mock")

    assert Stadium.objects.exists()
    assert not Stadium.objects.filter(name_kk="").exists()


@pytest.mark.django_db
def test_command_is_idempotent_and_keeps_admin_edits() -> None:
    stadium = Stadium.objects.create(name_ru="Центральный стадион", city="Алматы")
    edited = Stadium.objects.create(name_ru="Тобыл Арена", name_kk="Тобыл", city="Костанай")

    call_command("setup_stadium_names")
    call_command("setup_stadium_names")

    stadium.refresh_from_db()
    edited.refresh_from_db()
    assert stadium.name_kk == "Орталық стадион"
    assert edited.name_kk == "Тобыл"


@pytest.mark.django_db
def test_unknown_stadium_is_reported_and_not_touched() -> None:
    stadium = Stadium.objects.create(name_ru="Новый стадион", city="Атырау")
    errors = StringIO()

    call_command("setup_stadium_names", stderr=errors)

    stadium.refresh_from_db()
    assert stadium.name_kk == ""
    assert "Новый стадион" in errors.getvalue()
