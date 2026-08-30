"""Критерии приёмки этапа 3: фабрика, неизменяемость DTO, активация правил, контракт ABC."""

import dataclasses

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.test import override_settings

from apps.providers.base import (
    PREMIER_LEAGUE_SLUG,
    DataProvider,
    NotSupportedByProviderError,
    ProviderPageMissingError,
)
from apps.providers.capabilities import (
    ALL_CAPABILITIES,
    KFF_SCRAPER_CAPABILITIES,
    MOCK_CAPABILITIES,
    RULE_REQUIREMENTS,
    ProviderCapabilities,
    RuleCode,
    active_rule_codes,
    inactive_rule_codes,
)
from apps.providers.dto import MatchDTO
from apps.providers.factory import get_provider, get_provider_class
from apps.providers.kff.client import KffClient
from apps.providers.kff.provider import ScraperProvider
from apps.providers.mock import MockProvider


@override_settings(QFL_DATA_PROVIDER="mock")
def test_factory_returns_mock_provider() -> None:
    assert get_provider_class() is MockProvider
    assert isinstance(get_provider(), MockProvider)


@override_settings(QFL_DATA_PROVIDER="scraper")
def test_factory_returns_scraper_provider() -> None:
    assert get_provider_class() is ScraperProvider


@override_settings(QFL_DATA_PROVIDER="scrapper")
def test_unknown_provider_fails_loudly_instead_of_falling_back() -> None:
    """Тихий фолбэк на мок означал бы продакшен на фикстурах — этого быть не должно."""
    with pytest.raises(ImproperlyConfigured) as exc:
        get_provider()
    assert "scrapper" in str(exc.value)
    assert "mock" in str(exc.value)


@override_settings(QFL_DATA_PROVIDER="nonexistent")
def test_system_check_catches_bad_provider_before_runtime() -> None:
    """Опечатка в env должна ломать `manage.py check` в CI, а не первый запрос пользователя."""
    with pytest.raises(SystemCheckError) as exc:
        call_command("check", fail_level="ERROR")
    assert "providers.E001" in str(exc.value)


def test_data_provider_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        DataProvider()  # type: ignore[abstract]


def test_scraper_declares_audit_capabilities() -> None:
    """Возможности взяты из вердикта аудита, а не из ожиданий (docs/data-audit.md §7)."""
    assert KFF_SCRAPER_CAPABILITIES.has_lineups is True
    assert KFF_SCRAPER_CAPABILITIES.has_minutes_played is True
    assert KFF_SCRAPER_CAPABILITIES.has_assists is True
    assert KFF_SCRAPER_CAPABILITIES.has_saves is False
    assert KFF_SCRAPER_CAPABILITIES.has_own_goals is True
    assert KFF_SCRAPER_CAPABILITIES.has_missed_penalties is True


def test_scraper_reports_missing_season_stats_instead_of_empty_list() -> None:
    """Пустой список неотличим от «данных нет» и даёт молча неверные цены игроков."""
    with pytest.raises(NotSupportedByProviderError):
        ScraperProvider().get_player_stats(2026)


def test_mock_reports_missing_page_instead_of_key_error() -> None:
    """Обход сезона отличает «страницы нет» от сбоя — но только по типу исключения.

    `backfill_season` ловит `ProviderPageMissingError` и пропускает такой матч
    (`backfill_season.py:47-49`), а голый `KeyError` ронял команду целиком на первом же
    матче без деталей. Фикстуры содержат протоколы только сыгранных туров, поэтому на
    моке команда не работала вообще.
    """
    provider = MockProvider()

    with pytest.raises(ProviderPageMissingError):
        provider.get_match_details("нет такого матча")

    with pytest.raises(ProviderPageMissingError):
        provider.get_team("нет такого клуба")


def test_rules_unsupported_by_source_are_inactive() -> None:
    active = active_rule_codes(KFF_SCRAPER_CAPABILITIES)
    inactive = inactive_rule_codes(KFF_SCRAPER_CAPABILITIES)

    # Неактивны только вратарские правила: сейвы источник не отдаёт вообще.
    assert inactive == {RuleCode.SAVES, RuleCode.PENALTY_SAVED}
    # Автоголы и незабитые пенальти источник отдаёт — выяснено на выборке 19 матчей.
    assert RuleCode.OWN_GOAL in active
    assert RuleCode.PENALTY_MISSED in active
    assert {RuleCode.GOAL, RuleCode.ASSIST, RuleCode.YELLOW_CARD, RuleCode.RED_CARD} <= active
    assert active.isdisjoint(inactive)
    assert active | inactive == frozenset(RULE_REQUIREMENTS)


def test_all_rules_active_when_source_provides_everything() -> None:
    """Свойство самой функции активации — на синтетическом «умеет всё» источнике."""
    assert active_rule_codes(ALL_CAPABILITIES) == frozenset(RULE_REQUIREMENTS)


def test_mock_does_not_promise_saves_it_cannot_store() -> None:
    """Под сейвы в модели нет ни типа события, ни поля статистики — мок их не обещает."""
    assert MOCK_CAPABILITIES.has_saves is False
    assert RuleCode.SAVES in inactive_rule_codes(MOCK_CAPABILITIES)
    assert RuleCode.PENALTY_SAVED in inactive_rule_codes(MOCK_CAPABILITIES)


def test_capabilities_map_contains_no_scoring_values() -> None:
    """Коэффициенты живут только в ScoringRules (§11) — здесь лишь требования к данным."""
    for requirements in RULE_REQUIREMENTS.values():
        assert all(isinstance(flag, str) for flag in requirements)
        assert all(hasattr(MOCK_CAPABILITIES, flag) for flag in requirements)


