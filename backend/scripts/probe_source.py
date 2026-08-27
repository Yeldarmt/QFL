"""Пробник источника kffleague.kz для аудита данных (ТЗ §5.4).

Не рантайм-код: используется вручную при аудите и при повторном аудите после
редизайна сайта. Ограничения ТЗ §5.2 соблюдаются жёстко:

- не чаще одного запроса в 2 секунды;
- честный User-Agent;
- `robots.txt` уважается: пути `/api/` и `/_next/` запрещены сайтом и не
  запрашиваются даже для разведки (решение заказчика от 2026-08-27);
- сырые ответы кешируются в `.probe-cache/`, чтобы повторный разбор не дёргал
  источник; папка в git не попадает.

Запуск:  python backend/scripts/probe_source.py <url> [<url> ...]
         python backend/scripts/probe_source.py --robots
         python backend/scripts/probe_source.py --sitemap
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx

BASE_URL = "https://kffleague.kz"
USER_AGENT = "QFL-bot/0.1 (fantasy app research for Kazakhstan Premier League)"
MIN_INTERVAL_SEC = 2.0
# Кеш лежит внутри backend/: в контейнере смонтирована только эта папка.
CACHE_DIR = Path(__file__).resolve().parents[1] / ".probe-cache"

DISALLOWED_PREFIXES = ("/api/", "/_next/")

_last_request_at = 0.0


def assert_allowed(url: str) -> None:
    """Отказ до запроса, если путь закрыт robots.txt источника."""
    path = urlparse(url).path
    for prefix in DISALLOWED_PREFIXES:
        if path.startswith(prefix):
            raise PermissionError(
                f"{path} запрещён robots.txt источника ({prefix}) — запрос не выполняется"
            )


def cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    slug = urlparse(url).path.strip("/").replace("/", "_") or "root"
    return CACHE_DIR / f"{slug}.{digest}.html"


def fetch(url: str, *, force: bool = False) -> str:
    """Получить страницу с соблюдением rate limit; повторно — из кеша."""
    global _last_request_at

    assert_allowed(url)
    cached = cache_path(url)
    if cached.exists() and not force:
        print(f"[cache] {url}")
        return cached.read_text(encoding="utf-8")

    wait = MIN_INTERVAL_SEC - (time.monotonic() - _last_request_at)
    if wait > 0:
        time.sleep(wait)

    with httpx.Client(
        headers={"User-Agent": USER_AGENT, "Accept-Language": "ru,kk;q=0.9"},
        timeout=20.0,
        follow_redirects=True,
    ) as client:
        response = client.get(url)
    _last_request_at = time.monotonic()

    print(f"[http {response.status_code}] {url} — {len(response.content)} B")
    response.raise_for_status()

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached.write_text(response.text, encoding="utf-8")
    return response.text


def extract_next_data(html: str) -> dict[str, object] | None:
    """Pages Router: JSON в `__NEXT_DATA__`. У kffleague.kz его нет — оставлено на случай
    возврата сайта на Pages Router."""
    marker = '<script id="__NEXT_DATA__" type="application/json">'
    start = html.find(marker)
    if start == -1:
        return None
    start += len(marker)
    end = html.find("</script>", start)
    parsed: dict[str, object] = json.loads(html[start:end])
    return parsed


def extract_flight(html: str) -> str:
    """App Router: склеить RSC-payload из чанков `self.__next_f.push([1,"..."])`.

    Данные лежат внутри разрешённой страницы, отдельных запросов к `/_next/` нет.
    """
    chunks = re.findall(r'self\.__next_f\.push\(\[1,\s*("(?:[^"\\]|\\.)*")\s*\]\)', html)
    return "".join(json.loads(chunk) for chunk in chunks)


def cache_keys(flight: str) -> list[str]:
    """Ключи дехидрированного кеша React Query — по ним видно, какие данные пришли с сервера."""
    pattern = r'"((?:matches|teams|players|league|news):(?:[^"\\]|\\.)*)"'
    return sorted(set(re.findall(pattern, flight)))


def extract_json_after(flight: str, marker: str) -> object | None:
    """Вырезать JSON-значение (массив или объект), стоящее сразу после маркера."""
    i = flight.find(marker)
    if i == -1:
        return None
    opening = min(
        (pos for pos in (flight.find("[", i), flight.find("{", i + len(marker))) if pos != -1),
        default=-1,
    )
    if opening == -1:
        return None
    opener = flight[opening]
    pair = {"[": "]", "{": "}"}[opener]
    depth, j, in_string, escaped = 0, opening, False, False
    while j < len(flight):
        char = flight[j]
        if in_string:
            # Скобки внутри строкового значения не считаются: иначе разбор молча
            # съезжает и возвращает None — то есть «поля нет» вместо громкой ошибки.
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == opener:
            depth += 1
        elif char == pair:
            depth -= 1
            if depth == 0:
                break
        j += 1
    else:
        raise ValueError(f"не найден закрывающий {pair} для {marker!r} — формат страницы изменился")
    raw = flight[opening : j + 1].replace('"$undefined"', "null")
    try:
        parsed: object = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return parsed


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 1

    if argv[0] == "--robots":
        print(fetch(f"{BASE_URL}/robots.txt"))
        return 0

    if argv[0] == "--sitemap":
        print(fetch(f"{BASE_URL}/sitemap.xml")[:4000])
        return 0

    for url in argv:
        full = url if url.startswith("http") else f"{BASE_URL}{url}"
        html = fetch(full)
        print(f"\n=== {full}")

        legacy = extract_next_data(html)
        if legacy is not None:
            print("формат: Pages Router (__NEXT_DATA__)")
            print(json.dumps(legacy, ensure_ascii=False)[:2000])
            continue

        flight = extract_flight(html)
        if not flight:
            print("данных не найдено: ни __NEXT_DATA__, ни RSC-чанков")
            continue
        print(f"формат: App Router (RSC), {len(flight)} симв.")
        for key in cache_keys(flight):
            value = extract_json_after(flight, f'"{key}":')
            size = len(value) if isinstance(value, list | dict) else "—"
            print(f"  {key}  [{type(value).__name__}, {size}]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
