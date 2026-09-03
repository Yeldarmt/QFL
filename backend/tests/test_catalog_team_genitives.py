"""Казахские названия клубов в родительном падеже (§3.1): `setup_team_genitives`.

Форма нужна пушу «Қайраттың голы» — тому тексту, который человек видит чаще любого экрана.
Проверяется идемпотентность (команда идёт из `seed_mock` при каждом наполнении), полнота списка
на все 16 клубов сезона и громкость по незнакомому клубу: молча оставленный без формы клуб
навсегда остался бы в пушах без склонения, и заметить это было бы некому.
"""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.management.commands.setup_team_genitives import GENITIVES
from apps.catalog.models import Team
from apps.providers.fixtures.loader import load_fixtures


def test_the_list_covers_every_club_of_the_season() -> None:
    """Список склонений и состав лиги в фикстуре — одно и то же множество.

    Тест сравнивает не количество, а сами названия: клуб, переименованный в фикстуре, иначе
    тихо потерял бы форму, а пуш про него — склонение.
    """
    fixture_names = {team.name_kk for team in load_fixtures().teams.values()}

    assert fixture_names == set(GENITIVES)


@pytest.mark.django_db
def test_command_fills_the_form_and_is_idempotent() -> None:
    team = Team.objects.create(name_ru="Кайрат", name_kk="Қайрат", city="Алматы")

    call_command("setup_team_genitives")
    team.refresh_from_db()
    assert team.name_kk_genitive == "Қайраттың"

    # Второй прогон ничего не меняет: команда идёт из `seed_mock` при каждом наполнении.
    call_command("setup_team_genitives")
    team.refresh_from_db()
    assert team.name_kk_genitive == "Қайраттың"


@pytest.mark.django_db
def test_unknown_club_is_reported_and_not_touched() -> None:
    """Состав лиги меняется — новый клуб просто ждёт своей формы, но молчать об этом нельзя."""
    Team.objects.create(name_ru="Кайрат-Жастар", name_kk="Қайрат-Жастар", city="Алматы")
    errors = StringIO()

    call_command("setup_team_genitives", stderr=errors)

    assert "Қайрат-Жастар" in errors.getvalue()
    assert Team.objects.get().name_kk_genitive == ""


@pytest.mark.django_db
def test_seeded_database_has_every_form_filled() -> None:
    """Локальная проверка обязана видеть склонения: `seed_mock` зовёт команду сам."""
    call_command("seed_mock")

    assert not Team.objects.filter(name_kk_genitive="").exists()
