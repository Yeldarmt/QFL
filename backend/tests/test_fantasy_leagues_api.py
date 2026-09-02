"""`/api/v1/fantasy/leagues/…` — лиги, вступление по коду и таблицы (§4.4, §6.3).

Проверяются критерии приёмки этапа 5 недели 5 по КОНТРАКТУ: что код выдан случайно и не
подсказывает существование лиги, что лимит в сто человек не обходится, что повторное
вступление безразлично, что места в таблице считаются принятым правилом, а участие в общей
и клубной лигах выводится из факта, а не из строки.

Отдельная тема этих тестов — что НЕ должно быть видно: приватная мини-лига чужому и
существование лиги тому, кто угадывает код. Оба сценария проверяются ответом целиком, а не
кодом статуса: разница между «нет такой лиги» и «есть, но не для вас» утекает телом.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Team
from apps.fantasy import leagues as league_services
from apps.fantasy.leagues import (
    INVITE_CODE_ALPHABET,
    INVITE_CODE_LENGTH,
    MINI_LEAGUE_LIMIT,
    LeagueCodeError,
    generate_invite_code,
    setup_series_leagues,
)
from apps.fantasy.models import (
    FantasyLeague,
    FantasyLeagueEntry,
    FantasyPointsAdjustment,
    FantasyRound,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.recalculation import apply_adjustments
from apps.matches.models import Match

LEAGUES = "/api/v1/fantasy/leagues/"
JOIN = "/api/v1/fantasy/leagues/join/"
ME = "/api/v1/me/"

# Бюджет запросов экрана «Мои лиги» — замерен, а не назначен. Двенадцать складываются из
# постоянных слагаемых: пользователь по токену, текущая серия, своя команда, её владелец
# ради любимого клуба, своя сумма очков, список автоматических лиг, по два запроса на общую
# и клубную (размер и число обогнавших), список мини-лиг и один групповой запрос на размер и
# место во ВСЕХ мини-лигах сразу. Ни одно слагаемое не зависит от числа лиг — это и
# проверяет тест ниже.
BUDGET = 12


def standings_url(league: FantasyLeague) -> str:
    return f"/api/v1/fantasy/leagues/{league.pk}/standings/"


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.fixture
def make_player(active_series: FantasySeries):  # type: ignore[no-untyped-def]
    """Игрок с командой в текущей серии и готовым заголовком авторизации.

    Через `AccessToken.for_user`, а не через вход по SMS: путь входа проверяется своими
    тестами, а здесь он был бы четырьмя лишними запросами в каждом сценарии.
    """
    created = 0

    def make(
        name: str | None = None, favorite: Team | None = None
    ) -> tuple[FantasyTeam, dict[str, str]]:
        nonlocal created
        created += 1
        user = get_user_model().objects.create_user(
            username=f"fan{created}", password="x", favorite_team=favorite
        )
        team = FantasyTeam.objects.create(
            user=user, series=active_series, name=name or f"Команда {created}"
        )
        return team, {"Authorization": f"Bearer {AccessToken.for_user(user)}"}

    return make


def scored_round(series: FantasySeries, number: int, days: int) -> FantasyRound:
    """Сыгранный тур серии с дедлайном, отстоящим от сегодняшнего дня на `days`.

    Статус — `provisional`, а не умолчание `upcoming`: «посчитанный тур» означает
    сыгранный, и таблица лиги отличает одно от другого (`leagues.PLAYED_STATUSES`).
    """
    return FantasyRound.objects.create(
        series=series,
        round=number,
        deadline_at=timezone.now() - timedelta(days=days),
        status=FantasyRound.Status.PROVISIONAL,
    )


def score(team: FantasyTeam, fantasy_round: FantasyRound, total: int) -> None:
    FantasyRoundScore.objects.create(team=team, round=fantasy_round, points=total, total=total)


@pytest.mark.django_db
def test_invite_code_is_random_and_readable() -> None:
    """Критерий: код выдан криптографическим генератором и не повторяет существующий.

    Случайность источника тестом не доказывается — доказывается отсутствие повторов на
    выборке и алфавит, из которого выброшены неразличимые на слух и на вид знаки: код
    диктуют в чат голосом, и «ноль или буква O» — не мелочь, а несостоявшееся вступление.
    """
    codes = {generate_invite_code() for _ in range(500)}

    assert len(codes) == 500
    assert all(len(code) == INVITE_CODE_LENGTH for code in codes)
    assert set("".join(codes)) <= set(INVITE_CODE_ALPHABET)
    assert not set(INVITE_CODE_ALPHABET) & set("01OI")


@pytest.mark.django_db
def test_created_league_returns_its_code_and_counts_the_creator(
    api: Client, make_player: Any
) -> None:
    """Создание мини-лиги: код в ответе, создатель уже внутри и уже первый."""
    _, headers = make_player()

    response = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Достар"
    assert body["kind"] == FantasyLeague.Kind.MINI
    assert len(body["invite_code"]) == INVITE_CODE_LENGTH
    assert (body["members_count"], body["my_place"]) == (1, 1)
    assert FantasyLeagueEntry.objects.count() == 1


@pytest.mark.django_db
def test_joining_twice_is_neither_an_error_nor_a_second_entry(
    api: Client, make_player: Any
) -> None:
    """Критерий: повторное вступление — не ошибка и не вторая строка участия.

    Диплинк приглашения (§4.4) открывает приложение с подставленным кодом, и человек,
    нажавший ссылку из чата дважды, не делает ничего неправильного.
    """
    _, owner_headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers
    ).json()["invite_code"]
    _, guest_headers = make_player()

    first = api.post(JOIN, {"code": code}, content_type="application/json", headers=guest_headers)
    second = api.post(JOIN, {"code": code}, content_type="application/json", headers=guest_headers)

    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json()["members_count"] == 2
    assert FantasyLeagueEntry.objects.count() == 2


@pytest.mark.django_db
def test_lowercase_code_still_joins(api: Client, make_player: Any) -> None:
    """Код набирают руками: регистр клавиатуры — не другой код, а тот же."""
    _, owner_headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers
    ).json()["invite_code"]
    _, guest_headers = make_player()

    response = api.post(
        JOIN, {"code": f"  {code.lower()} "}, content_type="application/json", headers=guest_headers
    )

    assert response.status_code == 200
    assert FantasyLeagueEntry.objects.count() == 2


@pytest.mark.django_db
def test_wrong_code_does_not_say_whether_such_a_league_exists(
    api: Client, make_player: Any
) -> None:
    """Критерий: отказ не сообщает, существует ли лига с таким кодом.

    Проверяется тело целиком: разница между «нет такой лиги» и «есть, но не ваша» утекла бы
    именно телом, а не кодом ответа, и превратила бы перебор кодов в список лиг.
    """
    _, owner_headers = make_player()
    api.post(LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers)
    _, guest_headers = make_player()

    response = api.post(
        JOIN, {"code": "ZZZZZZZZ"}, content_type="application/json", headers=guest_headers
    )

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "league_code_invalid"
    assert "Достар" not in body["detail"]
    assert FantasyLeagueEntry.objects.count() == 1


@pytest.mark.django_db
def test_empty_code_does_not_join_an_automatic_league(
    active_series: FantasySeries, make_player: Any
) -> None:
    """Пустой код не должен совпадать с общей лигой, у которой `invite_code` пуст.

    Проверяется на сервисе, а не на эндпоинте: до сервиса пустая строка не доходит —
    сериализатор отклоняет её раньше. Но защита от совпадения обязана жить там, где идёт
    выборка по коду, иначе следующий вызывающий (админка, команда, задача) обойдёт её молча.
    """
    FantasyLeague.objects.create(
        series=active_series, kind=FantasyLeague.Kind.GLOBAL, name="", invite_code=""
    )
    team, _ = make_player()

    with pytest.raises(LeagueCodeError):
        league_services.join_by_code(team, "   ")

    assert FantasyLeagueEntry.objects.count() == 0


@pytest.mark.django_db
def test_hundred_and_first_member_is_refused(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: в мини-лигу с сотней участников сто первый не входит (§4.4)."""
    owner, owner_headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers
    ).json()["invite_code"]
    league = FantasyLeague.objects.get(invite_code=code)

    user_model = get_user_model()
    users = user_model.objects.bulk_create(
        [user_model(username=f"crowd{index}") for index in range(MINI_LEAGUE_LIMIT - 1)]
    )
    teams = FantasyTeam.objects.bulk_create(
        [
            FantasyTeam(user=user, series=active_series, name=f"Команда {user.username}")
            for user in users
        ]
    )
    FantasyLeagueEntry.objects.bulk_create(
        [FantasyLeagueEntry(league=league, team=team) for team in teams]
    )
    assert FantasyLeagueEntry.objects.filter(league=league).count() == MINI_LEAGUE_LIMIT

    _, late_headers = make_player()
    response = api.post(JOIN, {"code": code}, content_type="application/json", headers=late_headers)

    assert response.status_code == 400
    assert response.json()["code"] == "league_full"
    assert FantasyLeagueEntry.objects.filter(league=league).count() == MINI_LEAGUE_LIMIT
    assert owner.league_entries.count() == 1


