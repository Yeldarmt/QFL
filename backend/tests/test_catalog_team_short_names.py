"""Короткие имена клубов (§4.1): `setup_team_short_names`.

Код нужен подписи соперника на карточке места — она шириной 96 точек, и названия целиком там
не помещаются. Проверяется идемпотентность (команда идёт из `seed_mock` при каждом наполнении),
полнота списка на все 16 клубов сезона, различимость самих кодов и громкость по незнакомому
клубу: молча оставленный без кода клуб подписался бы названием целиком и ужался многоточием —
на экране это выглядит дефектом вёрстки, а не нехваткой данных.
"""

from io import StringIO

import pytest
from django.core.management import call_command

from apps.catalog.management.commands.setup_team_short_names import SHORT_NAMES
from apps.catalog.models import Team
from apps.providers.fixtures.loader import load_fixtures


def test_the_list_covers_every_club_of_the_season() -> None:
    """Список кодов и состав лиги в фикстуре — одно и то же множество.

    Тест сравнивает не количество, а сами названия: клуб, переименованный в фикстуре, иначе
    тихо потерял бы код, а соперник на его карточке — короткую подпись.
    """
    fixture_names = {team.name_kk for team in load_fixtures().teams.values()}

    assert fixture_names == set(SHORT_NAMES)


def test_codes_are_distinct_and_short() -> None:
    """Два клуба с одним кодом — неразличимые подписи на поле; длинный код не влезает.

    Ровно из-за этого коды лежат таблицей, а не выводятся из названия: «Жетісу» и «Жеңіс» на
    двух буквах дали бы один и тот же.
    """
    assert len(set(SHORT_NAMES.values())) == len(SHORT_NAMES)
    assert all(
        len(code) == 3 and code.isascii() and code.isupper() for code in SHORT_NAMES.values()
    )


@pytest.mark.django_db
def test_command_fills_the_code_and_is_idempotent() -> None:
    team = Team.objects.create(name_ru="Кайрат", name_kk="Қайрат", city="Алматы")

    call_command("setup_team_short_names")
    team.refresh_from_db()
    assert team.short_name == "KAI"

    # Второй прогон ничего не меняет: команда идёт из `seed_mock` при каждом наполнении.
    call_command("setup_team_short_names")
    team.refresh_from_db()
    assert team.short_name == "KAI"


@pytest.mark.django_db
def test_unknown_club_is_reported_and_not_touched() -> None:
    """Состав лиги меняется — новый клуб просто ждёт своего кода, но молчать об этом нельзя."""
    Team.objects.create(name_ru="Кайрат-Жастар", name_kk="Қайрат-Жастар", city="Алматы")
    errors = StringIO()

    call_command("setup_team_short_names", stderr=errors)

    assert "Қайрат-Жастар" in errors.getvalue()
    assert Team.objects.get().short_name == ""


@pytest.mark.django_db
def test_seeded_database_has_every_code_filled() -> None:
    """Стенд обязан показывать короткие подписи: `seed_mock` зовёт команду сам."""
    call_command("seed_mock")

    assert not Team.objects.filter(short_name="").exists()
