"""`GET /api/v1/fantasy/series/current/` — витрина серии (§6.3).

Эндпоинт публичный по §4.5: справочная часть и правила игры работают без аккаунта, вход
спрашивается на попытке собрать команду. Обратный отсчёт до дедлайна приходит здесь же,
вложенным туром, — второй запрос ради двух полей на слабой сети заметен (§3.2).
"""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from apps.catalog.models import Tournament
from apps.fantasy.models import FantasyRound, FantasySeries

PATH = "/api/v1/fantasy/series/current/"


def _round(
    series: FantasySeries, number: int, deadline: datetime, **kwargs: object
) -> FantasyRound:
    return FantasyRound.objects.create(series=series, round=number, deadline_at=deadline, **kwargs)


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.mark.django_db
def test_no_active_series_is_not_found(client: Client, series: FantasySeries) -> None:
    """Серия в черновике — играть ещё не во что.

    404, а не 200 с пустым телом: клиент уже отличает «не найдено» от «бэкенд не ответил»
    (`ApiNotFound` в `mobile/lib/core/api/api_exception.dart`), а пустой объект пришлось бы
    разбирать вручную на каждом экране.
    """
    response = client.get(PATH)

    assert response.status_code == 404
    assert response.json()["code"] == "series_not_started"


@pytest.mark.django_db
def test_active_series_is_public(client: Client, active_series: FantasySeries) -> None:
    """Витрину серии смотрят до регистрации (§4.5) — токен не нужен."""
    response = client.get(PATH)

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == active_series.pk
    assert payload["season"] == 2026
    assert payload["budget"] == "100.0"


@pytest.mark.django_db
def test_series_carries_all_three_languages(client: Client, active_series: FantasySeries) -> None:
    """Все три языка в ответе плюс вычисленное `name` — правило контракта с недели 2.

    В кеше клиента должен лежать не только язык запроса, иначе переключение языка в
    офлайне покажет старое название (§3.4).
    """
    payload = client.get(PATH, headers={"accept-language": "ru"}).json()

    assert payload["name"] == "Осенняя серия"
    assert payload["name_kk"] == "Күзгі сериясы"
    assert payload["name_en"] == "Autumn series"


@pytest.mark.django_db
def test_current_round_is_nearest_open_by_deadline_not_by_number(
    client: Client, active_series: FantasySeries
) -> None:
    """Туры серии идут по дедлайну, а не по номеру.

    В сезоне-2026 тур 23 играется между 28 и 29 (решение kickoff этапа 4 недели 4), и
    выбор «наименьший номер» вернул бы тур, до которого ещё месяц.
    """
    soon = timezone.now() + timedelta(days=2)
    _round(active_series, 23, soon + timedelta(days=30))
    expected = _round(active_series, 28, soon)

    payload = client.get(PATH).json()

    assert payload["current_round"]["round"] == expected.round
    assert payload["current_round"]["status"] == FantasyRound.Status.UPCOMING


@pytest.mark.django_db
def test_frozen_rounds_are_not_current(client: Client, active_series: FantasySeries) -> None:
    """Замороженный тур правок не принимает — текущим становится следующий открытый."""
    _round(
        active_series,
        23,
        timezone.now() - timedelta(hours=1),
        status=FantasyRound.Status.LIVE,
    )
    expected = _round(active_series, 24, timezone.now() + timedelta(days=5))

    payload = client.get(PATH).json()

    assert payload["current_round"]["round"] == expected.round


@pytest.mark.django_db
def test_series_without_open_rounds_reports_null(
    client: Client, active_series: FantasySeries
) -> None:
    """Открытых туров не осталось — `current_round` пуст, а не последний по номеру.

    Иначе клиент показал бы обратный отсчёт до тура, который уже сыгран.
    """
    _round(
        active_series,
        23,
        timezone.now() - timedelta(days=3),
        status=FantasyRound.Status.FINAL,
    )

    assert client.get(PATH).json()["current_round"] is None


@pytest.mark.django_db
def test_wildcard_availability_follows_the_number_of_rounds(
    client: Client, active_series: FantasySeries
) -> None:
    """Wildcard даётся серии длиннее восьми туров (§4.1) — по фактически созданным.

    Считаются созданные туры, а не диапазон номеров: расписание пропускает туры, которые
    уже идут на момент старта серии (решение kickoff этапа 5 недели 4).
    """
    base = timezone.now() + timedelta(days=1)
    for number in range(1, 9):
        _round(active_series, number, base + timedelta(days=number))

    assert client.get(PATH).json()["wildcard_available"] is False

    _round(active_series, 9, base + timedelta(days=9))

    assert client.get(PATH).json()["wildcard_available"] is True


@pytest.mark.django_db
def test_choice_between_active_series_is_deterministic(
    client: Client, active_series: FantasySeries, tournament: Tournament
) -> None:
    """Одновременно активных серий модель не запрещает — выбор не должен зависеть от вставки.

    Уникальность `FantasySeries` описана тройкой «турнир + сезон + первый тур» и статуса не
    касается. Без явного порядка один и тот же запрос отдавал бы разные серии на разных
    прогонах; берётся свежий сезон, внутри сезона — начавшаяся раньше.
    """
    newer = FantasySeries.objects.create(
        tournament=tournament,
        name_ru="Весенняя серия",
        season=2027,
        start_round=1,
        end_round=10,
        budget=Decimal("100.0"),
        status=FantasySeries.Status.ACTIVE,
    )

    assert client.get(PATH).json()["id"] == newer.pk

    newer.status = FantasySeries.Status.FINISHED
    newer.save(update_fields=["status"])

    assert client.get(PATH).json()["id"] == active_series.pk


@pytest.mark.django_db
def test_deadline_is_serialized_with_timezone(client: Client, active_series: FantasySeries) -> None:
    """Дедлайн уезжает клиенту со смещением: обратный отсчёт считается от абсолютного момента.

    Наивное время читалось бы приложением как локальное, и в Астане и в Алматы отсчёт
    разошёлся бы (таймзона проекта — Asia/Almaty, §3).
    """
    _round(active_series, 23, datetime(2026, 9, 5, 11, 0, tzinfo=UTC))

    deadline = client.get(PATH).json()["current_round"]["deadline_at"]

    assert deadline.startswith("2026-09-05T16:00:00"), deadline


@pytest.mark.django_db
def test_rounds_come_in_the_order_they_are_played_not_by_number(
    client: Client, active_series: FantasySeries
) -> None:
    """Лента туров экрана очков (§6.3) — по дедлайну, а не по номеру.

    В сезоне-2026 тур 23 играется между 28-м и 29-м, и порядок по номеру показал бы человеку
    не тот, в котором он играл. Вывести список из пары `start_round`–`end_round` клиент не
    может: номера 24 в серии нет вовсе, и чип такого тура вёл бы на 404 (решение kickoff
    этапа 6 недели 6).
    """
    now = timezone.now()
    _round(active_series, 28, now + timedelta(days=1))
    _round(active_series, 23, now + timedelta(days=8))
    _round(active_series, 29, now + timedelta(days=15))

    payload = client.get(PATH).json()

    assert [item["round"] for item in payload["rounds"]] == [28, 23, 29]
    assert payload["current_round"]["round"] == 28
