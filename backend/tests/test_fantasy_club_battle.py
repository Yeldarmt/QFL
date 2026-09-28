"""Критерии приёмки этапа 2 недели 12: клубы встречаются в туре по календарю лиги.

Битва клубов — механика не из ТЗ (`PROPOSALS.md` §1), и проверяется она по свойствам, ради
которых заведена, а не по тому, что функция что-то вернула.

Главное свойство — **средний балл, а не сумма**: клуб с тысячей болельщиков не должен
выигрывать у клуба с сотней самим фактом размера фанбазы. Второе — **порог участия**: у клуба
с двумя болельщиками среднее есть личный результат одного человека, и показанное числом оно
врало бы. Третье — **снимок принадлежности**: сыгранный тур остаётся за тем клубом, за
который человек болел в ТОМ туре.

Исход сверяется с ручным расчётом прямо в тестах — суммы подобраны так, чтобы среднее
считалось в уме (§1.3: ноль расхождений — единственная метрика доверия).
"""

from datetime import timedelta
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Team, Tournament
from apps.fantasy import battle
from apps.fantasy.battle import Outcome
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundFan,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.matches.models import Match

STANDINGS = "/api/v1/fantasy/club-battle/standings/"

# Бюджет запросов таблицы битвы — замерен, а не назначен. Четыре слагаемых: туры серии, пары
# всех туров, средние по парам «тур + клуб» одной группировкой и список подведённых туров.
# Ни одно из них не зависит ни от числа туров, ни от числа болельщиков — это и проверяет тест
# ниже, единственная защита обещания «цена ответа постоянна» от правки, вносящей запрос в цикл.
STANDINGS_BUDGET = 4


def battle_url(number: int) -> str:
    return f"/api/v1/fantasy/rounds/{number}/club-battle/"


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    """Серия с порогом в одного болельщика — чтобы порог проверялся там, где о нём тест.

    Боевой дефолт — пять (`FantasySeries.min_fans_per_club`), и сценарию, который про порог
    не спрашивает, пришлось бы заводить по пять команд на каждый клуб ради этого.
    """
    series.status = FantasySeries.Status.ACTIVE
    series.min_fans_per_club = 1
    series.save(update_fields=["status", "min_fans_per_club"])
    return series


@pytest.fixture
def clubs(home_team: Team, away_team: Team) -> list[Team]:
    """Четыре клуба — две пары: меньше двух пар не отличают «клуб не играет» от «нет тура»."""
    third = Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol", city="Костанай")
    fourth = Team.objects.create(name_kk="Елімай", name_ru="Елимай", name_en="Elimai", city="Семей")
    return [home_team, away_team, third, fourth]


@pytest.fixture
def played_round(active_series: FantasySeries) -> FantasyRound:
    return FantasyRound.objects.create(
        series=active_series,
        round=23,
        deadline_at=timezone.now() - timedelta(days=7),
        status=FantasyRound.Status.PROVISIONAL,
    )


def pair(
    tournament: Tournament,
    fantasy_round: FantasyRound,
    home: Team,
    away: Team,
    hours: int = 0,
) -> Match:
    """Матч календаря, привязанный к туру серии, — то, из чего и берётся пара битвы."""
    match = Match.objects.create(
        tournament=tournament,
        season=2026,
        round=fantasy_round.round,
        home_team=home,
        away_team=away,
        kickoff_at=fantasy_round.deadline_at + timedelta(hours=1 + hours),
        status=Match.Status.FINISHED,
    )
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    return match


def fan(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    club: Team | None,
    total: int | None,
    team: FantasyTeam | None = None,
) -> FantasyTeam:
    """Болельщик клуба с замороженной принадлежностью и, если он играл, итогом тура.

    Снимок пишется прямо, а не прогоном заморозки: заморозка — предмет этапа 1 и своих
    тестов, а здесь она была бы лишним условием в каждом сценарии.

    `team` передаётся, когда один и тот же человек играет НЕСКОЛЬКО туров, — а в жизни так и
    есть: строка принадлежности заводится ему на каждый тур серии.
    """
    if team is None:
        user = get_user_model().objects.create_user(
            username=f"fan{FantasyTeam.objects.count() + 1}", password="x", favorite_team=club
        )
        team = FantasyTeam.objects.create(user=user, series=series, name=f"Құрам {user.username}")
    FantasyRoundFan.objects.create(round=fantasy_round, team=team, club=club)
    if total is not None:
        FantasyRoundScore.objects.create(team=team, round=fantasy_round, points=total, total=total)
    return team


