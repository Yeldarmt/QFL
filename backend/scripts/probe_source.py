"""Пробник источника kffleague.kz для аудита данных (ТЗ §5.4).

Не рантайм-код: используется вручную при аудите и при повторном аудите после
редизайна сайта. Сами запросы идут через рантайм-клиент
`apps.providers.kff.client.KffClient` — там и живут ограничения §5.2 (rate limit
2 сек, честный User-Agent, отказ на закрытых `robots.txt` путях, ретраи). Копий
этой политики в скриптах нет намеренно: две копии разъезжаются.

Своё у скрипта одно — дисковый кеш сырых ответов в `.probe-cache/`, чтобы
повторный разбор не дёргал источник; папка в git не попадает.

Запуск (из /app):  python -m scripts.probe_source <url> [<url> ...]
                   python -m scripts.probe_source --robots
                   python -m scripts.probe_source --sitemap
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlparse

from apps.providers.kff.rsc import cache_keys, flight, json_after

if TYPE_CHECKING:
    from apps.providers.kff.client import KffClient

BASE_URL = "https://kffleague.kz"
CACHE_DIR = Path(__file__).resolve().parents[1] / ".probe-cache"


def _client() -> KffClient:
    """Рантайм-клиент источника; Django нужен ему для Redis-кеша и настроек."""
    import django

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    django.setup()
    from apps.providers.kff.client import KffClient

    return KffClient()


def cache_path(url: str) -> Path:
    digest = hashlib.sha256(url.encode()).hexdigest()[:16]
    slug = urlparse(url).path.strip("/").replace("/", "_") or "root"
    return CACHE_DIR / f"{slug}.{digest}.html"


def fetch(url: str, *, force: bool = False) -> str:
    """Страница источника: сначала дисковый кеш, потом рантайм-клиент."""
    cached = cache_path(url)
    if cached.exists() and not force:
        print(f"[cache] {url}")
        return cached.read_text(encoding="utf-8")

    html = _client().fetch(url, bypass_cache=True)
    print(f"[http 200] {url} — {len(html.encode())} B")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached.write_text(html, encoding="utf-8")
    return html


def match_payloads(
    match_id: int, *, force: bool = False
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    """Detail, состав и события одного матча из RSC-payload его страницы.

    Три ключа лежат на одной странице, поэтому берутся одним обращением к кешу. Состав
    живёт в `:lineup:`, а не в `:detail:` — тот несёт только сводку матча, и попытка
    вычитать заявку оттуда молча возвращает пустой список (грабля замера этапа 2 недели 8).
    """
    payload = flight(fetch(f"{BASE_URL}/ru/matches/{match_id}", force=force))
    found = [
        json_after(payload, f'"matches:{match_id}:ru:{key}":')
        for key in ("detail", "lineup", "events")
    ]
    detail, lineup, events = (part if isinstance(part, dict) else None for part in found)
    return detail, lineup, events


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

        payload = flight(html)
        if not payload:
            print("данных не найдено: ни __NEXT_DATA__, ни RSC-чанков")
            continue
        print(f"формат: App Router (RSC), {len(payload)} симв.")
        for key in cache_keys(payload):
            value = json_after(payload, f'"{key}":')
            size = len(value) if isinstance(value, list | dict) else "—"
            print(f"  {key}  [{type(value).__name__}, {size}]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