def test_dto_is_immutable() -> None:
    """DTO нельзя править по пути в маппер, иначе расхождение начислений не расследовать."""
    dto = MatchDTO(
        external_id="932",
        tournament_slug="premier-league",
        season=2026,
        round=6,
        home_team_external_id="92",
        away_team_external_id="51",
        status="finished",
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        dto.season = 2027  # type: ignore[misc]


def test_mock_filters_matches_by_round() -> None:
    def match(round_number: int) -> MatchDTO:
        return MatchDTO(
            external_id=f"m{round_number}",
            tournament_slug="premier-league",
            season=2026,
            round=round_number,
            home_team_external_id="92",
            away_team_external_id="51",
            status="finished",
        )

    provider = MockProvider(matches=[match(1), match(2)])
    assert len(provider.get_matches("premier-league", 2026)) == 2
    assert len(provider.get_matches("premier-league", 2026, round=2)) == 1
    assert provider.get_matches("first-league", 2026) == []


def test_provider_capabilities_are_frozen() -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        MOCK_CAPABILITIES.has_saves = False  # type: ignore[misc]


def test_source_key_differs_from_code_for_scraper() -> None:
    """Идентификаторы принадлежат источнику, а не реализации провайдера (§5.3)."""
    assert ScraperProvider.code == "scraper"
    assert ScraperProvider.source_key == "kff"
    assert isinstance(ProviderCapabilities, type)


def test_every_scoring_rule_of_the_spec_has_a_code() -> None:
    """Все правила §4.2 выражены кодом, иначе о них забудут при начислении.

    Двенадцатый код — `SECOND_YELLOW`: §4.2 его не описывает, но источник отдаёт вторую
    жёлтую отдельным типом события (14 случаев за сезон), и заказчик оценил её в −3
    решением от 2026-08-30. Кода красной карточки для неё недостаточно: цена может
    измениться, и тогда её надо будет отличать.
    """
    expected = {
        RuleCode.APPEARANCE,
        RuleCode.PLAYED_60,
        RuleCode.GOAL,
        RuleCode.ASSIST,
        RuleCode.CLEAN_SHEET,
        RuleCode.GOALS_CONCEDED,
        RuleCode.SAVES,
        RuleCode.PENALTY_SAVED,
        RuleCode.PENALTY_MISSED,
        RuleCode.YELLOW_CARD,
        RuleCode.SECOND_YELLOW,
        RuleCode.RED_CARD,
        RuleCode.OWN_GOAL,
    }
    assert set(RULE_REQUIREMENTS) == expected


@pytest.mark.parametrize("call", ["matches", "standings"])
def test_scraper_refuses_other_tournament_instead_of_substituting_premier_league(
    call: str,
) -> None:
    """Whole-branch ревью W2: параметр `tournament` контракта молча игнорировался.

    В модели уже есть `Tournament.Kind.CUP`, и подмена премьер-лиги под видом кубка
    выглядела бы как настоящие данные. Проверка идёт до сети — запроса не будет.
    """
    provider = ScraperProvider(KffClient(min_interval_sec=0, sleep=lambda _: None))
    with pytest.raises(NotSupportedByProviderError, match="premier-league"):
        if call == "matches":
            provider.get_matches("kff-cup", 2026)
        else:
            provider.get_standings("kff-cup", 2026)


def test_mock_refuses_other_tournament_in_standings() -> None:
    """Мок не отдаёт таблицу премьер-лиги в ответ на запрос другого турнира.

    Фильтрация до пустого списка тоже не годится: пустой ответ неотличим от «данных нет».
    """
    with pytest.raises(NotSupportedByProviderError):
        MockProvider().get_standings("kff-cup", 2026)


def test_provider_slug_is_declared_once() -> None:
    """Слаг турнира объявлен в контракте, а не продублирован в парсере и в задачах."""
    from apps.ingest import tasks
    from apps.providers.kff import parsers

    assert parsers.TOURNAMENT_SLUG is PREMIER_LEAGUE_SLUG
    assert tasks.TOURNAMENT_SLUG is PREMIER_LEAGUE_SLUG


@pytest.mark.django_db
def test_slug_from_provider_dto_resolves_to_existing_tournament() -> None:
    """Слаг из DTO провайдера обязан находить турнир, который создаёт ingest.

    Копии константы были в парсере и в задачах: `upsert_match` берёт турнир из
    `dto.tournament_slug`, а `upsert_standings` — из аргумента задачи. Разъедься копии,
    матчи легли бы в один турнир, таблица в другой, и обе строки остались бы валидными
    по отдельности — падать было бы нечему (dedup-pass W2).
    """
    from django.core.management import call_command

    from apps.catalog.models import Tournament
    from apps.ingest import tasks

    call_command("seed_mock")
    dto = MockProvider().get_matches(PREMIER_LEAGUE_SLUG, 2026)[0]

    assert dto.tournament_slug == tasks.TOURNAMENT_SLUG
    assert Tournament.objects.filter(slug=dto.tournament_slug).exists()


def test_ingest_season_comes_from_settings() -> None:
    """Сезон синхронизации — настройка, а не константа в задачах.

    Дефолты management-команд брали своё значение отдельно, и расхождение развело бы
    матчи и таблицу по разным сезонам.
    """
    from django.conf import settings

    from apps.ingest import tasks

    assert tasks.SEASON == settings.QFL_INGEST_SEASON