def outcomes(meetings: list[Any]) -> list[str]:
    return [meeting.outcome for meeting in meetings]


@pytest.mark.django_db
def test_a_settled_round_gives_every_pair_two_averages_and_an_outcome(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """WHEN тур подведён THEN у каждой пары тура есть средние обоих клубов и исход.

    Ручной расчёт: у хозяев 40 и 50 — среднее 45, у гостей 30 и 30 — среднее 30.
    """
    home, away, third, fourth = clubs
    pair(tournament, played_round, home, away)
    pair(tournament, played_round, third, fourth, hours=2)
    fan(active_series, played_round, home, 40)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 30)
    fan(active_series, played_round, away, 30)
    fan(active_series, played_round, third, 60)
    fan(active_series, played_round, fourth, 70)

    meetings = battle.round_battle(played_round).meetings

    assert [meeting.match.home_team_id for meeting in meetings] == [home.pk, third.pk]
    first = meetings[0]
    assert (first.home.average, first.home.fans) == (45, 2)
    assert (first.away.average, first.away.fans) == (30, 2)
    assert first.outcome == Outcome.HOME
    assert meetings[1].outcome == Outcome.AWAY


@pytest.mark.django_db
def test_the_bigger_fanbase_does_not_win_by_itself(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Очки клуба — среднее, а не сумма: вчетвером по 20 проигрывают одному с 60.

    Смысл механики целиком держится на этом: сумма превратила бы битву в перепись фанбазы,
    и клуб-гигант выигрывал бы каждый тур, не играя.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    for _ in range(4):
        fan(active_series, played_round, home, 20)
    fan(active_series, played_round, away, 60)

    meeting = battle.round_battle(played_round).meetings[0]

    assert (meeting.home.average, meeting.home.fans) == (20, 4)
    assert (meeting.away.average, meeting.away.fans) == (60, 1)
    assert meeting.outcome == Outcome.AWAY


@pytest.mark.django_db
def test_a_club_under_the_threshold_did_not_play_rather_than_lost(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """WHEN у клуба меньше порога болельщиков THEN встреча не состоялась, а не проиграна.

    Отменяется она у ОБЕИХ сторон: у соперника нет вины в том, что за клуб играют двое, и
    техническая победа была бы наградой за чужую малочисленность.
    """
    active_series.min_fans_per_club = 3
    active_series.save(update_fields=["min_fans_per_club"])
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    for _ in range(3):
        fan(active_series, played_round, home, 90)
    fan(active_series, played_round, away, 10)

    rows = {row.club.pk: row for row in battle.standings(active_series)}

    assert battle.round_battle(played_round).meetings[0].outcome == Outcome.SKIPPED
    assert (rows[home.pk].played, rows[home.pk].points) == (0, 0)
    assert (rows[away.pk].played, rows[away.pk].points) == (0, 0)


@pytest.mark.django_db
def test_moving_the_threshold_changes_the_result_without_a_release(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """WHEN администратор поменял порог THEN расчёт меняется без релиза.

    Проверяется тем же вызовом до и после правки строки в БД: встреча нигде не хранится, и
    новый порог обязан действовать немедленно, а не со следующего пересчёта очков.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    assert battle.round_battle(played_round).meetings[0].outcome == Outcome.HOME

    active_series.min_fans_per_club = 2
    active_series.save(update_fields=["min_fans_per_club"])

    refreshed = FantasyRound.objects.get(pk=played_round.pk)
    assert battle.round_battle(refreshed).meetings[0].outcome == Outcome.SKIPPED


@pytest.mark.django_db
def test_a_double_round_gives_the_club_two_meetings(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """WHEN тур сдвоенный THEN у клуба две встречи, по одной на пару.

    Признака «сдвоенный» нигде нет и не заводится: он уже выражен двумя парами тура.
    """
    home, away, third, _ = clubs
    pair(tournament, played_round, home, away)
    pair(tournament, played_round, third, home, hours=2)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    fan(active_series, played_round, third, 60)

    meetings = battle.round_battle(played_round).meetings
    rows = {row.club.pk: row for row in battle.standings(active_series)}

    assert len(meetings) == 2
    assert outcomes(meetings) == [Outcome.HOME, Outcome.HOME]
    assert (rows[home.pk].played, rows[home.pk].won, rows[home.pk].lost) == (2, 1, 1)
    assert rows[home.pk].average_total == 100


@pytest.mark.django_db
def test_a_club_out_of_the_round_has_no_meeting_and_keeps_its_run(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """WHEN клуб в туре не играет THEN встречи нет, и серия битвы не прерывается.

    Клуб, пропустивший тур, приходит во второй с теми же очками — пропуск не обнуляет и не
    штрафует, потому что играть было не с кем по календарю, а не по его вине.
    """
    home, away, third, fourth = clubs
    second_round = FantasyRound.objects.create(
        series=active_series,
        round=24,
        deadline_at=timezone.now() - timedelta(days=3),
        status=FantasyRound.Status.PROVISIONAL,
    )
    pair(tournament, played_round, home, away)
    pair(tournament, second_round, third, fourth)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    fan(active_series, second_round, third, 30)
    fan(active_series, second_round, fourth, 20)

    assert len(battle.round_battle(second_round).meetings) == 1
    rows = {row.club.pk: row for row in battle.standings(active_series)}
    assert (rows[home.pk].played, rows[home.pk].points) == (1, 3)
    assert (rows[third.pk].played, rows[third.pk].points) == (1, 3)


@pytest.mark.django_db
def test_an_unsettled_round_is_upcoming_not_nil_nil(
    active_series: FantasySeries, tournament: Tournament, clubs: list[Team]
) -> None:
    """WHEN тур не подведён THEN встреча показывается предстоящей, а не с нулями.

    Ноль означал бы «сыграли и не набрали», и экран предстоящего тура выглядел бы так, будто
    битва уже прошла и кончилась ничьей 0:0.
    """
    home, away, *_ = clubs
    upcoming = FantasyRound.objects.create(
        series=active_series, round=24, deadline_at=timezone.now() + timedelta(days=3)
    )
    pair(tournament, upcoming, home, away)
    fan(active_series, upcoming, home, None)
    fan(active_series, upcoming, away, None)

    meeting = battle.round_battle(upcoming).meetings[0]

    assert meeting.outcome == Outcome.UPCOMING
    assert (meeting.home.average, meeting.away.average) == (None, None)


@pytest.mark.django_db
def test_only_fans_who_actually_played_count(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Болельщик без итога тура не тянет среднее вниз и не добирает клубу порог.

    Решение kickoff этапа 2: объявить клуб — не то же самое, что сыграть за него. Иначе
    трое объявивших и один сыгравший дали бы клубу и порог, и среднее, поделённое на
    четверых, — то есть вчетверо меньше того, что человек набрал.
    """
    active_series.min_fans_per_club = 2
    active_series.save(update_fields=["min_fans_per_club"])
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    fan(active_series, played_round, home, 60)
    fan(active_series, played_round, home, None)
    fan(active_series, played_round, home, None)
    fan(active_series, played_round, away, 20)
    fan(active_series, played_round, away, 40)

    meeting = battle.round_battle(played_round).meetings[0]

    assert (meeting.home.average, meeting.home.fans) == (60, 1)
    assert (meeting.away.average, meeting.away.fans) == (30, 2)
    assert meeting.outcome == Outcome.SKIPPED


@pytest.mark.django_db
def test_a_fan_without_a_club_belongs_to_no_side(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Болельщик, не объявивший клуб, не попадает ни в чьё среднее.

    Пустой клуб в снимке — законный исход этапа 1, и приписать его сторонам встречи нечем.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, None, 1)
    fan(active_series, played_round, away, 40)

    meeting = battle.round_battle(played_round).meetings[0]

    assert (meeting.home.fans, meeting.away.fans) == (1, 1)
    assert (meeting.home.average, meeting.away.average) == (50, 40)


@pytest.mark.django_db
def test_the_round_is_judged_by_the_frozen_club_not_the_current_one(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Смена любимого клуба не переписывает сыгранный тур.

    Ради этого свойства этап 1 и заводил снимок: читай битва живой справочник — и каждая
    смена клуба задним числом меняла бы уже сыгранные встречи.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    supporter = fan(active_series, played_round, home, 90)
    fan(active_series, played_round, away, 10)

    supporter.user.favorite_team = away
    supporter.user.save(update_fields=["favorite_team"])

    meeting = battle.round_battle(played_round).meetings[0]

    assert (meeting.home.average, meeting.home.fans) == (90, 1)
    assert (meeting.away.average, meeting.away.fans) == (10, 1)
    assert meeting.outcome == Outcome.HOME


@pytest.mark.django_db
def test_the_average_rounds_the_same_way_the_home_screen_does(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Половина округляется от нуля — тем же `rounds.average_points`, что и среднее тура.

    Исход при этом сравнивается по ПОКАЗАННОМУ числу: 42 и 43 из 42.5 и 43.0 — победа
    гостей, а не ничья по точным значениям.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    fan(active_series, played_round, home, 42)
    fan(active_series, played_round, home, 43)
    fan(active_series, played_round, away, 43)

    meeting = battle.round_battle(played_round).meetings[0]

    assert (meeting.home.average, meeting.away.average) == (43, 43)
    assert meeting.outcome == Outcome.DRAW


@pytest.mark.django_db
def test_the_table_counts_three_for_a_win_and_one_for_a_draw(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Таблица за серию считается 3-1-0, как настоящая таблица КПЛ.

    Два тура: в первом хозяева выигрывают, во втором те же клубы играют вничью. Ручной
    расчёт — 3+1 против 0+1.
    """
    home, away, *_ = clubs
    second_round = FantasyRound.objects.create(
        series=active_series,
        round=24,
        deadline_at=timezone.now() - timedelta(days=3),
        status=FantasyRound.Status.PROVISIONAL,
    )
    pair(tournament, played_round, home, away)
    pair(tournament, second_round, away, home)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    fan(active_series, second_round, home, 33)
    fan(active_series, second_round, away, 33)

    rows = {row.club.pk: row for row in battle.standings(active_series)}

    assert (rows[home.pk].won, rows[home.pk].drawn, rows[home.pk].points) == (1, 1, 4)
    assert (rows[away.pk].won, rows[away.pk].drawn, rows[away.pk].points) == (0, 1, 1)
    assert (rows[home.pk].place, rows[away.pk].place) == (1, 2)
    assert rows[home.pk].average_total == 83


@pytest.mark.django_db
def test_clubs_level_on_points_and_averages_share_a_place(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Равные делят место, следующее пропускается — то же правило «1, 1, 3», что и в лигах.

    Две пары, обе выигрывают хозяева с одинаковым средним: два первых места и третье у
    проигравших.
    """
    home, away, third, fourth = clubs
    pair(tournament, played_round, home, away)
    pair(tournament, played_round, third, fourth, hours=2)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 20)
    fan(active_series, played_round, third, 50)
    fan(active_series, played_round, fourth, 20)

    places = [row.place for row in battle.standings(active_series)]

    assert places == [1, 1, 3, 3]


@pytest.mark.django_db
def test_a_club_that_has_not_played_yet_still_stands_in_the_table(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Клуб без состоявшихся встреч стоит в таблице с нулями, а не исчезает из неё.

    «Ещё не играл» и «выбыл из списка» человек читает по-разному, и пустая строка честнее
    отсутствующей: клуб в серии есть, просто его встреча не состоялась.
    """
    active_series.min_fans_per_club = 2
    active_series.save(update_fields=["min_fans_per_club"])
    home, away, third, fourth = clubs
    pair(tournament, played_round, home, away)
    pair(tournament, played_round, third, fourth, hours=2)
    for club in (home, away):
        fan(active_series, played_round, club, 50)
        fan(active_series, played_round, club, 50)
    fan(active_series, played_round, third, 70)
    fan(active_series, played_round, fourth, 10)

    rows = {row.club.pk: row for row in battle.standings(active_series)}

    assert set(rows) == {home.pk, away.pk, third.pk, fourth.pk}
    assert (rows[third.pk].played, rows[third.pk].points, rows[third.pk].average_total) == (0, 0, 0)


@pytest.mark.django_db
def test_the_round_endpoint_names_my_club_and_every_meeting(
    api: Client,
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Контракт тура: пары, средние, исход, порог числом и свой клуб идентификатором."""
    home, away, *_ = clubs
    match = pair(tournament, played_round, home, away)
    supporter = fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    headers = {"Authorization": f"Bearer {AccessToken.for_user(supporter.user)}"}

    response = api.get(battle_url(played_round.round), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["round"] == played_round.round
    assert body["my_club"] == home.pk
    assert body["threshold"] == active_series.min_fans_per_club
    assert body["meetings"] == [
        {
            "match": match.pk,
            "home": {"club": home.pk, "average": 50, "fans": 1},
            "away": {"club": away.pk, "average": 40, "fans": 1},
            "outcome": Outcome.HOME.value,
        }
    ]


@pytest.mark.django_db
def test_before_the_deadline_my_club_comes_from_the_profile(
    api: Client,
    active_series: FantasySeries,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """У предстоящего тура снимка ещё нет, и свой клуб берётся из профиля.

    Без этого экран не смог бы открыться встречей своего клуба в ТЕКУЩЕМ туре — а ровно за
    этим его и открывают.
    """
    home, away, *_ = clubs
    upcoming = FantasyRound.objects.create(
        series=active_series, round=24, deadline_at=timezone.now() + timedelta(days=3)
    )
    pair(tournament, upcoming, home, away)
    user = get_user_model().objects.create_user(
        username="waiting", password="x", favorite_team=away
    )
    FantasyTeam.objects.create(user=user, series=active_series, name="Күту")
    headers = {"Authorization": f"Bearer {AccessToken.for_user(user)}"}

    body = api.get(battle_url(upcoming.round), headers=headers).json()

    assert body["my_club"] == away.pk
    assert body["meetings"][0]["outcome"] == Outcome.UPCOMING.value


@pytest.mark.django_db
def test_the_standings_endpoint_returns_the_table_in_order(
    api: Client,
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Контракт таблицы: строки по местам, без страниц — клубов в сезоне шестнадцать."""
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    supporter = fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)
    headers = {"Authorization": f"Bearer {AccessToken.for_user(supporter.user)}"}

    response = api.get(STANDINGS, headers=headers)

    assert response.status_code == 200
    assert response.json() == [
        {
            "club": home.pk,
            "place": 1,
            "played": 1,
            "won": 1,
            "drawn": 0,
            "lost": 0,
            "points": 3,
            "average_total": 50,
        },
        {
            "club": away.pk,
            "place": 2,
            "played": 1,
            "won": 0,
            "drawn": 0,
            "lost": 1,
            "points": 0,
            "average_total": 40,
        },
    ]


@pytest.mark.django_db
def test_the_table_costs_the_same_on_one_round_and_on_eight(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
    django_assert_max_num_queries: Any,
) -> None:
    """Цена таблицы не растёт с числом туров: средние считаются группировкой в базе.

    Замер, а не рассуждение: запрос, внесённый в цикл по турам, иначе прошёл бы молча — на
    стенде туров восемь, и заметить восьмикратную цену было бы нечем.
    """
    home, away, *_ = clubs
    pair(tournament, played_round, home, away)
    fan(active_series, played_round, home, 50)
    fan(active_series, played_round, away, 40)

    with django_assert_max_num_queries(STANDINGS_BUDGET) as first:
        battle.standings(active_series)

    for number in range(24, 31):
        later = FantasyRound.objects.create(
            series=active_series,
            round=number,
            deadline_at=timezone.now() - timedelta(days=31 - number),
            status=FantasyRound.Status.PROVISIONAL,
        )
        pair(tournament, later, away, home)
        fan(active_series, later, home, 50)
        fan(active_series, later, away, 40)

    with django_assert_max_num_queries(STANDINGS_BUDGET) as second:
        rows = battle.standings(active_series)

    assert len(first.captured_queries) == len(second.captured_queries)
    assert {row.club.pk: row.played for row in rows} == {home.pk: 8, away.pk: 8}


@pytest.mark.django_db
def test_a_fan_of_many_rounds_counts_once_in_each(
    active_series: FantasySeries,
    played_round: FantasyRound,
    tournament: Tournament,
    clubs: list[Team],
) -> None:
    """Один человек, игравший три тура, входит в среднее каждого тура ровно раз.

    Так и устроена жизнь: строка принадлежности заводится болельщику на КАЖДЫЙ тур серии, и
    подшей средние по одной команде вместо пары «команда + тур» — итог одного тура размножился
    бы на всю его историю. Ручной расчёт: у хозяев по 60 в каждом туре, у гостей по 30, то
    есть три победы хозяев и девять очков, а не одна встреча с утроенными числами.
    """
    home, away, *_ = clubs
    rounds = [played_round]
    for number in (24, 25):
        rounds.append(
            FantasyRound.objects.create(
                series=active_series,
                round=number,
                deadline_at=timezone.now() - timedelta(days=30 - number),
                status=FantasyRound.Status.PROVISIONAL,
            )
        )
    supporter, rival = None, None
    for fantasy_round in rounds:
        pair(tournament, fantasy_round, home, away)
        supporter = fan(active_series, fantasy_round, home, 60, team=supporter)
        rival = fan(active_series, fantasy_round, away, 30, team=rival)

    for fantasy_round in rounds:
        meeting = battle.round_battle(fantasy_round).meetings[0]
        assert (meeting.home.average, meeting.home.fans) == (60, 1)
        assert (meeting.away.average, meeting.away.fans) == (30, 1)

    rows = {row.club.pk: row for row in battle.standings(active_series)}
    assert (rows[home.pk].played, rows[home.pk].won, rows[home.pk].points) == (3, 3, 9)
    assert rows[home.pk].average_total == 180
