"""Клиент источника: ограничения §5.2 и поведение при сбоях.

Сеть не дёргается — httpx мокается через respx. Троттлинг проверяется на подставном
`sleep`, чтобы тесты не ждали по-настоящему.
"""

import httpx
import pytest
import respx
from django.core.cache import cache
from pytest_django.fixtures import SettingsWrapper

import apps.providers.kff.client as client_module
from apps.providers.base import ProviderUnavailableError
from apps.providers.kff.client import (
    BASE_URL,
    BREAKER_THRESHOLD,
    SLOT_CACHE_KEY,
    DisallowedPathError,
    KffClient,
    PageNotFoundError,
    SourceUnreachableError,
    cache_ttl_for,
)


@pytest.fixture
def waits() -> list[float]:
    return []


@pytest.fixture
def client(waits: list[float]) -> KffClient:
    """Без троттлинга: он проверяется отдельными тестами, остальным только мешает ждать."""
    return KffClient(sleep=waits.append, min_interval_sec=0)


@respx.mock
def test_fetch_returns_page(client: KffClient) -> None:
    route = respx.get(f"{BASE_URL}/ru/matches/932").mock(
        return_value=httpx.Response(200, text="<html>ок</html>")
    )
    assert client.fetch("/ru/matches/932") == "<html>ок</html>"
    assert route.call_count == 1


@respx.mock
def test_disallowed_path_is_refused_before_network(client: KffClient) -> None:
    """robots.txt источника закрывает /api/ и /_next/ — запрос не должен уходить вообще."""
    route = respx.get(f"{BASE_URL}/api/matches").mock(return_value=httpx.Response(200))
    with pytest.raises(DisallowedPathError, match="robots.txt"):
        client.fetch("/api/matches")
    assert route.call_count == 0


@respx.mock
def test_next_path_is_refused_with_locale_prefix(client: KffClient) -> None:
    with pytest.raises(DisallowedPathError):
        client.fetch("/ru/_next/data/x.json")


@respx.mock
def test_second_request_within_ttl_comes_from_cache(client: KffClient) -> None:
    route = respx.get(f"{BASE_URL}/ru/premier-league").mock(
        return_value=httpx.Response(200, text="таблица")
    )
    assert client.fetch("/ru/premier-league") == "таблица"
    assert client.fetch("/ru/premier-league") == "таблица"
    assert route.call_count == 1, "второй запрос обязан прийти из кеша"


@respx.mock
def test_bypass_cache_hits_source(client: KffClient) -> None:
    """live-синк ходит каждые 15 секунд и обязан видеть свежий счёт."""
    route = respx.get(f"{BASE_URL}/ru/matches/932").mock(
        return_value=httpx.Response(200, text="счёт")
    )
    client.fetch("/ru/matches/932")
    client.fetch("/ru/matches/932", bypass_cache=True)
    assert route.call_count == 2


@respx.mock
def test_second_request_waits_for_free_slot(waits: list[float]) -> None:
    """Слот резервируется атомарно, поэтому второй запрос ждёт, пока освободится."""
    respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(200, text="1"))
    respx.get(f"{BASE_URL}/ru/team/92").mock(return_value=httpx.Response(200, text="2"))
    client = KffClient(sleep=waits.append, min_interval_sec=2)

    client.fetch("/ru/matches")
    assert cache.get(SLOT_CACHE_KEY) is not None, "слот должен быть занят после запроса"

    cache.delete(SLOT_CACHE_KEY)  # имитируем истечение TTL слота
    client.fetch("/ru/team/92")


@respx.mock
def test_busy_slot_blocks_request(waits: list[float], monkeypatch: pytest.MonkeyPatch) -> None:
    """Пока слот занят другим процессом, запрос в сеть не уходит.

    Таймаут ожидания урезан, чтобы тест не ждал реального TTL слота.
    """
    route = respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(200, text="1"))
    monkeypatch.setattr(client_module, "SLOT_WAIT_TIMEOUT_SEC", 0.0)
    cache.add(SLOT_CACHE_KEY, 1, 5)  # слот занял другой процесс

    client = KffClient(sleep=waits.append, min_interval_sec=2)
    with pytest.raises(ProviderUnavailableError, match="очередь к источнику"):
        client.fetch("/ru/matches", bypass_cache=True)
    assert route.call_count == 0


@respx.mock
def test_redirect_to_other_host_is_refused(client: KffClient) -> None:
    """За пределами источника запрет путей robots.txt не действует."""
    respx.get(f"{BASE_URL}/ru/matches/1").mock(
        return_value=httpx.Response(302, headers={"Location": "https://example.com/x"})
    )
    with pytest.raises(ProviderUnavailableError, match="сторонний хост"):
        client.fetch("/ru/matches/1")


@respx.mock
def test_redirect_within_host_is_followed(client: KffClient) -> None:
    respx.get(f"{BASE_URL}/ru/matches/1").mock(
        return_value=httpx.Response(301, headers={"Location": "/ru/matches/2"})
    )
    respx.get(f"{BASE_URL}/ru/matches/2").mock(return_value=httpx.Response(200, text="цель"))
    assert client.fetch("/ru/matches/1") == "цель"


@respx.mock
def test_server_error_is_retried_then_raises(waits: list[float]) -> None:
    route = respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(503))
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=3)
    with pytest.raises(ProviderUnavailableError, match="после 3 попыток"):
        client.fetch("/ru/matches")
    assert route.call_count == 3
    # backoff растёт: 2, 4 секунды между попытками
    assert [w for w in waits if w >= 2.0][:2] == [2.0, 4.0]


