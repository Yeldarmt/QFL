"""Аудит полноты ассистов по всем сыгранным турам сезона-2026 (QFL-W8, этап 1).

Зачем отдельный прогон, когда есть `audit_event_types`: тот считает типы событий, а здесь
нужен разрез внутри одного типа — **чем именно источник подписал ассистента**. Разница
практическая: от неё зависит, сколько ассистов возвращается правкой `ingest/mappers.py`, а
сколько недостижимо без КФФ.

Четыре категории разрешимости, по убыванию надёжности:

| Категория | Что есть в payload | Что может код |
|---|---|---|
| `id`      | `assist_player_id`      | привязывает сегодня |
| `number`  | только `assist_player_number` | привязывает сегодня (по паре клуб+номер) |
| `name`    | только `assist_player_name`   | **теряет**: DTO это поле не несёт |
| `none`    | ничего                        | ничего, вопрос к КФФ |

Ограничения §5.2 те же, что у соседних скриптов: запросы идут через `probe_source.fetch`
(rate limit 2 сек, честный User-Agent, запрет `/api/` и `/_next/`), сырые ответы кешируются
в `.probe-cache/` и в git не попадают.

Запуск (из /app):  python -m scripts.audit_assists [первый_id] [последний_id] [--force]

`--force` обходит дисковый кеш и тянет страницы заново — нужен, когда проверяется не доля
ассистов, а живость источника: не сменилась ли структура страницы и доигрались ли новые
туры. Без флага прогон бесплатный и не трогает сеть вовсе.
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

# Типы событий, у которых ассистент вообще уместен. `own_goal` и `missed_penalty`
# исключены намеренно: у автогола ассистента нет по смыслу, у незабитого — нечему
# ассистировать. Оба попали бы в категорию `none` и завысили бы долю «нет ничего».
GOAL_TYPES = ("goal", "penalty")

# Минута, после которой событие считается сыгранным в добавленное время. Источник отдаёт
# такие минуты обычными числами (91, 92, ... — в базе встречалась 106-я), отдельной
# нотации «90+3» у него нет.
#
# Значение намеренно своё, а не импорт `apps.ingest.aggregation.FULL_TIME_MINUTE`: там оно
# означает границу интервала присутствия на поле в рантайме, здесь — порог, по которому
# аудит классифицирует минуты источника. Совпадение чисел случайно, и связывать их импортом
# значит завязать разовый скрипт на семантику, которая к нему отношения не имеет.
FULL_TIME_MINUTE = 90

CATEGORIES = ("id", "number", "name", "none")


def assist_category(event: dict[str, Any]) -> str:
    """Чем источник подписал ассистента у этого гола.

    Порядок проверок — от надёжного к слабому: идентификатор важнее номера, номер важнее
    имени. Иначе гол с полным набором полей попал бы в категорию слабейшего из них и
    занизил бы оценку того, что код умеет сегодня.
    """
    if event.get("assist_player_id") is not None:
        return "id"
    if event.get("assist_player_number") is not None:
        return "number"
    if str(event.get("assist_player_name") or "").strip():
        return "name"
    return "none"


def match_payloads(
    match_id: int, *, force: bool = False
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Detail и events одного матча из RSC-payload его страницы."""
    html = fetch(f"{BASE_URL}/ru/matches/{match_id}", force=force)
    payload = flight(html)
    detail = json_after(payload, f'"matches:{match_id}:ru:detail":')
    events = json_after(payload, f'"matches:{match_id}:ru:events":')
    return (
        detail if isinstance(detail, dict) else None,
        events if isinstance(events, dict) else None,
    )


def main(argv: list[str]) -> int:
    force = "--force" in argv
    positional = [arg for arg in argv if not arg.startswith("--")]
    first = int(positional[0]) if positional else 884
    last = int(positional[1]) if len(positional) > 1 else 1060

    # Разрез «тип события × категория разрешимости»: пенальти считаем отдельно от голов с
    # игры — аудит недели 1 уже отмечал, что у пенальти ассистента не бывает, и смешивать
    # их в одну долю значит занижать её без причины.
    by_type: dict[str, collections.Counter[str]] = {
        event_type: collections.Counter() for event_type in GOAL_TYPES
    }
    name_only_examples: list[str] = []
    scanned = played = skipped = 0
    stoppage_events = total_events = 0
    latest_minute = 0

    for match_id in range(first, last + 1):
        try:
            detail, events = match_payloads(match_id, force=force)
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
        for event in (events or {}).get("events") or []:
            total_events += 1
            minute = int(event.get("minute") or 0)
            latest_minute = max(latest_minute, minute)
            if minute > FULL_TIME_MINUTE:
                stoppage_events += 1

            event_type = str(event.get("event_type"))
            if event_type not in by_type:
                continue

            category = assist_category(event)
            by_type[event_type][category] += 1
            if category == "name" and len(name_only_examples) < 5:
                name_only_examples.append(
                    f"матч {match_id}, {minute}' — {event.get('assist_player_name')}"
                )

    _report(by_type, played, scanned, total_events, stoppage_events, latest_minute)
    if name_only_examples:
        print("\nассистент подписан только именем — примеры:")
        for example in name_only_examples:
            print(f"  {example}")

    summary = {
        "matches_played": played,
        "pages_scanned": scanned,
        "pages_skipped": skipped,
        "events_total": total_events,
        "events_after_full_time": stoppage_events,
        "latest_minute": latest_minute,
        "assists": {event_type: dict(counter) for event_type, counter in by_type.items()},
        "name_only_examples": name_only_examples,
    }
    (CACHE_DIR / "assist_audit.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return 0


def _report(
    by_type: dict[str, collections.Counter[str]],
    played: int,
    scanned: int,
    total_events: int,
    stoppage_events: int,
    latest_minute: int,
) -> None:
    """Печатает сводку так, чтобы её можно было перенести в отчёт без пересчёта."""
    print(f"\nпросмотрено страниц: {scanned}, сыгранных матчей сезона-2026: {played}")
    print(f"событий всего: {total_events}")
    print(
        f"событий после {FULL_TIME_MINUTE}-й минуты: {stoppage_events}"
        f" (самая поздняя — {latest_minute}-я)"
    )

    for event_type, counter in by_type.items():
        total = sum(counter.values())
        if not total:
            print(f"\n{event_type}: событий нет")
            continue
        resolvable_now = counter["id"] + counter["number"]
        recoverable = counter["name"]
        print(f"\n{event_type}: {total}")
        for category in CATEGORIES:
            count = counter[category]
            print(f"  {category:8s} {count:4d}  ({count / total:.0%})")
        print(f"  привязывается сегодня: {resolvable_now} ({resolvable_now / total:.0%})")
        print(f"  вернётся правкой DTO:  {recoverable} ({recoverable / total:.0%})")
        print(f"  только через КФФ:      {counter['none']} ({counter['none'] / total:.0%})")


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
