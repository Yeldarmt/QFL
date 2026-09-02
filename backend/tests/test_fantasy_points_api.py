"""`GET /api/v1/fantasy/rounds/{round}/points/` — расшифровка очков за тур (§4.3, §6.3).

Расшифровка — то, на чём держится доверие к продукту: пользователь, у которого очки упали
после VAR, обязан увидеть зачёркнутый гол, а не необъяснимо уменьшившееся число. Поэтому
отменённые начисления из ответа не исчезают, а помечаются.

Чужая расшифровка живёт здесь же, параметром `?team=` (решение kickoff этапа 4): состав
соперника — та же тайна, что и своя, пока тур не закрыт (инвариант входа 9), и два пути
означали бы два места, проверяющих дедлайн.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Player, Team
from apps.fantasy.models import (
    FantasyPointsAdjustment,
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
)
from apps.fantasy.recalculation import apply_adjustments, recalculate_round
from apps.fantasy.transfers import Chip
from apps.matches.models import Match, MatchEvent
from tests.conftest import Squad


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.fixture
def closed_round(active_series: FantasySeries) -> FantasyRound:
    """Тур, дедлайн которого прошёл: очки уже считаются, состав заморожен."""
    return FantasyRound.objects.create(
        series=active_series,
        round=23,
        deadline_at=timezone.now() - timedelta(hours=2),
        status=FantasyRound.Status.LIVE,
    )


def path(round_number: int) -> str:
    return f"/api/v1/fantasy/rounds/{round_number}/points/"


def team_with_squad(
    series: FantasySeries,
    fantasy_round: FantasyRound,
    roster: dict[str, list[Player]],
    *,
    name: str,
) -> tuple[FantasyTeam, dict[str, str]]:
    """Команда с составом на тур и заголовок с её токеном."""
    user = get_user_model().objects.create_user(username=name, password="x")
    team = FantasyTeam.objects.create(user=user, series=series, name=name)
    players = [player for line in roster.values() for player in line][:15]
    for order, player in enumerate(players):
        FantasySquad.objects.create(
            team=team,
            round=fantasy_round,
            player=player,
            is_starter=order < 11,
            bench_order=None if order < 11 else order - 10,
            is_captain=order == 0,
            is_vice_captain=order == 1,
        )
    return team, {"Authorization": f"Bearer {AccessToken.for_user(user)}"}


def award(
    team: FantasyTeam, fantasy_round: FantasyRound, match: Match, player: Player, **kw: Any
) -> None:
    FantasyPointsEntry.objects.create(
        team=team,
        round=fantasy_round,
        match=match,
        player=player,
        rule_code=kw.pop("rule_code", "goal"),
        points=kw.pop("points", 5),
        **kw,
    )


@pytest.mark.django_db
def test_points_are_closed_to_anonymous(api: Client, closed_round: FantasyRound) -> None:
    """Расшифровка — личные данные: без токена 401, а не чужой состав."""
    assert api.get(path(23)).status_code == 401


@pytest.mark.django_db
def test_points_name_the_rule_the_player_and_the_match(
    api: Client,
    closed_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    match: Match,
) -> None:
    """Критерий приёмки: каждое начисление названо правилом, игроком и матчем.

    Отменённое после VAR помечено, а не выброшено: иначе итог падал бы необъяснимо (§4.3).
    """
    team, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")
    scorer = series_roster[Player.Position.FORWARD][0]
    award(team, closed_round, match, scorer)
    # Отменённое после VAR: строка остаётся, очки в ней прежние, в итог она не входит.
    award(team, closed_round, match, scorer, rule_code="assist", points=3, is_voided=True)

    response = api.get(path(23), headers=headers)

    assert response.status_code == 200, response.content
    payload = response.json()
    assert payload["team"]["name"] == "Қыран"
    assert len(payload["squad"]["rows"]) == 15
    assert {entry["rule_code"] for entry in payload["entries"]} == {"goal", "assist"}
    assert {entry["is_voided"] for entry in payload["entries"]} == {False, True}
    assert all(entry["match"] == match.pk for entry in payload["entries"])
    # Матч едет списком рядом и ровно один раз: вложенная копия в каждой строке была бы
    # ответом вшестеро толще ради тех же данных (§3.2).
    assert [item["id"] for item in payload["matches"]] == [match.pk]


@pytest.mark.django_db
def test_the_round_total_is_null_until_it_is_counted(
    api: Client, closed_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """`null`, а не ноль: «ещё не считали» и «набрал ноль» для пользователя разные вещи."""
    team, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")

    empty = api.get(path(23), headers=headers).json()
    assert empty["total"] is None and empty["rank"] is None

    FantasyRoundScore.objects.create(
        team=team, round=closed_round, points=51, transfer_cost=4, total=47
    )
    counted = api.get(path(23), headers=headers).json()

    assert counted["points"] == 51
    assert counted["transfer_cost"] == 4
    assert counted["total"] == 47
    # Место пишет пересчёт (этап 5); здесь строка итога заведена руками и места в ней нет.
    assert counted["rank"] is None
    # Очки никто не правил — строки корректировки в расшифровке нет вовсе.
    assert counted["adjustment"] is None


@pytest.mark.django_db
def test_manual_adjustment_shows_up_as_its_own_line(
    api: Client, closed_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Ручная корректировка (§4.3) видна пользователю строкой, а не молчаливой разницей.

    Иначе сумма видимых строк перестала бы сходиться с итогом, и первый спорный случай
    выглядел бы багом движка ровно в тот момент, когда движок как раз поправили.

    Комментария администратора в ответе нет намеренно: он написан по-русски и в казахском
    интерфейсе означал бы непереводимую строку (решение kickoff этапа 6). Клиент собирает
    подпись из ARB по машинному коду — так же, как по `rule_code` начисления.
    """
    team, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")
    staff = get_user_model().objects.create_user(username="admin", password="x", is_staff=True)
    FantasyPointsAdjustment.objects.create(
        team=team,
        round=closed_round,
        delta=-3,
        comment="Гол отменён судейским комитетом.",
        author=staff,
    )
    apply_adjustments(closed_round)

    payload = api.get(path(23), headers=headers).json()

    assert payload["adjustment"] == {"code": "manual_adjustment", "points": -3}
    assert payload["total"] == -3
    assert "comment" not in payload["adjustment"]


