"""Критерии приёмки этапа 2 по матчам: дедупликация событий, обязательный игрок, GIN-индекс."""

from datetime import UTC, datetime

import pytest
from django.db import IntegrityError, connection

from apps.catalog.models import Player, Team, Tournament
from apps.matches.models import Match, MatchEvent


@pytest.fixture
def tournament() -> Tournament:
    return Tournament.objects.create(
        slug="premier-league",
        name_kk="Премьер-Лига",
        name_ru="Премьер-Лига",
        name_en="Premier League",
    )


@pytest.fixture
def teams() -> tuple[Team, Team]:
    home = Team.objects.create(name_kk="Женіс", name_ru="Женис", name_en="Zhenis", city="Астана")
    away = Team.objects.create(name_kk="Ақтөбе", name_ru="Актобе", name_en="Aktobe", city="Актобе")
    return home, away


@pytest.fixture
def match(tournament: Tournament, teams: tuple[Team, Team]) -> Match:
    home, away = teams
    return Match.objects.create(
        tournament=tournament,
        season=2026,
        round=6,
        home_team=home,
        away_team=away,
        kickoff_at=datetime(2026, 4, 19, 16, 0, tzinfo=UTC),
        status=Match.Status.FINISHED,
        home_score=1,
        away_score=0,
        attendance=11_400,
        external_ids={"kff": "932"},
    )


@pytest.fixture
def player(teams: tuple[Team, Team]) -> Player:
    home, _ = teams
    return Player.objects.create(
        first_name="Сагадат",
        last_name="Турсынбай",
        position=Player.Position.DEFENDER,
        jersey_number=13,
        country_code="KZ",
        team=home,
        external_ids={"kff": "886"},
    )


@pytest.mark.django_db
def test_duplicate_event_is_rejected_by_database(
    match: Match, player: Player, teams: tuple[Team, Team]
) -> None:
    """Повторный ingest не должен создавать дубли событий (§6.2, DoD недели 2)."""
    payload = {
        "match": match,
        "team": teams[0],
        "player": player,
        "event_type": MatchEvent.EventType.GOAL,
        "minute": 10,
    }
    MatchEvent.objects.create(**payload)
    with pytest.raises(IntegrityError):
        MatchEvent.objects.create(**payload)


@pytest.mark.django_db
def test_event_without_player_is_rejected(
    match: Match, player: Player, teams: tuple[Team, Team]
) -> None:
    """Источник оставляет player_id пустым в 43% событий — молча сохранять такое нельзя.

    NULL в Postgres не равен NULL, поэтому дедуп-констрейнт на незаполненном игроке
    дубликаты бы не задержал: резолв по (клуб, номер) обязателен до сохранения.
    """
    with pytest.raises(IntegrityError):
        MatchEvent.objects.create(
            match=match,
            team=teams[0],
            player=None,  # type: ignore[misc]  # проверяем именно запрет на уровне БД
            event_type=MatchEvent.EventType.GOAL,
            minute=10,
            source_player_number=13,
        )


@pytest.mark.django_db
def test_same_minute_different_event_types_coexist(
    match: Match, player: Player, teams: tuple[Team, Team]
) -> None:
    """Гол и жёлтая на одной минуте — не дубликат."""
    MatchEvent.objects.create(
        match=match,
        team=teams[0],
        player=player,
        event_type=MatchEvent.EventType.GOAL,
        minute=46,
    )
    MatchEvent.objects.create(
        match=match,
        team=teams[0],
        player=player,
        event_type=MatchEvent.EventType.YELLOW_CARD,
        minute=46,
    )
    assert MatchEvent.objects.filter(match=match, minute=46).count() == 2


@pytest.mark.django_db
def test_voided_event_is_kept_not_deleted(
    match: Match, player: Player, teams: tuple[Team, Team]
) -> None:
    """Отменённое после VAR событие помечается, а не удаляется (§4.3)."""
    event = MatchEvent.objects.create(
        match=match,
        team=teams[0],
        player=player,
        event_type=MatchEvent.EventType.GOAL,
        minute=10,
    )
    event.is_voided = True
    event.voided_reason = "Отменён VAR: офсайд"
    event.save(update_fields=["is_voided", "voided_reason"])
    event.refresh_from_db()
    assert MatchEvent.objects.filter(pk=event.pk).exists()
    assert event.is_voided is True


@pytest.mark.django_db
def test_teams_must_differ(tournament: Tournament, teams: tuple[Team, Team]) -> None:
    home, _ = teams
    with pytest.raises(IntegrityError):
        Match.objects.create(
            tournament=tournament, season=2026, round=7, home_team=home, away_team=home
        )


@pytest.mark.django_db
def test_external_ids_lookup_uses_gin_index(match: Match) -> None:
    """external_ids ищется по GIN-индексу — это условие переживания смены провайдера (§5.3)."""
    assert Match.objects.filter(external_ids__kff="932").exists()
    with connection.cursor() as cursor:
        # Планировщик выберет индекс только если считает его выгодным; на пустой таблице
        # он предпочтёт seq scan. Проверяем сам факт наличия индекса нужного типа.
        cursor.execute(
            "SELECT indexdef FROM pg_indexes WHERE tablename = %s AND indexname = %s",
            ["matches_match", "match_ext_gin"],
        )
        row = cursor.fetchone()
    assert row is not None, "GIN-индекс по external_ids не создан"
    assert "USING gin" in row[0]
