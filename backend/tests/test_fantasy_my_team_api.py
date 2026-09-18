"""`/api/v1/fantasy/my-team/…` — команда пользователя, состав и фишки (§6.3).

Проверяются критерии приёмки этапа по КОНТРАКТУ, а не по внутренностям движка: правила
состава уже покрыты `test_fantasy_squad_rules.py`, здесь важно, что до них доходит нужная
команда, что отказ приезжает конвертом с машинным кодом и что чужой идентификатор в теле
запроса не значит ничего.
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.catalog.models import Player, Team
from apps.fantasy.emblem import EmblemColor, EmblemSymbol
from apps.fantasy.models import (
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    PlayerPrice,
)
from apps.fantasy.transfers import FREE_TRANSFERS_PER_ROUND, TRANSFER_PENALTY, Chip

MY_TEAM = "/api/v1/fantasy/my-team/"
SQUAD = "/api/v1/fantasy/my-team/squad/"
CHIP = "/api/v1/fantasy/my-team/chip/"


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.fixture
def open_round(active_series: FantasySeries) -> FantasyRound:
    """Тур, который ещё принимает правки: дедлайн впереди, статус — предстоящий."""
    return FantasyRound.objects.create(
        series=active_series, round=23, deadline_at=timezone.now() + timedelta(days=1)
    )


def auth(username: str = "fan") -> dict[str, str]:
    """Заголовок с токеном нового пользователя.

    Через `AccessToken.for_user`, а не через вход по SMS: путь входа проверяется своими
    тестами, а здесь он был бы четырьмя лишними запросами в каждом сценарии.
    """
    user = get_user_model().objects.create_user(username=username, password="x")
    return {"Authorization": f"Bearer {AccessToken.for_user(user)}"}


def squad_body(roster: dict[str, list[Player]], **overrides: Any) -> dict[str, Any]:
    """Законный состав из фикстуры: 1-4-4-2 в старте, по одному на линию на скамейке."""
    gk, df, mf, fw = (
        roster[Player.Position.GOALKEEPER],
        roster[Player.Position.DEFENDER],
        roster[Player.Position.MIDFIELDER],
        roster[Player.Position.FORWARD],
    )
    starters = [gk[0].pk, *[p.pk for p in df[:4]], *[p.pk for p in mf[:4]], *[p.pk for p in fw[:2]]]
    bench = [gk[1].pk, df[4].pk, mf[4].pk, fw[2].pk]
    body: dict[str, Any] = {
        "starters": starters,
        "bench": bench,
        "captain": starters[1],
        "vice_captain": starters[2],
    }
    body.update(overrides)
    return body


def client_preview(draft: set[int], baseline: list[int], free: int) -> int:
    """Во сколько очков правка обойдётся — тем же счётом, каким её считает клиент (§4.1).

    Копия формулы экрана выбора игроков, а не вызов движка: в том и смысл проверки, что
    клиентский счёт обязан сойтись с серверным. Позвав здесь `price_transfers`, тест
    доказывал бы, что движок равен самому себе.
    """
    return TRANSFER_PENALTY * max(0, len(draft - set(baseline)) - free)


def put(client: Client, path: str, body: dict[str, Any], headers: dict[str, str]) -> Any:
    return client.put(path, data=body, content_type="application/json", headers=headers)


def post(client: Client, path: str, body: dict[str, Any], headers: dict[str, str]) -> Any:
    return client.post(path, data=body, content_type="application/json", headers=headers)


@pytest.mark.django_db
@pytest.mark.parametrize("path", [MY_TEAM, SQUAD, CHIP])
def test_my_team_paths_are_closed_to_anonymous(api: Client, path: str) -> None:
    """Критерий приёмки: аноним получает 401, а не 200 с чужими данными.

    Дефолт API — `AllowAny` (справочная часть открыта, §4.5), и забытый `IsAuthenticated`
    здесь был бы не падением, а тихой отдачей чужого состава (риск R8 карты фичи).
    """
    assert api.get(path).status_code == 401


@pytest.mark.django_db
def test_team_is_created_once_per_series(api: Client, active_series: FantasySeries) -> None:
    """Команда заводится явным действием, второй раз — отказ с машинным кодом.

    Без проверки повторный вызов упёрся бы в `UniqueConstraint` и вернулся бы пользователю
    пятисоткой `IntegrityError` вместо понятного отказа (§10 DoD).
    """
    headers = auth()

    assert api.get(MY_TEAM, headers=headers).json()["code"] == "team_not_found"

    created = post(api, MY_TEAM, {"name": "Қыран"}, headers)
    assert created.status_code == 201, created.content
    assert created.json()["name"] == "Қыран"

    again = post(api, MY_TEAM, {"name": "Басқа"}, headers)
    assert again.status_code == 400
    assert again.json()["code"] == "team_exists"
    assert FantasyTeam.objects.count() == 1


@pytest.mark.django_db
def test_team_is_renamed_in_place(api: Client, active_series: FantasySeries) -> None:
    """Имя команды правится: §4.5 держит его в профиле, а лиги показывают соперникам."""
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    renamed = api.patch(
        MY_TEAM, data={"name": "Барыс"}, content_type="application/json", headers=headers
    )

    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Барыс"
    assert FantasyTeam.objects.get().name == "Барыс"


@pytest.mark.django_db
def test_new_team_has_an_emblem_and_owners_differ(
    api: Client, active_series: FantasySeries
) -> None:
    """Критерий приёмки: у заведённой команды эмблема есть, и она не одна на всех.

    Второе проверяется вместе с первым намеренно: поле, заполненное одинаковым значением у
    всех, формально критерий «не пустое место» проходит, а на экране лиги остаётся тем же
    пустым местом — узнать свою команду среди чужих по нему нельзя.
    """
    first = post(api, MY_TEAM, {"name": "Қыран"}, auth("fan1")).json()
    second = post(api, MY_TEAM, {"name": "Барыс"}, auth("fan2")).json()

    assert first["emblem_symbol"] in EmblemSymbol.values
    assert first["emblem_color"] in EmblemColor.values
    assert (first["emblem_symbol"], first["emblem_color"]) != (
        second["emblem_symbol"],
        second["emblem_color"],
    )


@pytest.mark.django_db
def test_emblem_is_changed_in_place(api: Client, active_series: FantasySeries) -> None:
    """Критерий приёмки: выбранная эмблема сохраняется и приезжает в ответе команды."""
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    changed = api.patch(
        MY_TEAM,
        data={"emblem_symbol": EmblemSymbol.LEOPARD, "emblem_color": EmblemColor.TEAL},
        content_type="application/json",
        headers=headers,
    )

    assert changed.status_code == 200, changed.content
    assert changed.json()["emblem_symbol"] == EmblemSymbol.LEOPARD
    assert changed.json()["emblem_color"] == EmblemColor.TEAL
    # Имя правкой эмблемы не задето: тело частичное, и поле, которого в нём нет, не трогается.
    assert changed.json()["name"] == "Қыран"
    assert api.get(MY_TEAM, headers=headers).json()["emblem_symbol"] == EmblemSymbol.LEOPARD


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body",
    [
        {"emblem_symbol": "dragon"},
        {"emblem_symbol": ""},
        {"emblem_color": "puce"},
        {"emblem_color": ""},
    ],
)
def test_emblem_outside_the_set_is_refused(
    api: Client, active_series: FantasySeries, body: dict[str, str]
) -> None:
    """Символ и цвет — из набора контракта; пустая строка стёрла бы эмблему.

    Набор клиент берёт из схемы, но проверяет его сервер: витрина выбора — удобство, а не
    источник истины (§11).
    """
    headers = auth()
    created = post(api, MY_TEAM, {"name": "Қыран"}, headers)

    refused = api.patch(MY_TEAM, data=body, content_type="application/json", headers=headers)

    assert refused.status_code == 400
    kept = api.get(MY_TEAM, headers=headers).json()
    assert kept["emblem_symbol"] == created.json()["emblem_symbol"]
    assert kept["emblem_color"] == created.json()["emblem_color"]


@pytest.mark.django_db
def test_new_team_shows_the_whole_budget_not_zero(
    api: Client, open_round: FantasyRound, series: FantasySeries
) -> None:
    """Найдено живым прогоном этапа 4a недели 6.

    В базе остаток заводится нулём и считается только первой записью состава, а экран
    «Моя команда» показывает его как «Бюджет 0,0» — то есть говорит новому игроку, что
    денег у него нет, ровно там, где §8 требует держать бюджет на виду. Наружу такой ноль
    выходить не должен: не потратив ничего, команда располагает всем бюджетом серии.
    """
    headers = auth()
    created = post(api, MY_TEAM, {"name": "Қыран"}, headers)

    assert created.status_code == 201, created.content
    assert Decimal(created.json()["budget_left"]) == series.budget
    assert Decimal(api.get(MY_TEAM, headers=headers).json()["budget_left"]) == series.budget
    # В базе при этом по-прежнему ноль: правка про показ, а не про хранение.
    assert FantasyTeam.objects.get().budget_left == Decimal("0")


@pytest.mark.django_db
def test_squad_spent_to_the_last_tenth_shows_an_honest_zero(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Ноль отличается от «ещё не считали» по наличию состава, а не по значению.

    Состав ровно на весь бюджет законен, и такая команда обязана показывать ноль — иначе
    правка выше вернула бы ей сто, которых у неё нет.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    # Пятнадцать по 6.0 при бюджете 90.0 — состав ровно на весь бюджет.
    PlayerPrice.objects.filter(series=open_round.series).update(price=Decimal("6.0"))
    open_round.series.budget = Decimal("90.0")
    open_round.series.save(update_fields=["budget", "updated_at"])

    written = put(api, SQUAD, squad_body(series_roster), headers)

    assert written.status_code == 200, written.content
    assert Decimal(written.json()["budget_left"]) == Decimal("0.0")
    assert Decimal(api.get(MY_TEAM, headers=headers).json()["budget_left"]) == Decimal("0.0")


@pytest.mark.django_db
def test_squad_is_written_and_priced(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки: ответ правки несёт трансферы, их цену и остаток бесплатных.

    Первый состав серии — не трансферы: пятнадцать покупок в туре, где команда собирается,
    штрафом не облагаются (`transfers.record_transfers`), и ответ обязан это показать.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    response = put(api, SQUAD, squad_body(series_roster), headers)

    assert response.status_code == 200, response.content
    payload = response.json()
    assert set(payload["transfers"]) == {"transfers", "cost", "free_left"}
    assert payload["transfers"]["cost"] == 0
    # Пятнадцать игроков по 5.0 при бюджете серии 100.0.
    assert Decimal(payload["budget_left"]) == Decimal("25.0")
    assert FantasySquad.objects.filter(round=open_round).count() == 15


@pytest.mark.django_db
def test_the_same_body_sent_twice_changes_nothing(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки этапа 4b: повторная отправка того же тела не удваивает ничего.

    Двойной тап по «сохранить» и повтор запроса на плохой сети дают этот сценарий даром,
    а `PUT` обязан быть идемпотентным — на это рассчитан и докстринг вьюхи, и
    `record_transfers`, переписывающий трансферы диффом множества. Клиент второй запрос не
    шлёт (кнопка гаснет на время ответа), но полагаться на клиента здесь нельзя: он не
    источник истины (§11).
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    body = squad_body(series_roster)

    first = put(api, SQUAD, body, headers)
    second = put(api, SQUAD, body, headers)

    assert (first.status_code, second.status_code) == (200, 200), second.content
    assert first.json() == second.json()
    # Ни второго набора строк состава, ни второго списания бюджета.
    assert FantasySquad.objects.filter(round=open_round).count() == 15


@pytest.mark.django_db
def test_foreign_team_id_in_the_body_is_ignored(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки: правится команда токена, а не команда из тела запроса.

    Прямой IDOR, если бы владение бралось из запроса: правка чужого состава и трата чужих
    фишек одним лишним ключом (инвариант входа 1).
    """
    victim_headers = auth("victim")
    post(api, MY_TEAM, {"name": "Жертва"}, victim_headers)
    victim = FantasyTeam.objects.get(name="Жертва")

    attacker_headers = auth("attacker")
    post(api, MY_TEAM, {"name": "Атака"}, attacker_headers)

    response = put(
        api, SQUAD, squad_body(series_roster, team_id=victim.pk, team=victim.pk), attacker_headers
    )

    assert response.status_code == 200, response.content
    assert not FantasySquad.objects.filter(team=victim).exists()
    assert FantasySquad.objects.filter(team__name="Атака").count() == 15