@pytest.mark.django_db
def test_a_foreign_squad_is_hidden_until_the_deadline(
    api: Client, active_series: FantasySeries, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки: до дедлайна чужой состав не отдаётся, после — отдаётся.

    Обойти §4.1 чтением так же выгодно, как правкой: зная состав соперника до дедлайна,
    можно собрать свой против него (инвариант входа 9).
    """
    open_round = FantasyRound.objects.create(
        series=active_series, round=23, deadline_at=timezone.now() + timedelta(days=1)
    )
    rival, _ = team_with_squad(active_series, open_round, series_roster, name="Соперник")
    _, headers = team_with_squad(active_series, open_round, series_roster, name="Қыран")

    hidden = api.get(path(23), {"team": rival.pk}, headers=headers)
    assert hidden.status_code == 403
    assert hidden.json()["code"] == "squad_hidden"

    open_round.deadline_at = timezone.now() - timedelta(minutes=1)
    open_round.save(update_fields=["deadline_at"])

    shown = api.get(path(23), {"team": rival.pk}, headers=headers)
    assert shown.status_code == 200
    assert shown.json()["team"]["name"] == "Соперник"


@pytest.mark.django_db
def test_a_team_from_another_series_is_not_found(
    api: Client, closed_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Чужая серия — не «нет доступа», а «нет такой команды здесь».

    Тур принадлежит серии, и команда другой серии в нём не играет вовсе: отдай мы её
    расшифровку, состав относился бы к другим ценам, правилам и порядку туров.
    """
    _, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")
    stranger_series = FantasySeries.objects.create(
        tournament=closed_round.series.tournament,
        name_kk="Көктемгі",
        name_ru="Весенняя",
        name_en="Spring",
        season=2027,
        start_round=1,
        end_round=8,
        budget=Decimal("100.0"),
    )
    stranger = FantasyTeam.objects.create(
        user=get_user_model().objects.create_user(username="stranger", password="x"),
        series=stranger_series,
        name="Чужак",
    )

    response = api.get(path(23), {"team": stranger.pk}, headers=headers)

    assert response.status_code == 404
    assert response.json()["code"] == "team_not_found"


@pytest.mark.django_db
def test_an_unknown_round_is_not_found(
    api: Client, closed_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Тур спрашивается номером, который видит пользователь; несуществующий — 404."""
    _, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")

    response = api.get(path(99), headers=headers)

    assert response.status_code == 404
    assert response.json()["code"] == "round_not_found"


def client_total(payload: dict[str, Any]) -> int:
    """Итог, сложенный ТАК ЖЕ, как его сложит экран очков, — только из тела ответа.

    Это не пересказ движка, а его проверка чужими руками: если расшифровка складывается не
    в тот же итог, что показан рядом, пользователь видит расхождение — а §10 ставит метрикой
    доверия ноль расхождений с ручным расчётом. Формула здесь и формула в
    `mobile/lib/features/fantasy/data/round_breakdown.dart` обязаны совпадать; расходятся они
    молча, поэтому проверяются об один и тот же ответ.
    """
    reckoning = payload["reckoning"]
    counted = set(reckoning["counted"])

    per_player: dict[int, int] = {}
    for entry in payload["entries"]:
        # Отменённое после VAR показывается, но не складывается: строка остаётся объяснением.
        if entry["is_voided"]:
            continue
        player_id = entry["player"]["id"]
        per_player[player_id] = per_player.get(player_id, 0) + entry["points"]

    points = sum(value for player_id, value in per_player.items() if player_id in counted)
    captain = reckoning["captain"]
    # Капитан уже посчитан один раз в составе — сверх идёт разница множителя.
    bonus = per_player.get(captain, 0) * (reckoning["captain_multiplier"] - 1) if captain else 0
    adjustment = payload["adjustment"]["points"] if payload["adjustment"] else 0
    return points + bonus - (payload["transfer_cost"] or 0) + adjustment


@pytest.mark.django_db
def test_the_reckoning_is_null_until_the_round_is_counted(
    api: Client, closed_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """`null`, а не пустой расклад: «в зачёт не пошёл никто» — другое утверждение."""
    _, headers = team_with_squad(closed_round.series, closed_round, series_roster, name="Қыран")

    assert api.get(path(23), headers=headers).json()["reckoning"] is None


@pytest.mark.django_db
def test_the_breakdown_adds_up_to_the_round_total(
    api: Client,
    closed_round: FantasyRound,
    squad: Squad,
    match: Match,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Главный критерий этапа: сумма строк расшифровки сходится с показанным итогом.

    Собрано так, чтобы в туре встретилось всё, что итог сдвигает: зачёт по эффективному
    составу, удвоение капитана, отменённое после VAR начисление, штраф за трансферы и
    ручная корректировка. Проверяется не пересказом движка, а сложением того же ответа
    формулой клиента (`client_total`) — как на этапе 5 проверялась цена трансферов.
    """
    starters = squad.eleven(home_team)
    benched = squad.add(home_team, Player.Position.MIDFIELDER)
    FantasyRoundMatch.objects.create(round=closed_round, match=match)
    # Гол и его отмена: очки капитана удваиваются, отменённое в сумму не идёт.
    scorer = starters[-1]
    goal = MatchEvent.objects.create(
        match=match, team=home_team, player=scorer, minute=30, event_type=MatchEvent.EventType.GOAL
    )
    MatchEvent.objects.create(
        match=match,
        team=home_team,
        player=starters[-2],
        minute=70,
        event_type=MatchEvent.EventType.GOAL,
        is_voided=True,
    )
    team = fantasy_team_factory(
        closed_round, tuple(starters), (benched,), captain=scorer, vice_captain=starters[0]
    )
    FantasyTransfer.objects.create(
        team=team, round=closed_round, player_in=benched, player_out=starters[0], cost=4
    )
    staff = get_user_model().objects.create_user(username="admin", password="x", is_staff=True)
    FantasyPointsAdjustment.objects.create(
        team=team, round=closed_round, delta=-2, comment="Спорный гол.", author=staff
    )
    recalculate_round(closed_round)
    apply_adjustments(closed_round)

    headers = {"Authorization": f"Bearer {AccessToken.for_user(team.user)}"}
    payload = api.get(path(23), headers=headers).json()

    assert payload["reckoning"]["captain"] == scorer.pk
    assert payload["reckoning"]["captain_multiplier"] == 2
    assert payload["transfer_cost"] == 4
    assert payload["adjustment"] == {"code": "manual_adjustment", "points": -2}
    # Отменённое начисление в ответе есть — и в сумму не входит.
    assert any(entry["is_voided"] for entry in payload["entries"])
    assert client_total(payload) == payload["total"]
    # Ноль расхождений — это про число, а не про совпадение двух нулей: тур должен
    # что-то начислить, иначе тест сошёлся бы и на пустом ответе.
    assert payload["total"] != 0
    assert goal.pk in {entry["event"] for entry in payload["entries"]}


@pytest.mark.django_db
def test_the_bench_counts_when_the_bench_boost_is_played(
    api: Client,
    closed_round: FantasyRound,
    squad: Squad,
    match: Match,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Критерий приёмки: со «Скамейкой в дело» очки скамейки в зачёте, и это видно.

    Видно именно раскладом: сами начисления скамейке приходят всегда, и отличить сыгранную
    фишку от несыгранной по ним нельзя — разница только в том, кто попал в зачёт.
    """
    starters = squad.eleven(home_team)
    benched = squad.add(home_team, Player.Position.MIDFIELDER)
    FantasyRoundMatch.objects.create(round=closed_round, match=match)
    team = fantasy_team_factory(closed_round, tuple(starters), (benched,), captain=starters[0])
    # Фишка живёт набором на команде, а не своей строкой: `{код: тур}` (`transfers`).
    team.chips_used = {Chip.BENCH_BOOST: closed_round.pk}
    team.save(update_fields=["chips_used"])
    recalculate_round(closed_round)

    headers = {"Authorization": f"Bearer {AccessToken.for_user(team.user)}"}
    payload = api.get(path(23), headers=headers).json()

    assert payload["chip"] == Chip.BENCH_BOOST
    assert benched.pk in payload["reckoning"]["counted"]
    assert client_total(payload) == payload["total"]