@respx.mock
def test_too_many_requests_honours_retry_after(waits: list[float]) -> None:
    """При 429 клиент ждёт столько, сколько попросил источник, и повторяет запрос."""
    respx.get(f"{BASE_URL}/ru/matches").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, text="ок"),
        ]
    )
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=2)

    assert client.fetch("/ru/matches") == "ок"
    assert 7.0 in waits, "клиент обязан уважать Retry-After"


@respx.mock
def test_missing_page_has_its_own_error_type(waits: list[float]) -> None:
    """Обход по диапазону идентификаторов обязан уметь пропускать «дыры» в нумерации."""
    route = respx.get(f"{BASE_URL}/ru/matches/999999").mock(return_value=httpx.Response(404))
    client = KffClient(sleep=waits.append, min_interval_sec=0)
    with pytest.raises(PageNotFoundError, match="страницы нет"):
        client.fetch("/ru/matches/999999")
    assert route.call_count == 1, "404 не ретраится"


@respx.mock
def test_other_client_error_is_not_retried(waits: list[float]) -> None:
    route = respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(403))
    client = KffClient(sleep=waits.append, min_interval_sec=0)
    with pytest.raises(ProviderUnavailableError, match="HTTP 403"):
        client.fetch("/ru/matches")
    assert route.call_count == 1


@respx.mock
def test_no_sleep_before_final_failure(waits: list[float]) -> None:
    """Перед финальным отказом ждать нечего — до 8 секунд задержки на пустом месте."""
    respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(503))
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=2)
    with pytest.raises(ProviderUnavailableError):
        client.fetch("/ru/matches")
    assert len(waits) == 1, f"ожидалась одна пауза между двумя попытками, получено {waits}"


def test_disallowed_path_is_not_source_outage() -> None:
    """Закрытый путь — ошибка вызывающего; широкий except по недоступности не должен её глотать."""
    assert not issubclass(DisallowedPathError, ProviderUnavailableError)


@respx.mock
def test_network_error_is_retried(waits: list[float]) -> None:
    route = respx.get(f"{BASE_URL}/ru/matches").mock(side_effect=httpx.ConnectError("нет сети"))
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=2)
    with pytest.raises(ProviderUnavailableError):
        client.fetch("/ru/matches")
    assert route.call_count == 2


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/ru/matches/932", 60),
        ("/ru/matches", 300),
        ("/ru/matches/calendar", 300),
        ("/ru/premier-league", 300),
        ("/ru/team/92", 86_400),
        ("/ru/player/503", 86_400),
        ("/sitemap.xml", 86_400),
    ],
)
def test_cache_ttl_depends_on_page_type(path: str, expected: int) -> None:
    assert cache_ttl_for(path) == expected


@respx.mock
def test_breaker_opens_after_repeated_failures(waits: list[float]) -> None:
    """Живое падение источника 2026-08-28: без предохранителя каждая задача ingest
    тратила бы три попытки с паузами, а при расписании §6.4 это десятки запросов в минуту."""
    route = respx.get(f"{BASE_URL}/ru/matches").mock(
        side_effect=httpx.ConnectError("Connection refused")
    )
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=1)

    for _ in range(BREAKER_THRESHOLD):
        with pytest.raises(ProviderUnavailableError):
            client.fetch("/ru/matches", bypass_cache=True)

    calls_before = route.call_count
    with pytest.raises(SourceUnreachableError, match="признан недоступным"):
        client.fetch("/ru/matches", bypass_cache=True)
    assert route.call_count == calls_before, "при разомкнутом предохранителе запрос не уходит"


@respx.mock
def test_successful_request_resets_breaker(waits: list[float]) -> None:
    route = respx.get(f"{BASE_URL}/ru/matches").mock(
        side_effect=[
            httpx.ConnectError("нет сети"),
            httpx.Response(200, text="ок"),
        ]
    )
    client = KffClient(sleep=waits.append, min_interval_sec=0, max_attempts=1)

    with pytest.raises(ProviderUnavailableError):
        client.fetch("/ru/matches", bypass_cache=True)
    assert client.fetch("/ru/matches", bypass_cache=True) == "ок"

    # После успеха счётчик отказов сброшен: следующий сбой снова начинает с нуля.
    route.mock(side_effect=httpx.ConnectError("нет сети"))
    with pytest.raises(ProviderUnavailableError) as exc:
        client.fetch("/ru/matches", bypass_cache=True)
    assert not isinstance(exc.value, SourceUnreachableError)


@respx.mock
def test_slow_response_is_counted(waits: list[float], settings: SettingsWrapper) -> None:
    """§11: считаем медленные ОТВЕТЫ источника.

    Длительность задачи для этого не годится: она почти целиком состоит из обязательных
    пауз между запросами, и такая проверка уже дала ложный алерт на живом прогоне.
    """
    settings.QFL_SLOW_RESPONSE_SEC = 0.0  # любой ответ считается медленным
    respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(200, text="ок"))
    client = KffClient(sleep=waits.append, min_interval_sec=0)

    client.fetch("/ru/matches")

    assert client.slow_requests() == 1
    assert client.slow_requests() == 1, (
        "чтение не сбрасывает счётчик: ключ общий для всех задач ingest, "
        "иначе первая задача съедает сигнал у остальных"
    )


@respx.mock
def test_fast_response_is_not_counted(waits: list[float], settings: SettingsWrapper) -> None:
    settings.QFL_SLOW_RESPONSE_SEC = 60.0
    respx.get(f"{BASE_URL}/ru/matches").mock(return_value=httpx.Response(200, text="ок"))
    client = KffClient(sleep=waits.append, min_interval_sec=0)

    client.fetch("/ru/matches")

    assert client.slow_requests() == 0