@pytest.mark.django_db
def test_code_from_another_series_is_refused_by_its_own_code(
    api: Client, active_series: FantasySeries, make_player: Any, tournament: Any
) -> None:
    """Критерий: команда чужой серии в лигу не вступает.

    Достижимо это ровно одним способом: код мини-лиги прошлой серии, присланный в новой.
    Отказ здесь отличается от «кода не существует» намеренно — спрашивающий код уже держит,
    и подсказка «это лига прошлой серии» не выдаёт тайны, зато избавляет от поиска опечатки.
    """
    _, owner_headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers
    ).json()["invite_code"]

    # Новая серия становится текущей: свежий сезон вперёд (`series.current_series`).
    next_series = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Көктемгі сериясы",
        name_ru="Весенняя серия",
        name_en="Spring series",
        season=2027,
        start_round=1,
        end_round=8,
        budget=Decimal("100.0"),
        status=FantasySeries.Status.ACTIVE,
    )
    user = get_user_model().objects.create_user(username="newcomer", password="x")
    FantasyTeam.objects.create(user=user, series=next_series, name="Жаңа")
    headers = {"Authorization": f"Bearer {AccessToken.for_user(user)}"}

    response = api.post(JOIN, {"code": code}, content_type="application/json", headers=headers)

    assert response.status_code == 400
    assert response.json()["code"] == "league_foreign_series"
    assert FantasyLeagueEntry.objects.count() == 1


