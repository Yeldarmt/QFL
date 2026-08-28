"""HTTP-клиент источника kffleague.kz.

Ограничения этапа 0 (ТЗ §5.2) вынесены сюда и соблюдаются в одном месте:

- не чаще одного запроса в 2 секунды — троттлинг общий для всех процессов, через Redis,
  иначе четыре воркера Celery дадут четыре запроса в секунду;
- честный User-Agent;
- `robots.txt` источника запрещает `/api/` и `/_next/` — отказ до сетевого вызова
  (решение заказчика от 2026-08-27: соблюдать строго);
- агрессивный кеш ответов с TTL по типу страницы, чтобы не дёргать источник повторно;
- редиректы только внутри своего хоста: уход на сторонний хост означает, что запрет
  путей больше не действует;
- 5xx и сетевые сбои — ретраи с backoff, затем громкая ошибка, а не пустой ответ;
- предохранитель: после серии отказов клиент перестаёт долбить источник и падает сразу.
  Проверено на живом падении сайта 2026-08-28: без предохранителя каждая задача ingest
  тратила бы три попытки с паузами, а при расписании §6.4 это десятки бесполезных
  запросов в минуту.
"""

import logging
import time
from collections.abc import Callable
from urllib.parse import urljoin, urlparse

import httpx
from django.core.cache import cache as default_cache
from django.core.cache.backends.base import BaseCache

from apps.providers.base import ProviderError, ProviderPageMissingError, ProviderUnavailableError

logger = logging.getLogger(__name__)

BASE_URL = "https://kffleague.kz"
USER_AGENT = "QFL-bot/0.1 (fantasy app research for Kazakhstan Premier League)"

MIN_INTERVAL_SEC = 2.0
REQUEST_TIMEOUT_SEC = 20.0
MAX_ATTEMPTS = 3
BACKOFF_BASE_SEC = 2.0
MAX_REDIRECTS = 3
# Страницы источника — 0.5–2 МБ. Ответ на порядок больше в память воркера и в кеш не
# кладём: своего ограничения у `response.text` нет, а Redis потом хранит это целиком.
MAX_RESPONSE_BYTES = 16 * 1024 * 1024

# Закрыто `robots.txt` источника — не запрашивается даже для разведки.
DISALLOWED_PREFIXES = ("/api/", "/_next/")

# Слот резервируется атомарно (`cache.add` = SETNX): ключ живёт `min_interval` секунд,
# поэтому в интервал проходит ровно один запрос на все процессы. Прежняя схема
# read→sleep→write допускала гонку: два воркера читали одинаковый timestamp и уходили
# в сеть одновременно — ровно в том многопроцессном сценарии, ради которого троттлинг
# и вынесен в Redis.
SLOT_CACHE_KEY = "kff:request_slot"
SLOT_POLL_SEC = 0.05
SLOT_WAIT_TIMEOUT_SEC = 60.0
BREAKER_CACHE_KEY = "kff:consecutive_failures"
BREAKER_OPEN_KEY = "kff:breaker_open_until"
BREAKER_THRESHOLD = 3
BREAKER_COOLDOWN_SEC = 300

# §11 требует алерт на рост времени ответа. Мерить надо ответ источника, а не длительность
# задачи: задача обходит десятки страниц с обязательными паузами по 2 секунды, и её время
# почти целиком состоит из наших же ожиданий (ложный алерт на живом прогоне 2026-08-28).
SLOW_REQUEST_KEY = "kff:slow_requests"
SLOW_REQUEST_WINDOW_SEC = 900

# TTL по типу страницы: чем быстрее меняются данные, тем короче.
CACHE_TTL_SEC: tuple[tuple[str, int], ...] = (
    ("/matches/calendar", 300),
    ("/matches/", 60),  # детали матча; live-синк ходит с bypass_cache=True
    ("/matches", 300),  # список матчей
    ("/premier-league", 300),  # таблица
    ("/team/", 86_400),
    ("/player/", 86_400),
    ("/sitemap.xml", 86_400),
)
DEFAULT_CACHE_TTL_SEC = 300


class DisallowedPathError(ProviderError):
    """Путь закрыт `robots.txt` источника.

    Наследуется от `ProviderError`, а не от `ProviderUnavailableError`: это ошибка
    вызывающего кода, и широкий `except ProviderUnavailableError` не должен её
    маскировать под «источник упал».
    """


