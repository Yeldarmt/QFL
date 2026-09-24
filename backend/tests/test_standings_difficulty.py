"""Сложность соперника (FDR, §4.4): число 1–5 по месту клуба в таблице сезона.

Число человек видит рядом с фамилией игрока и по нему выбирает состав, поэтому под тестом не
только расчёт, но и всё, чем он может соврать молча: клуб без места в таблице, место вне
настроенных диапазонов, шкала, которой ещё нет, и сдвоенный тур, где у клуба две пары.

Отдельным критерием идёт цена ответа: пар в туре восемь, туров в серии восемь, и шкала
обязана стоить одного расчёта на весь ответ, а не одного на тур.
"""

from datetime import UTC, datetime

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Team, Tournament
from apps.fantasy.models import FantasyRound, FantasyRoundMatch, FantasySeries, FantasyTeam
from apps.fantasy.serializers import FantasySeriesSerializer
from apps.matches.models import Match
from apps.standings.difficulty import scale_for
from apps.standings.models import FixtureDifficultyLevel, Standing

pytestmark = pytest.mark.django_db


# Разбивка команды `setup_fixture_difficulty`, укороченная до трёх уровней: тест проверяет
# перевод места в уровень, а не сам набор строк — набор правится администратором.
LEVELS = ((5, "#80072D", 1, 3), (3, "#5B6570", 4, 6), (1, "#69DB7C", 7, 16))


@pytest.fixture
def scale(tournament: Tournament) -> None:
    for level, color, first, last in LEVELS:
        FixtureDifficultyLevel.objects.create(
            tournament=tournament,
            season=2026,
            level=level,
            name_kk=f"Деңгей {level}",
            name_ru=f"Уровень {level}",
            name_en=f"Level {level}",
            color=color,
            position_from=first,
            position_to=last,
        )


def stand(tournament: Tournament, team: Team, position: int) -> Standing:
    return Standing.objects.create(
        tournament=tournament, season=2026, team=team, position=position, points=position
    )


def test_level_follows_position(
    tournament: Tournament, home_team: Team, away_team: Team, scale: None
) -> None:
    """Место в таблице переводится в уровень по диапазонам из БД."""
    stand(tournament, home_team, position=2)
    stand(tournament, away_team, position=9)

    result = scale_for(tournament.pk, 2026)

    assert result.of(home_team.pk) == 5
    assert result.of(away_team.pk) == 1


def test_admin_moved_thresholds(tournament: Tournament, home_team: Team, scale: None) -> None:
    """Администратор сдвинул границу — уровень того же клуба изменился без релиза."""
    stand(tournament, home_team, position=4)
    assert scale_for(tournament.pk, 2026).of(home_team.pk) == 3

    FixtureDifficultyLevel.objects.filter(season=2026, level=5).update(position_to=4)

    assert scale_for(tournament.pk, 2026).of(home_team.pk) == 5


def test_no_standings_no_level(tournament: Tournament, home_team: Team, scale: None) -> None:
    """Таблицы сезона ещё нет — уровня нет тоже, а не «средний» по умолчанию."""
    assert scale_for(tournament.pk, 2026).of(home_team.pk) is None


def test_no_scale_no_level(tournament: Tournament, home_team: Team) -> None:
    """Шкала не настроена — соперник показывается без цвета, отказа не происходит."""
    stand(tournament, home_team, position=1)

    assert scale_for(tournament.pk, 2026).of(home_team.pk) is None


def test_position_outside_ranges(tournament: Tournament, home_team: Team, scale: None) -> None:
    """Место вне всех диапазонов остаётся без уровня: дыру в настройке видно как её отсутствие."""
    FixtureDifficultyLevel.objects.filter(season=2026, level=1).update(position_to=15)
    stand(tournament, home_team, position=16)

    assert scale_for(tournament.pk, 2026).of(home_team.pk) is None


def test_other_season_ignored(tournament: Tournament, home_team: Team, scale: None) -> None:
    """Место в таблице чужого сезона уровня не даёт: формат лиги меняется вместе с сезоном."""
    Standing.objects.create(
        tournament=tournament, season=2025, team=home_team, position=1, points=99
    )

    assert scale_for(tournament.pk, 2026).of(home_team.pk) is None


def test_unknown_team(tournament: Tournament, scale: None) -> None:
    """Клуб, которого в таблице нет вовсе, и отсутствующий клуб пары — оба без уровня."""
    result = scale_for(tournament.pk, 2026)

    assert result.of(None) is None
    assert result.of(404) is None


def test_contract_gives_difficulty_to_both_sides(
    tournament: Tournament,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    match: Match,
    scale: None,
) -> None:
    """У пары тура своя сложность с каждой стороны: тяжесть — свойство взгляда, не матча."""
    stand(tournament, match.home_team, position=1)
    stand(tournament, match.away_team, position=10)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match, series=series)

    fixture = FantasySeriesSerializer(series).data["rounds"][0]["fixtures"][0]

    # Хозяева стоят первыми, значит гостям с ними тяжело, а хозяевам с гостями — легко.
    assert fixture["home_difficulty"] == 1
    assert fixture["away_difficulty"] == 5


