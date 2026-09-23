"""`GET /api/v1/fantasy/rounds/{round}/summary/` — среднее и максимум очков тура (§6.3).

Число, которое человек сверяет с чужим экраном: на доме фэнтези его показывают рядом со
своим итогом, и расхождение здесь читается как ошибка в начислении, хотя начисление ни при
чём. Поэтому под тестом не только сам агрегат, но и то, из чего он считается: в среднее идёт
`FantasyRoundScore.total` — итог со штрафом за трансферы и ручной корректировкой внутри, а
не сумма начислений.

Цена ответа тоже критерий приёмки: на бете команд тысячи, и сводка обязана стоить одного и
того же числа запросов при любом их количестве.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)
from apps.fantasy.rounds import summary_of


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.fixture
def played_round(active_series: FantasySeries) -> FantasyRound:
    """Тур, который уже играли: дедлайн позади, очки считаются."""
    return FantasyRound.objects.create(
        series=active_series,
        round=23,
        deadline_at=timezone.now() - timedelta(hours=2),
        status=FantasyRound.Status.LIVE,
    )


def path(round_number: int) -> str:
    return f"/api/v1/fantasy/rounds/{round_number}/summary/"


def team(series: FantasySeries, name: str) -> tuple[FantasyTeam, dict[str, str]]:
    """Команда в серии и заголовок с токеном её владельца."""
    user = get_user_model().objects.create_user(username=name, password="x")
    return (
        FantasyTeam.objects.create(user=user, series=series, name=name),
        {"Authorization": f"Bearer {AccessToken.for_user(user)}"},
    )


def score(fantasy_round: FantasyRound, fantasy_team: FantasyTeam, total: int, **kw: int) -> None:
    FantasyRoundScore.objects.create(
        team=fantasy_team,
        round=fantasy_round,
        points=kw.pop("points", total),
        total=total,
        **kw,
    )


@pytest.mark.django_db
def test_summary_is_closed_to_anonymous(api: Client, played_round: FantasyRound) -> None:
    """Сводка живёт в дереве фэнтези: без токена 401, как и остальные его пути."""
    assert api.get(path(23)).status_code == 401


@pytest.mark.django_db
def test_summary_names_the_average_the_highest_and_its_team(
    api: Client, played_round: FantasyRound
) -> None:
    """Критерий приёмки: подведённый тур отдаёт среднее и максимум по тем, у кого есть итог.

    Максимум приезжает вместе с командой, которая его набрала: на доме это ссылка в чужую
    расшифровку, и без идентификатора она вела бы в никуда.
    """
    mine, headers = team(played_round.series, "Қыран")
    rival, _ = team(played_round.series, "Қарсылас 1")
    best, _ = team(played_round.series, "Қарсылас 2")
    score(played_round, mine, 57)
    score(played_round, rival, 30)
    score(played_round, best, 91, rank=1)

    response = api.get(path(23), headers=headers)

    assert response.status_code == 200, response.content
    payload = response.json()
    assert payload["round"] == 23
    # (57 + 30 + 91) / 3 = 59,33 → 59
    assert payload["average"] == 59
    assert payload["highest"] == 91
    assert payload["highest_team"]["id"] == best.pk
    assert payload["highest_team"]["name"] == "Қарсылас 2"
    assert payload["my_total"] == 57
    assert payload["teams"] == 3


@pytest.mark.django_db
def test_round_without_results_says_so_instead_of_zero(
    api: Client, played_round: FantasyRound
) -> None:
    """Критерий приёмки: тур, который не считали, отдаёт пустоту, а не нули.

    Ноль на доме читался бы как «все сыграли и не набрали» — утверждение, которого никто не
    делал.
    """
    _, headers = team(played_round.series, "Қыран")

    payload = api.get(path(23), headers=headers).json()

    assert payload["average"] is None
    assert payload["highest"] is None
    assert payload["highest_team"] is None
    assert payload["my_total"] is None
    assert payload["teams"] == 0


@pytest.mark.django_db
def test_single_team_is_both_the_average_and_the_highest(
    api: Client, played_round: FantasyRound
) -> None:
    """Критерий приёмки: играла одна команда — среднее равно максимуму и равно её итогу."""
    mine, headers = team(played_round.series, "Қыран")
    score(played_round, mine, 44)

    payload = api.get(path(23), headers=headers).json()

    assert payload["average"] == 44
    assert payload["highest"] == 44
    assert payload["highest_team"]["id"] == mine.pk
    assert payload["teams"] == 1


@pytest.mark.django_db
def test_team_without_a_result_does_not_pull_the_average_down(played_round: FantasyRound) -> None:
    """В среднее идут те, у кого есть итог, — остальные не входят ни нулём, ни как-либо ещё.

    Строки итога нет у того, чей тур ещё не считали; принятая за ноль, она превратила бы
    «не считали» в «сыграл и не набрал» и занизила бы среднее всей серии.
    """
    first, _ = team(played_round.series, "Қыран")
    second, _ = team(played_round.series, "Қарсылас 1")
    score(played_round, first, 60)
    score(played_round, second, 40)
    team(played_round.series, "Ешкім санамаған")

    summary = summary_of(played_round)

    assert summary.average == 50
    assert summary.teams == 2


@pytest.mark.django_db
def test_the_total_carries_the_transfer_penalty_into_the_average(
    played_round: FantasyRound,
) -> None:
    """Среднее считается по итогу, а не по начислениям: штраф за трансферы входит в него.

    Второй формулы итога у сводки нет намеренно — иначе она разошлась бы с таблицей лиги
    ровно на штрафах и ручных корректировках (§1.3).
    """
    first, _ = team(played_round.series, "Қыран")
    second, _ = team(played_round.series, "Қарсылас 1")
    score(played_round, first, 46, points=50, transfer_cost=4)
    score(played_round, second, 54, points=50, adjustment=4)

    summary = summary_of(played_round)

    assert summary.average == 50
    assert summary.highest == 54


@pytest.mark.django_db
def test_half_a_point_rounds_up(played_round: FantasyRound) -> None:
    """Половина округляется вверх, а не по банковскому правилу: 42,5 — это 43.

    Округление делает бэкенд, и делает его одинаково для всех платформ: округли каждая по
    своему правилу, и одно и то же среднее отличалось бы на единицу от экрана к экрану.
    """
    first, _ = team(played_round.series, "Қыран")
    second, _ = team(played_round.series, "Қарсылас 1")
    score(played_round, first, 42)
    score(played_round, second, 43)

    assert summary_of(played_round).average == 43


@pytest.mark.django_db
def test_equal_highest_picks_one_team_and_always_the_same(played_round: FantasyRound) -> None:
    """Максимум, набранный двумя, отдаёт одну команду — и на повторном запросе ту же.

    Порядок задан явно (место, затем идентификатор): без него один и тот же тур называл бы
    разных чемпионов на разных прогонах.
    """
    first, _ = team(played_round.series, "Қыран")
    second, _ = team(played_round.series, "Қарсылас 1")
    score(played_round, first, 91, rank=1)
    score(played_round, second, 91, rank=1)

    chosen = {summary_of(played_round).highest_team for _ in range(3)}

    assert chosen == {first}


@pytest.mark.django_db
def test_summary_costs_the_same_on_a_big_series(api: Client, played_round: FantasyRound) -> None:
    """Критерий приёмки: цена ответа не растёт с числом команд в серии.

    Сводка стоит трёх запросов (агрегат, максимум вместе с его командой, свой итог) при
    любом их количестве. Замеряется РАЗНИЦА между двумя размерами серии, а не абсолютное
    число: абсолютное падало бы от любой правки соседнего кода — авторизации, выбора серии,
    поиска тура, — к сводке отношения не имеющей.
    """
    mine, headers = team(played_round.series, "Қыран")
    score(played_round, mine, 57)

    with CaptureQueriesContext(connection) as one_team:
        api.get(path(23), headers=headers)

    for index in range(50):
        rival, _ = team(played_round.series, f"Қарсылас {index}")
        score(played_round, rival, index)

    with CaptureQueriesContext(connection) as many_teams:
        api.get(path(23), headers=headers)

    assert len(many_teams.captured_queries) == len(one_team.captured_queries)


@pytest.mark.django_db
def test_a_visitor_without_a_team_still_sees_the_series(
    api: Client, played_round: FantasyRound
) -> None:
    """Дом, открытый до сбора состава: числа серии на месте, свой итог пуст, а не 404."""
    rival, _ = team(played_round.series, "Қарсылас 1")
    score(played_round, rival, 70)
    user = get_user_model().objects.create_user(username="Жаңа", password="x")
    headers = {"Authorization": f"Bearer {AccessToken.for_user(user)}"}

    response = api.get(path(23), headers=headers)

    assert response.status_code == 200, response.content
    payload = response.json()
    assert payload["average"] == 70
    assert payload["my_total"] is None


@pytest.mark.django_db
def test_unknown_round_is_a_named_refusal(api: Client, played_round: FantasyRound) -> None:
    """Тура нет в серии — отказ тем же кодом, что и у расшифровки: клиент разбирает один."""
    _, headers = team(played_round.series, "Қыран")

    response = api.get(path(99), headers=headers)

    assert response.status_code == 404
    assert response.json()["code"] == "round_not_found"