@pytest.mark.django_db
def test_standings_share_places_and_count_the_change_against_the_previous_round(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: равные суммы делят место, следующее пропускается, изменение — за тур.

    Два тура подряд, и во втором порядок переворачивается: только так проверяется, что
    «изменение места» считается против ПРЕДЫДУЩЕГО тура, а не против нуля и не против
    текущего. Ничья в первом туре нужна для правила 1, 1, 3.
    """
    first_team, headers = make_player(name="Алға")
    second_team, second_headers = make_player(name="Батыр")
    third_team, third_headers = make_player(name="Восход")
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]
    for guest in (second_headers, third_headers):
        api.post(JOIN, {"code": code}, content_type="application/json", headers=guest)

    earlier = scored_round(active_series, 23, days=9)
    later = scored_round(active_series, 24, days=2)
    for team, points in ((first_team, 10), (second_team, 10), (third_team, 5)):
        score(team, earlier, points)
    for team, points in ((first_team, 1), (second_team, 20), (third_team, 30)):
        score(team, later, points)

    league = FantasyLeague.objects.get(invite_code=code)
    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert [(row["team"]["name"], row["place"]) for row in rows] == [
        ("Восход", 1),
        ("Батыр", 2),
        ("Алға", 3),
    ]
    assert [row["total"] for row in rows] == [35, 30, 11]
    assert [row["round_points"] for row in rows] == [30, 20, 1]
    # Места после первого тура: 1, 1, 3 — вот откуда +2 у третьей команды и −2 у первой.
    assert [row["place_change"] for row in rows] == [2, -1, -2]


@pytest.mark.django_db
def test_manual_adjustment_moves_the_league_table(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Ручная корректировка (§4.3) доезжает до таблицы лиги сама, без своего кода в лигах.

    Это и есть довод, по которому корректировка складывается в `FantasyRoundScore.total`, а
    не живёт своим слоем: таблица лиги, сумма за серию и расшифровка читают одно число.
    Проверяется здесь, а не только в тестах пересчёта, потому что «подхватится само» —
    обещание об этом файле, и защищать его должен этот файл.
    """
    leader, headers = make_player(name="Алға")
    chaser, chaser_headers = make_player(name="Батыр")
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]
    api.post(JOIN, {"code": code}, content_type="application/json", headers=chaser_headers)

    round_23 = scored_round(active_series, 23, days=2)
    score(leader, round_23, 30)
    score(chaser, round_23, 25)
    league = FantasyLeague.objects.get(invite_code=code)

    staff = get_user_model().objects.create_user(username="admin", password="x", is_staff=True)
    FantasyPointsAdjustment.objects.create(
        team=leader,
        round=round_23,
        delta=-10,
        comment="Гол отменён судейским комитетом после апелляции.",
        author=staff,
    )
    apply_adjustments(round_23)

    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert [(row["team"]["name"], row["place"], row["total"]) for row in rows] == [
        ("Батыр", 1, 25),
        ("Алға", 2, 20),
    ]