@pytest.mark.django_db
def test_squad_after_the_deadline_is_refused_and_changes_nothing(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """**DoD недели:** после дедлайна состав не меняется, и отказ отличим по коду."""
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    put(api, SQUAD, squad_body(series_roster), headers)
    before = set(FantasySquad.objects.filter(round=open_round).values_list("player_id", flat=True))

    open_round.deadline_at = timezone.now() - timedelta(minutes=1)
    open_round.save(update_fields=["deadline_at"])
    other_forward = series_roster[Player.Position.FORWARD][3]
    body = squad_body(series_roster)
    body["starters"][-1] = other_forward.pk

    response = put(api, SQUAD, body, headers)

    assert response.status_code == 400
    assert response.json()["code"] == "round_locked"
    after = set(FantasySquad.objects.filter(round=open_round).values_list("player_id", flat=True))
    assert after == before


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        pytest.param(lambda body, roster: body["starters"].pop(), "invalid", id="short_starters"),
        pytest.param(
            lambda body, roster: body.__setitem__(
                "starters",
                [body["bench"][1], *body["starters"][1:]],
            ),
            "squad_duplicate",
            id="duplicate",
        ),
        pytest.param(
            lambda body, roster: body["starters"].__setitem__(
                1, roster[Player.Position.FORWARD][3].pk
            ),
            "squad_scheme",
            id="scheme",
        ),
        pytest.param(
            lambda body, roster: body.__setitem__("captain", body["bench"][0]),
            "formation_invalid",
            id="captain_on_bench",
        ),
    ],
)
def test_invalid_squads_are_refused_with_distinguishable_codes(
    api: Client,
    open_round: FantasyRound,
    series_roster: dict[str, list[Player]],
    mutate: Any,
    code: str,
) -> None:
    """**DoD недели:** причина отказа различима по машинному коду, а не по русскому тексту.

    Текст сервиса пользователю не показывается: интерфейс по умолчанию казахский (§3.1), и
    подпись клиент выбирает по коду из ARB.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    body = squad_body(series_roster)
    mutate(body, series_roster)

    response = put(api, SQUAD, body, headers)

    assert response.status_code == 400, response.content
    assert response.json()["code"] == code


@pytest.mark.django_db
def test_budget_refusal_names_the_budget(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """**DoD недели:** перерасход — отказ 400 `budget_exceeded`, а не `IntegrityError` (R4).

    `budget_left` защищён `CheckConstraint >= 0`: посчитай остаток после записи состава — и
    перерасход стал бы пятисоткой на ровном месте.
    """
    PlayerPrice.objects.filter(series=open_round.series).update(price=Decimal("9.9"))
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    response = put(api, SQUAD, squad_body(series_roster), headers)

    assert response.status_code == 400
    assert response.json()["code"] == "budget_exceeded"
    assert not FantasySquad.objects.exists()


@pytest.mark.django_db
def test_the_club_limit_is_counted_by_the_frozen_snapshot(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """**DoD недели:** четвёртый игрок одного клуба — отказ `club_limit`, отличимый от прочих.

    Клуб считается по снимку `PlayerPrice.club`, а не по справочнику (решение kickoff
    этапа 2): переход игрока посреди серии иначе делал бы законный состав незаконным без
    единого действия пользователя.
    """
    crowded = series_roster[Player.Position.DEFENDER][0].team
    four = series_roster[Player.Position.DEFENDER][:4]
    PlayerPrice.objects.filter(player__in=four).update(club=crowded)
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    response = put(api, SQUAD, squad_body(series_roster), headers)

    assert response.status_code == 400
    assert response.json()["code"] == "club_limit"
    assert not FantasySquad.objects.exists()


@pytest.mark.django_db
def test_chip_is_played_and_taken_back(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Фишка включается и снимается до дедлайна (§4.1, решение kickoff этапа 4).

    Снятие — отдельный метод, а не `chip: null`: фишек на серию три, и ошибочный тап иначе
    отбирал бы одну до её конца.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    played = post(api, CHIP, {"chip": Chip.TRIPLE_CAPTAIN}, headers)
    assert played.status_code == 200, played.content
    assert played.json()["chip"] == Chip.TRIPLE_CAPTAIN
    assert FantasyTeam.objects.get().chips_used == {Chip.TRIPLE_CAPTAIN: open_round.pk}

    cancelled = api.delete(CHIP, headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["chip"] is None
    assert FantasyTeam.objects.get().chips_used == {}


@pytest.mark.django_db
def test_chip_after_the_deadline_is_refused(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Момент фиксации фишки тот же, что у состава: до дедлайна правится, после — факт."""
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    open_round.deadline_at = timezone.now() - timedelta(minutes=1)
    open_round.save(update_fields=["deadline_at"])

    response = post(api, CHIP, {"chip": Chip.BENCH_BOOST}, headers)

    assert response.status_code == 400
    assert response.json()["code"] == "round_locked"


