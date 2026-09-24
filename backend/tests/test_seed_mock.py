"""DoD недели 1: `seed_mock` загружает 16 клубов и 3 тура, повторный прогон не создаёт дублей."""

import json

import pytest
from django.core.management import call_command

from apps.catalog.models import Player, Team, Tournament
from apps.matches.models import Lineup, Match, MatchEvent
from apps.providers.fixtures.loader import FIXTURE_PATH, load_fixtures
from apps.standings.models import Standing


def counts() -> dict[str, int]:
    return {
        "teams": Team.objects.count(),
        "players": Player.objects.count(),
        "matches": Match.objects.count(),
        "lineups": Lineup.objects.count(),
        "events": MatchEvent.objects.count(),
        "standings": Standing.objects.count(),
    }


@pytest.mark.django_db
def test_seed_mock_loads_sixteen_clubs_and_six_rounds() -> None:
    call_command("seed_mock")

    assert Team.objects.count() == 16
    assert Tournament.objects.filter(slug="premier-league").exists()
    # Туры 24–26 дописаны на этапе 5 недели 11: без будущих туров у панели игрока нет
    # ближайших матчей, то есть сложность соперника непроверяема на стенде глазами.
    rounds = sorted(Match.objects.values_list("round", flat=True).distinct())
    assert rounds == [1, 2, 23, 24, 25, 26]
    assert Standing.objects.count() == 16


@pytest.mark.django_db
def test_seed_mock_is_idempotent() -> None:
    """Тройной прогон не меняет результат — то же требование стоит в DoD недели 2 для ingest."""
    call_command("seed_mock")
    after_first = counts()
    call_command("seed_mock")
    call_command("seed_mock")

    assert counts() == after_first


@pytest.mark.django_db
def test_every_club_has_three_language_names() -> None:
    call_command("seed_mock")

    for team in Team.objects.all():
        assert team.name_kk, f"{team.name_ru}: нет казахского названия"
        assert team.name_ru
        assert team.name_en, f"{team.name_ru}: нет английского названия"


@pytest.mark.django_db
def test_upcoming_round_is_scheduled_so_deadlines_can_be_tested() -> None:
    """Без матча в статусе scheduled дедлайны фэнтези на моке не проверить (неделя 4)."""
    call_command("seed_mock")

    upcoming = Match.objects.filter(round__gte=23)
    assert upcoming.exists()
    assert all(match.status == Match.Status.SCHEDULED for match in upcoming)
    assert all(match.home_score is None for match in upcoming)


@pytest.mark.django_db
def test_finished_matches_have_lineups_and_events() -> None:
    """Резолв игрока события работает только когда состав загружен раньше событий."""
    call_command("seed_mock")

    played = Match.objects.filter(status=Match.Status.FINISHED)
    assert played.count() == 16
    for match in played:
        assert match.lineups.count() >= 22, f"матч {match.pk}: состав не загружен"
    assert MatchEvent.objects.exists()
    # Каждое событие привязано к игроку — иначе дедуп-констрейнт не работает.
    assert not MatchEvent.objects.filter(player__isnull=True).exists()


@pytest.mark.django_db
def test_events_include_rare_types_found_on_wider_sample() -> None:
    """Автоголы и незабитые пенальти у источника есть — аудит был исправлен в этапе 4."""
    call_command("seed_mock")

    types = set(MatchEvent.objects.values_list("event_type", flat=True).distinct())
    assert MatchEvent.EventType.OWN_GOAL in types
    assert MatchEvent.EventType.PENALTY_MISSED in types


@pytest.mark.django_db
def test_events_resolved_by_number_keep_raw_source_data() -> None:
    """Сырой номер и имя из источника сохранены — без них спорное начисление не разобрать."""
    call_command("seed_mock")

    resolved_by_number = MatchEvent.objects.exclude(source_player_number=None)
    assert resolved_by_number.exists()
    assert resolved_by_number.exclude(source_player_name="").exists()


@pytest.mark.django_db
def test_players_keep_empty_kazakh_name_after_seed() -> None:
    """Барьер против повтора бага этапа 3: подмена name_kk русской формой запрещена."""
    call_command("seed_mock")

    assert Player.objects.exclude(name_kk="").count() == 0
    assert Player.objects.exclude(first_name="").count() == Player.objects.count()


def test_fixtures_contain_no_personal_data_beyond_players() -> None:
    """Согласованное исключение из §11 покрывает только игроков.

    ФИО судей и тренеров источник отдаёт, но в репозиторий они не переносятся.
    """
    raw = FIXTURE_PATH.read_text(encoding="utf-8")

    for forbidden in ("referee", "coach"):
        assert forbidden not in raw, f"в фикстурах найдено {forbidden}"


def test_partial_override_keeps_other_fixtures() -> None:
    """Частичная подмена не должна гасить остальные фикстуры.

    Общий флаг «что-то передали» отдавал ноль матчей при `MockProvider(player_stats=[])` —
    тест на таком провайдере зеленел бы на пустоте.
    """
    from apps.providers.mock import MockProvider

    provider = MockProvider(player_stats=[])

    assert len(provider.get_matches("premier-league", 2026)) == 48
    assert provider.get_player_stats(2026) == []


def test_fixtures_contain_no_photos_or_logos() -> None:
    """§5.2 и §11: логотипы клубов и фото игроков в репозиторий не попадают."""
    raw = FIXTURE_PATH.read_text(encoding="utf-8")

    for forbidden in ("photo_url", "logo_url", "flag_url", ".webp", ".png"):
        assert forbidden not in raw, f"в фикстурах найдено {forbidden}"


def test_fixtures_are_loadable_and_consistent() -> None:
    fixtures = load_fixtures()

    assert len(fixtures.teams) == 16
    assert fixtures.season == 2026
    # Таблица считается из результатов, поэтому сумма очков сходится с числом матчей.
    played = [match for match in fixtures.matches if match.home_score is not None]
    total_points = sum(row.points for row in fixtures.standings())
    assert total_points <= len(played) * 3
    assert sum(row.played for row in fixtures.standings()) == len(played) * 2


def test_fixture_file_declares_provenance() -> None:
    """Происхождение фикстур должно быть видно из самого файла, а не только из истории git."""
    meta = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["meta"]

    assert meta["source"] == "kffleague.kz"
    assert "§5.2" in meta["note"]


@pytest.mark.django_db
def test_fixtures_fill_fields_the_source_actually_provides() -> None:
    """Финальный dead-code нашёл поля, которые источник отдаёт, а генератор терял."""
    call_command("seed_mock")

    played = Match.objects.filter(status=Match.Status.FINISHED)
    assert played.exclude(protocol_url="").count() == played.count(), "протокол матча потерян"
    assert played.exclude(home_kit_color="").count() == played.count(), "цвет формы потерян"
    assert Standing.objects.exclude(form="").count() == Standing.objects.count()