@pytest.mark.django_db
def test_equal_totals_share_the_place_and_the_next_one_is_skipped(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: равные суммы делят место, следующее за ними пропускается — 1, 1, 3.

    Проверяется на живой таблице, а не только через изменение места: ничья — единственный
    случай, в котором принятый порядок отличается от «мест без пропусков», и таблица из
    трёх разных сумм не отличила бы их вовсе.
    """
    first_team, headers = make_player(name="Алға")
    second_team, second_headers = make_player(name="Батыр")
    third_team, third_headers = make_player(name="Восход")
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]
    for guest in (second_headers, third_headers):
        api.post(JOIN, {"code": code}, content_type="application/json", headers=guest)

    fantasy_round = scored_round(active_series, 23, days=2)
    for team, points in ((first_team, 40), (second_team, 40), (third_team, 12)):
        score(team, fantasy_round, points)

    league = FantasyLeague.objects.get(invite_code=code)
    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert [row["place"] for row in rows] == [1, 1, 3]
    assert [row["total"] for row in rows] == [40, 40, 12]
    assert {row["team"]["name"] for row in rows[:2]} == {"Алға", "Батыр"}


@pytest.mark.django_db
def test_place_change_is_empty_until_there_is_a_previous_round(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """До второго тура изменению места не с чем сравниваться, и ноль тут соврал бы.

    Ноль читается как «место не менялось» — а на первом туре менять было не с чего.
    """
    team, headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]
    score(team, scored_round(active_series, 23, days=2), 10)

    league = FantasyLeague.objects.get(invite_code=code)
    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert rows[0]["place_change"] is None
    assert (rows[0]["place"], rows[0]["total"], rows[0]["round_points"]) == (1, 10, 10)


@pytest.mark.django_db
def test_open_round_is_not_the_round_the_table_counts_points_for(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: «очки за тур» берутся у сыгранного тура, а не у открытого.

    Строка итога появляется у тура РАНЬШЕ, чем он начался: пересчёт берёт каждый
    незафиксированный тур, включая открытый, и пишет команде цену её трансферов —
    минус четыре за два трансфера. Без разделения «есть итог» и «тур играли» последним
    посчитанным туром становился бы открытый: очки за тур показывались бы нулём у всех,
    кроме заплативших за трансферы, а изменение места считалось бы против позапрошлого
    тура. Найдено на дев-фикстуре этапа 7 недели 6, до правки — на живых данных.
    """
    team, headers = make_player(name="Алға")
    rival, rival_headers = make_player(name="Батыр")
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]
    api.post(JOIN, {"code": code}, content_type="application/json", headers=rival_headers)

    played = scored_round(active_series, 23, days=2)
    score(team, played, 30)
    score(rival, played, 10)
    # Открытый тур с итогом, в котором уже списана цена трансферов, — ровно то состояние,
    # которое пересчёт создаёт в базе за неделю до первого матча.
    upcoming = FantasyRound.objects.create(
        series=active_series, round=24, deadline_at=timezone.now() + timedelta(days=5)
    )
    FantasyRoundScore.objects.create(team=team, round=upcoming, points=0, transfer_cost=4, total=-4)

    league = FantasyLeague.objects.get(invite_code=code)
    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert [(row["team"]["name"], row["round_points"]) for row in rows] == [
        ("Алға", 30),
        ("Батыр", 10),
    ]
    # Цена трансферов из суммы за серию не выпадает: заплачено — значит заплачено.
    assert [row["total"] for row in rows] == [26, 10]
    # Изменению места по-прежнему не с чем сравниваться: сыгранный тур один.
    assert [row["place_change"] for row in rows] == [None, None]