def test_contract_without_standings(
    tournament: Tournament,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    match: Match,
    scale: None,
) -> None:
    """Таблицы нет — в контракте `null`, и пара всё равно отдаётся целиком."""
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match, series=series)

    fixture = FantasySeriesSerializer(series).data["rounds"][0]["fixtures"][0]

    assert fixture["home_difficulty"] is None
    assert fixture["away_difficulty"] is None
    assert fixture["home"] == match.home_team_id


def test_double_round_keeps_own_difficulty(
    tournament: Tournament,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    match: Match,
    home_team: Team,
    scale: None,
) -> None:
    """Сдвоенный тур: у клуба две пары, и сложность у каждой своя."""
    third = Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol", city="Қостанай")
    stand(tournament, home_team, position=8)
    stand(tournament, match.away_team, position=1)
    stand(tournament, third, position=16)
    second = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=23,
        home_team=home_team,
        away_team=third,
        kickoff_at=datetime(2026, 8, 31, 13, 0, tzinfo=UTC),
        status=Match.Status.SCHEDULED,
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match, series=series)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=second, series=series)

    fixtures = FantasySeriesSerializer(series).data["rounds"][0]["fixtures"]

    # Оба матча дома, и оба — про один и тот же клуб: тяжёлый соперник и лёгкий.
    assert [fixture["home_difficulty"] for fixture in fixtures] == [5, 1]


def test_scale_counted_once_per_response(
    tournament: Tournament,
    series: FantasySeries,
    home_team: Team,
    away_team: Team,
    scale: None,
) -> None:
    """Шкала считается один раз на ответ, сколько бы туров в серии ни было."""
    stand(tournament, home_team, position=1)
    stand(tournament, away_team, position=10)
    for number in range(23, 31):
        fantasy_round = FantasyRound.objects.create(
            series=series,
            round=number,
            deadline_at=datetime(2026, 8, 29, 12, 0, tzinfo=UTC),
        )
        # Свой матч каждому туру: один и тот же матч дважды серия не принимает — он принёс бы
        # очки дважды (`fantasyroundmatch_unique_match`).
        FantasyRoundMatch.objects.create(
            round=fantasy_round,
            match=Match.objects.create(
                tournament=tournament,
                season=2026,
                round=number,
                home_team=home_team,
                away_team=away_team,
                kickoff_at=datetime(2026, 8, 29, 13, 0, tzinfo=UTC),
                status=Match.Status.SCHEDULED,
            ),
            series=series,
        )

    with CaptureQueriesContext(connection) as queries:
        payload = FantasySeriesSerializer(series).data

    assert len(payload["rounds"]) == 8

    # Две выборки шкалы (уровни и таблица) плюс одна — сама серия тура; на восьми турах
    # без кеша их было бы двадцать четыре.
    difficulty_queries = [
        query for query in queries.captured_queries if "fixturedifficultylevel" in query["sql"]
    ]
    assert len(difficulty_queries) == 1


def test_config_gives_scale(seeded_api: Client) -> None:
    """`/config/` отдаёт шкалу тем же ответом, что и зоны таблицы, — числом, цветом и подписью."""
    body = seeded_api.get("/api/v1/config/").json()

    levels = body["fixture_difficulty"]
    assert [level["level"] for level in levels] == [1, 2, 3, 4, 5]
    assert all(level["color"].startswith("#") for level in levels)
    assert all(level["name_kk"] and level["name_ru"] for level in levels)
    # Порогов в ответе нет намеренно: место в уровень переводит бэкенд.
    assert "position_from" not in levels[0]


def test_my_team_carries_difficulty(
    tournament: Tournament,
    series: FantasySeries,
    fantasy_round: FantasyRound,
    match: Match,
    scale: None,
) -> None:
    """Сложность доезжает и до «Моей команды» — то есть до карточки на газоне.

    Отдельным тестом от витрины серии, потому что путь другой: там тур сериализуется вручную
    внутри метода, здесь — объявленным полем, и контекст, из которого берётся шкала, приходит
    к нему не тем же способом. Ровно этот ответ читает поле состава.
    """
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    stand(tournament, match.home_team, position=1)
    stand(tournament, match.away_team, position=16)
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match, series=series)
    user = get_user_model().objects.create_user(username="fan", password="x")
    FantasyTeam.objects.create(user=user, series=series, name="Менің командам")

    body = (
        Client()
        .get(
            "/api/v1/fantasy/my-team/",
            headers={"authorization": f"Bearer {AccessToken.for_user(user)}"},
        )
        .json()
    )

    assert body["round"]["fixtures"][0]["home_difficulty"] == 1
    assert body["round"]["fixtures"][0]["away_difficulty"] == 5