class PageNotFoundError(ProviderPageMissingError):
    """Страницы нет у источника (404) — частный случай контрактного «сущности нет»."""


class SourceUnreachableError(ProviderUnavailableError):
    """Предохранитель разомкнут: источник признан недоступным, запросы не идут."""


# Локали, которыми источник префиксует пути. Список один на весь клиент: он нужен и
# кешу, и проверке robots.txt, а промах во второй — это запрос по закрытому пути.
# §3.1 требует казахский, значит `/kk` здесь однажды появится.
LOCALE_PREFIXES = ("", "/ru")


def path_matches(path: str, prefix: str) -> bool:
    """Путь начинается с префикса — с учётом возможной локали источника."""
    return any(path.startswith(f"{locale}{prefix}") for locale in LOCALE_PREFIXES)


def cache_ttl_for(path: str) -> int:
    for prefix, ttl in CACHE_TTL_SEC:
        if path_matches(path, prefix):
            return ttl
    return DEFAULT_CACHE_TTL_SEC


class KffClient:
    """Единственная точка выхода в сеть к источнику."""

    def __init__(
        self,
        *,
        cache: BaseCache | None = None,
        min_interval_sec: float = MIN_INTERVAL_SEC,
        max_attempts: int = MAX_ATTEMPTS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._cache: BaseCache = cache if cache is not None else default_cache
        self._min_interval = min_interval_sec
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._http: httpx.Client | None = None

    def fetch(self, url_or_path: str, *, bypass_cache: bool = False) -> str:
        """HTML разрешённой страницы источника.

        `bypass_cache=True` нужен live-синку: он ходит каждые 15 секунд и обязан видеть
        свежий счёт, а не запись из кеша.
        """
        url = url_or_path if url_or_path.startswith("http") else urljoin(BASE_URL, url_or_path)
        path = urlparse(url).path
        self._assert_allowed(path)

        cache_key = f"kff:page:{url}"
        if not bypass_cache:
            cached = self._cache.get(cache_key)
            if isinstance(cached, str):
                return cached

        self._assert_breaker_closed()
        html = self._request_with_retries(url)
        self._cache.set(cache_key, html, cache_ttl_for(path))
        return html

    def _assert_allowed(self, path: str) -> None:
        for prefix in DISALLOWED_PREFIXES:
            if path_matches(path, prefix):
                raise DisallowedPathError(
                    f"{path} закрыт robots.txt источника ({prefix}) — запрос не выполняется"
                )

    def _assert_breaker_closed(self) -> None:
        if self._cache.get(BREAKER_OPEN_KEY):
            raise SourceUnreachableError(
                "источник признан недоступным после "
                f"{BREAKER_THRESHOLD} подряд неудачных запросов; "
                f"повторные попытки возобновятся через {BREAKER_COOLDOWN_SEC} сек"
            )

    def _note_failure(self) -> None:
        failures = int(self._cache.get(BREAKER_CACHE_KEY) or 0) + 1
        self._cache.set(BREAKER_CACHE_KEY, failures, BREAKER_COOLDOWN_SEC)
        if failures >= BREAKER_THRESHOLD:
            self._cache.set(BREAKER_OPEN_KEY, True, BREAKER_COOLDOWN_SEC)

    def _note_success(self) -> None:
        self._cache.delete(BREAKER_CACHE_KEY)
        self._cache.delete(BREAKER_OPEN_KEY)

    def _wait_for_slot(self) -> None:
        """Общий на все процессы троттлинг: источник видит нас как одного клиента."""
        if self._min_interval <= 0:
            return

        ttl = max(int(self._min_interval), 1)
        deadline = time.monotonic() + SLOT_WAIT_TIMEOUT_SEC
        while not self._cache.add(SLOT_CACHE_KEY, 1, ttl):
            if time.monotonic() > deadline:
                raise ProviderUnavailableError(
                    "не удалось получить слот запроса за "
                    f"{SLOT_WAIT_TIMEOUT_SEC:.0f} сек — очередь к источнику переполнена"
                )
            self._sleep(SLOT_POLL_SEC)

    def _request_with_retries(self, url: str) -> str:
        last_error: Exception | None = None
        for attempt in range(1, self._max_attempts + 1):
            self._wait_for_slot()
            try:
                html = self._request_once(url)
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status == 429:
                    self._sleep_before_retry(attempt, self._retry_after(exc.response))
                elif 500 <= status < 600:
                    self._sleep_before_retry(attempt)
                elif status == 404:
                    raise PageNotFoundError(f"{url}: страницы нет (404)") from exc
                else:
                    raise ProviderUnavailableError(f"{url}: HTTP {status}") from exc
                last_error = exc
            except httpx.HTTPError as exc:
                self._sleep_before_retry(attempt)
                last_error = exc
            else:
                self._note_success()
                return html
        self._note_failure()
        raise ProviderUnavailableError(
            f"{url}: источник недоступен после {self._max_attempts} попыток ({last_error})"
        ) from last_error

    def _sleep_before_retry(self, attempt: int, seconds: float | None = None) -> None:
        """Пауза перед следующей попыткой. Перед финальным отказом не спим: ждать
        нечего, а до 8 секунд задержки на пустом месте задерживают всю задачу."""
        if attempt >= self._max_attempts:
            return
        self._sleep(seconds if seconds is not None else BACKOFF_BASE_SEC * 2 ** (attempt - 1))

    def _retry_after(self, response: httpx.Response) -> float:
        raw = response.headers.get("Retry-After", "")
        try:
            return max(float(raw), 0.0)
        except ValueError:
            return BACKOFF_BASE_SEC

    def _http_client(self) -> httpx.Client:
        """Одно соединение на весь обход: TLS-рукопожатие на каждую страницу — это
        и лишнее время, и лишняя нагрузка на источник (§5.2)."""
        if self._http is None:
            self._http = httpx.Client(
                headers={"User-Agent": USER_AGENT, "Accept-Language": "ru,kk;q=0.9"},
                timeout=REQUEST_TIMEOUT_SEC,
                follow_redirects=False,
            )
        return self._http

    def close(self) -> None:
        if self._http is not None:
            self._http.close()
            self._http = None

    def __enter__(self) -> "KffClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _note_response_time(self, url: str, seconds: float) -> None:
        """Отметить медленный ответ источника, чтобы задача подняла алерт."""
        from django.conf import settings

        if seconds <= settings.QFL_SLOW_RESPONSE_SEC:
            return
        logger.warning("Источник отвечал %.1f сек: %s", seconds, url)
        # `add` атомарен (SETNX), поэтому холодный ключ не теряет инкремент в гонке
        # между воркерами — в отличие от прежнего `incr` с перехватом ValueError.
        self._cache.add(SLOW_REQUEST_KEY, 0, SLOW_REQUEST_WINDOW_SEC)
        try:
            self._cache.incr(SLOW_REQUEST_KEY)
        except ValueError:  # ключ истёк между add и incr — редко, но возможно
            self._cache.set(SLOW_REQUEST_KEY, 1, SLOW_REQUEST_WINDOW_SEC)

    def slow_requests(self) -> int:
        """Сколько ответов источника были медленнее порога за последние 15 минут.

        Чтение НЕ сбрасывает счётчик: ключ общий для всех задач ingest, и раньше первая
        же задача съедала сигнал у остальных. Счётчик стареет сам по TTL окна.
        """
        return int(self._cache.get(SLOW_REQUEST_KEY) or 0)

    def _request_once(self, url: str) -> str:
        client = self._http_client()
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            started_at = time.monotonic()
            response = client.get(current)
            self._note_response_time(current, time.monotonic() - started_at)
            if not response.is_redirect:
                response.raise_for_status()
                self._assert_size_sane(current, response)
                html: str = response.text
                return html
            current = self._next_hop(current, response)
        raise ProviderUnavailableError(f"{url}: слишком много редиректов")

    @staticmethod
    def _assert_size_sane(url: str, response: httpx.Response) -> None:
        """Ответ неправдоподобного размера — сбой источника, а не данные."""
        size = len(response.content)
        if size > MAX_RESPONSE_BYTES:
            raise ProviderUnavailableError(
                f"{url}: ответ {size} байт больше допустимых {MAX_RESPONSE_BYTES}"
            )

    def _next_hop(self, current: str, response: httpx.Response) -> str:
        location: str = response.headers.get("Location", "")
        target: str = urljoin(current, location)
        if urlparse(target).netloc != urlparse(BASE_URL).netloc:
            raise ProviderUnavailableError(
                f"редирект с {current} на сторонний хост {target} — запрос прерван: "
                "за пределами источника запрет robots.txt не действует"
            )
        self._assert_allowed(urlparse(target).path)
        return target