@pytest.mark.django_db
def test_locked_round_counts_no_more_than_an_open_one(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: заморозка составов — ещё не игра, и «очки за тур» она не даёт.

    `locked` — это прошедший дедлайн при не начавшихся матчах (§4.1: состав
    закрывается за 60 минут до первого). Очков в таком туре нет ни у кого, а строка итога
    уже есть — её пишет тот же пересчёт, что и открытому туру. Разница с `upcoming` только
    в том, что здесь дедлайн УЖЕ прошёл, то есть по времени тур выглядит сыгранным: без
    проверки статуса таблица считала бы последним посчитанным именно его.
    """
    team, headers = make_player(name="Алға")
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=headers
    ).json()["invite_code"]

    played = scored_round(active_series, 23, days=9)
    score(team, played, 30)
    locked = FantasyRound.objects.create(
        series=active_series,
        round=24,
        deadline_at=timezone.now() - timedelta(minutes=30),
        status=FantasyRound.Status.LOCKED,
    )
    score(team, locked, 0)

    league = FantasyLeague.objects.get(invite_code=code)
    row = api.get(standings_url(league), headers=headers).json()["results"][0]

    # Очки за тур — из сыгранного 23-го, а не нули из замороженного 24-го.
    assert row["round_points"] == 30
    # И сравнивать место по-прежнему не с чем: сыгранный тур ровно один.
    assert row["place_change"] is None


@pytest.mark.django_db
def test_club_league_follows_the_favourite_club_without_any_manual_action(
    api: Client,
    active_series: FantasySeries,
    match: Match,
    home_team: Team,
    away_team: Team,
    make_player: Any,
) -> None:
    """Критерий: выбран любимый клуб — состоишь в его лиге; сменил — состоишь в новой.

    Смена идёт настоящим `PATCH /me/`, а не правкой модели: именно этот путь и есть то
    место, где материализованное участие пришлось бы переносить руками, — а выводимое не
    требует ничего.
    """
    setup_series_leagues(active_series)
    _, headers = make_player(favorite=home_team)

    before = {league["kind"]: league for league in api.get(LEAGUES, headers=headers).json()}
    assert before[FantasyLeague.Kind.CLUB]["club"]["id"] == home_team.pk
    assert before[FantasyLeague.Kind.CLUB]["name"] is None

    moved = api.patch(
        ME, {"favorite_team": away_team.pk}, content_type="application/json", headers=headers
    )
    assert moved.status_code == 200

    after = {league["kind"]: league for league in api.get(LEAGUES, headers=headers).json()}
    assert after[FantasyLeague.Kind.CLUB]["club"]["id"] == away_team.pk


@pytest.mark.django_db
def test_global_league_holds_every_team_of_the_series_and_ranks_them(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Общая лига — все участники серии, без единой строки участия (§4.4)."""
    setup_series_leagues(active_series)
    leader, leader_headers = make_player(name="Алға")
    chaser, _ = make_player(name="Батыр")
    fantasy_round = scored_round(active_series, 23, days=2)
    score(leader, fantasy_round, 40)
    score(chaser, fantasy_round, 90)

    cards = api.get(LEAGUES, headers=leader_headers).json()
    overall = next(card for card in cards if card["kind"] == FantasyLeague.Kind.GLOBAL)

    assert (overall["members_count"], overall["my_place"]) == (2, 2)
    assert overall["invite_code"] is None
    assert FantasyLeagueEntry.objects.count() == 0


@pytest.mark.django_db
def test_league_list_does_not_grow_with_the_number_of_mini_leagues(
    api: Client,
    active_series: FantasySeries,
    match: Match,
    home_team: Team,
    make_player: Any,
    django_assert_max_num_queries: Any,
) -> None:
    """Цена экрана «Мои лиги» не должна расти по числу лиг.

    Свойство, а не число: место и размер ВСЕХ мини-лиг считаются одним запросом с
    группировкой, поэтому бюджет проверяется дважды — на пяти лигах и на тридцати. Запрос на
    лигу вернулся бы линейным ростом, и заметить это на пяти лигах разработчика было бы
    нечем, а у пользователя с тридцатью экран открывался бы секунду.
    """
    setup_series_leagues(active_series)
    team, headers = make_player(favorite=home_team)
    for index in range(5):
        api.post(
            LEAGUES, {"name": f"Лига {index}"}, content_type="application/json", headers=headers
        )

    with django_assert_max_num_queries(BUDGET) as first:
        assert api.get(LEAGUES, headers=headers).status_code == 200

    for index in range(5, 30):
        api.post(
            LEAGUES, {"name": f"Лига {index}"}, content_type="application/json", headers=headers
        )

    with django_assert_max_num_queries(BUDGET) as second:
        assert len(api.get(LEAGUES, headers=headers).json()) == 32

    assert len(first.captured_queries) == len(second.captured_queries)


@pytest.mark.django_db
def test_mini_league_standings_are_invisible_to_outsiders(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Приватная лига не открывается перебором идентификаторов.

    Отказ — тот же `league_not_found`, что и у несуществующей лиги: идентификаторы идут
    подряд, и отличимый отказ выдал бы список приватных лиг вместе с именами их участников.
    Общая лига при этом видна всем — она и есть общая.
    """
    setup_series_leagues(active_series)
    _, owner_headers = make_player()
    code = api.post(
        LEAGUES, {"name": "Достар"}, content_type="application/json", headers=owner_headers
    ).json()["invite_code"]
    mini = FantasyLeague.objects.get(invite_code=code)
    overall = FantasyLeague.objects.get(series=active_series, kind=FantasyLeague.Kind.GLOBAL)
    _, outsider_headers = make_player()

    refused = api.get(standings_url(mini), headers=outsider_headers)
    missing = api.get(
        f"/api/v1/fantasy/leagues/{mini.pk + 10_000}/standings/", headers=outsider_headers
    )
    allowed = api.get(standings_url(overall), headers=outsider_headers)

    assert refused.status_code == 404
    assert refused.json() == missing.json()
    assert allowed.status_code == 200


@pytest.mark.django_db
def test_leagues_are_closed_to_anonymous_requests(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Ни один путь лиг не отвечает без токена (инвариант входа 1)."""
    setup_series_leagues(active_series)
    overall = FantasyLeague.objects.get(series=active_series, kind=FantasyLeague.Kind.GLOBAL)

    assert api.get(LEAGUES).status_code == 401
    assert api.post(LEAGUES, {"name": "X"}, content_type="application/json").status_code == 401
    assert api.post(JOIN, {"code": "X"}, content_type="application/json").status_code == 401
    assert api.get(standings_url(overall)).status_code == 401


@pytest.mark.django_db
def test_setup_of_automatic_leagues_is_idempotent(
    active_series: FantasySeries, match: Match, home_team: Team, away_team: Team
) -> None:
    """Повторный запуск заведения лиг ничего не удваивает — иначе таблиц станет две.

    Клубы берутся из календаря: в справочнике лежат и те, кто в этом сезоне не играет, и
    клубная лига для них висела бы в списке у каждого, кто выбрал такой клуб любимым.
    """
    Team.objects.create(name_kk="Бөгде", name_ru="Посторонний", name_en="Outsider", city="Тараз")

    first = setup_series_leagues(active_series)
    second = setup_series_leagues(active_series)

    assert [setup.created for setup in first] == [True, True, True]
    assert [setup.created for setup in second] == [False, False, False]
    assert FantasyLeague.objects.filter(kind=FantasyLeague.Kind.GLOBAL).count() == 1
    assert set(
        FantasyLeague.objects.filter(kind=FantasyLeague.Kind.CLUB).values_list("team_id", flat=True)
    ) == {home_team.pk, away_team.pk}


@pytest.mark.django_db
def test_automatic_leagues_carry_no_name_and_no_code() -> None:
    """Имя и код — только у мини-лиги, и это инвариант БД, а не соглашение.

    Имя общей и клубной лиги — строка интерфейса: положи её в базу, и в казахском
    интерфейсе появилось бы русское «Общая лига», которое неоткуда перевести (§3.1).
    Литералы в констрейнтах обязаны совпадать со значениями `Kind` — тело `Meta` имён из
    тела класса не видит, поэтому они выписаны строками.
    """
    assert {kind.value for kind in FantasyLeague.Kind} == {"global", "mini", "club"}

    constraints = {constraint.name for constraint in FantasyLeague._meta.constraints}
    assert "fantasyleague_mini_fields_only" in constraints
    assert "fantasyleague_club_has_team" in constraints