@pytest.mark.django_db
def test_squad_of_the_open_round_is_inherited_until_it_is_set(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Экран «Моя команда» не пустеет между турами.

    Строки следующего тура появляются только в момент заморозки текущего
    (`lineup.carry_over_squads`), а правится всегда открытый тур — то есть у открытого тура
    своих строк ещё нет. Без наследования поле было бы пустым у каждого, кто не выставил
    состав вручную, хотя играть человек будет именно этим составом.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    put(api, SQUAD, squad_body(series_roster), headers)

    open_round.deadline_at = datetime(2026, 8, 29, 12, 0, tzinfo=UTC)
    open_round.status = FantasyRound.Status.LIVE
    open_round.save(update_fields=["deadline_at", "status"])
    FantasyRound.objects.create(
        series=open_round.series,
        round=24,
        deadline_at=timezone.now() + timedelta(days=1),
    )

    payload = api.get(MY_TEAM, headers=headers).json()

    assert payload["round"]["round"] == 24
    assert payload["squad"]["is_inherited"] is True
    assert len(payload["squad"]["rows"]) == 15


@pytest.mark.django_db
def test_the_squad_row_shows_the_club_frozen_by_the_series(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки: в составе виден клуб СЕРИИ, а не текущий клуб справочника.

    По нему карточка на поле красится в цвета формы (§4.1), и взять текущий значило бы
    показать перешедшего игрока в новой форме в туре, который он сыграл за старый клуб. Тот
    же снимок держит лимит «не больше трёх из одного клуба» — разойдись они, экран показывал
    бы один состав, а движок проверял другой.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    put(api, SQUAD, squad_body(series_roster), headers)

    keeper = series_roster[Player.Position.GOALKEEPER][0]
    frozen_club = keeper.team
    assert frozen_club is not None
    new_club = Team.objects.create(name_kk="Жаңа", name_ru="Новый", city="Алматы")
    keeper.team = new_club
    keeper.save(update_fields=["team"])

    rows = api.get(MY_TEAM, headers=headers).json()["squad"]["rows"]
    row = next(row for row in rows if row["player"]["id"] == keeper.pk)

    assert row["club"]["id"] == frozen_club.pk
    assert row["club"]["id"] != new_club.pk
    # Форма приезжает вместе с клубом: без неё карточке нечем краситься.
    assert row["club"]["kit_primary_color"]


@pytest.mark.django_db
def test_a_player_without_a_price_keeps_his_place_in_the_squad(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Снятая цена не роняет экран: клуб становится «не знаем», строка остаётся.

    Цену игроку администратор вправе снять после того, как тот попал в состав, — и экран
    «Моя команда» упал бы на разборе ответа у каждого, кто этого игрока держит.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)
    put(api, SQUAD, squad_body(series_roster), headers)

    keeper = series_roster[Player.Position.GOALKEEPER][0]
    PlayerPrice.objects.filter(series=open_round.series, player=keeper).delete()

    response = api.get(MY_TEAM, headers=headers)
    rows = response.json()["squad"]["rows"]
    row = next(row for row in rows if row["player"]["id"] == keeper.pk)

    assert response.status_code == 200
    assert row["club"] is None


def test_the_contract_repeats_the_engine_numbers() -> None:
    """Формы запроса и правила игры обязаны говорить об одном составе.

    Сериализатор описывает форму тела для Dart-клиента, движок — правило §4.1 для админки,
    задач и команд управления. Числа у них свои, и разойдись они — клиент отправлял бы
    состав, который сервер отклоняет, ещё до единой проверки правил.
    """
    from rest_framework.serializers import ListField

    from apps.fantasy.lineup import BENCH_SIZE, SQUAD_SIZE
    from apps.fantasy.serializers import SquadWriteSerializer

    fields = SquadWriteSerializer().fields
    starters = cast(ListField, fields["starters"])
    bench = cast(ListField, fields["bench"])

    assert bench.max_length == bench.min_length == BENCH_SIZE
    assert starters.max_length == starters.min_length == SQUAD_SIZE - BENCH_SIZE


@pytest.mark.django_db
def test_transfer_baseline_lets_the_client_price_a_transfer_before_saving(
    api: Client, open_round: FantasyRound, series_roster: dict[str, list[Player]]
) -> None:
    """Критерий приёмки: цену второго трансфера пользователь видит ДО подтверждения.

    Считает её клиент (§11 разрешает дубль правила «для UX»), и входа у него два:
    `free_transfers` — бесплатные на входе в тур — и `transfer_baseline` — набор, против
    которого движок считает дифф. Проверяется не наличие поля, а совпадение чисел: формула
    экрана прогоняется здесь же и сверяется с тем, что вернул `PUT`. Разойдись они — экран
    обещал бы «−4», а списалось бы «−8», и это ровно та ошибка, которую §11 не прощает.

    Главное в базовом наборе — правки самого открытого тура его НЕ двигают. Взять вместо него
    текущий состав значило бы считать дифф от уже сделанного трансфера: второй по счёту
    показывался бы как первый, то есть бесплатным.
    """
    gk, df, mf, fw = (
        series_roster[Player.Position.GOALKEEPER],
        series_roster[Player.Position.DEFENDER],
        series_roster[Player.Position.MIDFIELDER],
        series_roster[Player.Position.FORWARD],
    )
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    fresh = api.get(MY_TEAM, headers=headers).json()
    assert fresh["transfer_baseline"] == [], "сбор команды: сравнивать не с чем"

    put(api, SQUAD, squad_body(series_roster), headers)
    open_round.deadline_at = datetime(2026, 8, 29, 12, 0, tzinfo=UTC)
    open_round.status = FantasyRound.Status.LIVE
    open_round.save(update_fields=["deadline_at", "status"])
    FantasyRound.objects.create(
        series=open_round.series, round=24, deadline_at=timezone.now() + timedelta(days=1)
    )

    entry = api.get(MY_TEAM, headers=headers).json()
    baseline = entry["transfer_baseline"]
    assert len(baseline) == 15
    assert entry["free_transfers"] == FREE_TRANSFERS_PER_ROUND

    first = squad_body(series_roster, bench=[gk[1].pk, df[5].pk, mf[4].pk, fw[2].pk])
    draft = set(first["starters"]) | set(first["bench"])
    assert client_preview(draft, baseline, entry["free_transfers"]) == 0
    outcome = put(api, SQUAD, first, headers).json()["transfers"]
    assert (outcome["transfers"], outcome["cost"]) == (1, 0)

    middle = api.get(MY_TEAM, headers=headers).json()
    assert middle["transfer_baseline"] == baseline, "сделанный трансфер базу не сдвинул"
    assert middle["free_transfers"] == FREE_TRANSFERS_PER_ROUND, "бесплатные считаются на входе"

    second = squad_body(series_roster, bench=[gk[1].pk, df[5].pk, mf[5].pk, fw[2].pk])
    draft = set(second["starters"]) | set(second["bench"])
    assert client_preview(draft, baseline, middle["free_transfers"]) == TRANSFER_PENALTY
    outcome = put(api, SQUAD, second, headers).json()["transfers"]
    assert (outcome["transfers"], outcome["cost"]) == (2, TRANSFER_PENALTY)


@pytest.mark.django_db
def test_transfer_baseline_is_null_when_there_is_nothing_to_edit(
    api: Client, active_series: FantasySeries
) -> None:
    """Серия без открытых туров не обещает пятнадцати бесплатных трансферов.

    Пустой список здесь читался бы как «сравнивать не с чем», то есть как сбор команды, —
    а править нечего вовсе. Та же причина, по которой `free_transfers` не ноль.
    """
    headers = auth()
    post(api, MY_TEAM, {"name": "Қыран"}, headers)

    payload = api.get(MY_TEAM, headers=headers).json()

    assert payload["round"] is None
    assert payload["transfer_baseline"] is None
    assert payload["free_transfers"] is None
