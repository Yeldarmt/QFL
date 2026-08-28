"""Расширенный аудит типов событий по всем сыгранным турам сезона-2026.

Первый аудит (docs/data-audit.md) строился на 8 матчах и ошибочно записал автоголы и
незабитые пенальти как отсутствующие. Этот прогон проходит весь сезон, чтобы редкие типы
событий — прежде всего отражённый пенальти — либо нашлись, либо были признаны
отсутствующими на достаточной выборке.

Ограничения §5.2 те же: запросы идут через `probe_source.fetch` (rate limit 2 сек, честный
User-Agent, запрет `/api/` и `/_next/`), сырые ответы кешируются.

Запуск (из /app):  python -m scripts.audit_event_types [первый_id] [последний_id]
"""

from __future__ import annotations

import collections
import json
import sys
from typing import Any

from apps.providers.kff.client import PageNotFoundError
from apps.providers.kff.rsc import flight, json_after
from scripts.probe_source import BASE_URL, CACHE_DIR, fetch

SEASON_ID = 200


def match_payloads(match_id: int) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    html = fetch(f"{BASE_URL}/ru/matches/{match_id}")
    payload = flight(html)
    detail = json_after(payload, f'"matches:{match_id}:ru:detail":')
    events = json_after(payload, f'"matches:{match_id}:ru:events":')
    return (
        detail if isinstance(detail, dict) else None,
        events if isinstance(events, dict) else None,
    )


def main(argv: list[str]) -> int:
    first = int(argv[0]) if argv else 884
    last = int(argv[1]) if len(argv) > 1 else 1060

    types: collections.Counter[str] = collections.Counter()
    per_tour: collections.Counter[int] = collections.Counter()
    examples: dict[str, list[str]] = collections.defaultdict(list)
    scanned = played = skipped = 0
    null_player = total_events = 0

    for match_id in range(first, last + 1):
        try:
            detail, events = match_payloads(match_id)
        except PageNotFoundError:
            # «Дыра» в нумерации идентификаторов — штатная ситуация при обходе диапазона.
            print(f"[skip] {match_id}: страницы нет")
            skipped += 1
            continue
        scanned += 1

        if detail is None or detail.get("season_id") != SEASON_ID:
            skipped += 1
            continue
        if not detail.get("has_score"):
            continue

        played += 1
        per_tour[int(detail.get("tour") or 0)] += 1
        for event in (events or {}).get("events") or []:
            total_events += 1
            event_type = str(event.get("event_type"))
            types[event_type] += 1
            if event.get("player_id") is None:
                null_player += 1
            if len(examples[event_type]) < 3:
                examples[event_type].append(
                    f"матч {match_id}, {event.get('minute')}' — {event.get('player_name') or '?'}"
                )

    print(f"\nпросмотрено страниц: {scanned}, сыгранных матчей сезона-2026: {played}")
    first_tour, last_tour = min(per_tour, default=0), max(per_tour, default=0)
    print(f"туров затронуто: {len(per_tour)} ({first_tour}–{last_tour})")
    print(f"событий всего: {total_events}, без player_id: {null_player}", end="")
    if total_events:
        print(f" ({null_player / total_events:.0%})")
    else:
        print()
    print("\nтипы событий:")
    for event_type, count in types.most_common():
        print(f"  {event_type:18s} {count:5d}   напр.: {examples[event_type][0]}")

    summary = {
        "matches_played": played,
        "events_total": total_events,
        "events_without_player_id": null_player,
        "types": dict(types),
        "tours": dict(sorted(per_tour.items())),
    }
    (CACHE_DIR / "event_type_audit.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
