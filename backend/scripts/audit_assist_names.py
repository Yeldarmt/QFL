"""Сколько потерянных ассистов возвращает резолв по имени (QFL-W8, этап 2).

Этап 1 замерил, что 54 гола из 365 подписаны только именем ассистента, и предупредил:
«точное совпадение строки даст меньше 54» — источник пишет имена в двух графиках. Этот
скрипт меряет, сколько из них действительно возвращается, и тем закрывает критерий приёмки
«доля разрешённых ассистов выросла против замера этапа 1».

Сравнение берётся из рантайма (`apps.ingest.mappers.pick_by_name`), а не пишется здесь
заново: скрипт со своей копией правила мерил бы не то, что делает код на бою.

Составы читаются из ключа `matches:<id>:ru:lineup`, а НЕ из `:detail` — тот заявки не несёт
и молча отдаёт пустой список. На этом первый прогон замера показал 0 из 54.

Запуск (из /app):  python -m scripts.audit_assist_names [первый_id] [последний_id] [--force]
"""

from __future__ import annotations

import json
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
django.setup()

from apps.ingest.mappers import pick_by_name  # noqa: E402
from apps.providers.kff import parsers  # noqa: E402
from apps.providers.kff.client import PageNotFoundError  # noqa: E402
from scripts.audit_assists import SEASON_ID, assist_category  # noqa: E402
from scripts.probe_source import CACHE_DIR, match_payloads  # noqa: E402

GOAL_TYPES = ("goal", "penalty")


def main(argv: list[str]) -> int:
    force = "--force" in argv
    positional = [arg for arg in argv if not arg.startswith("--")]
    first = int(positional[0]) if positional else 884
    last = int(positional[1]) if len(positional) > 1 else 1060

    resolved = unresolved = played = 0
    misses: list[str] = []

    for match_id in range(first, last + 1):
        try:
            detail, lineup, events = match_payloads(match_id, force=force)
        except PageNotFoundError:
            continue
        if detail is None or detail.get("season_id") != SEASON_ID or not detail.get("has_score"):
            continue
        played += 1

        slots = parsers.lineup_slots(lineup or {})
        for event in (events or {}).get("events") or []:
            if str(event.get("event_type")) not in GOAL_TYPES:
                continue
            if assist_category(event) != "name":
                continue

            # Резолв идёт по составу той же команды: ассистент играет за забившего.
            squad = [slot for slot in slots if slot.team_external_id == str(event.get("team_id"))]
            name = str(event.get("assist_player_name") or "")
            index = pick_by_name(name, [(slot.first_name, slot.last_name) for slot in squad])
            if index is None:
                unresolved += 1
                if len(misses) < 10:
                    misses.append(f"матч {match_id}: {name!r}")
            else:
                resolved += 1

    total = resolved + unresolved
    print(f"\nсыгранных матчей: {played}")
    print(f"ассистов, подписанных только именем: {total}")
    if total:
        print(f"  возвращается резолвом по имени: {resolved} ({resolved / total:.0%})")
        print(f"  остаётся нерезолвленными:      {unresolved} ({unresolved / total:.0%})")
    if misses:
        print("\nне привязались — примеры:")
        for miss in misses:
            print(f"  {miss}")

    (CACHE_DIR / "assist_name_audit.json").write_text(
        json.dumps(
            {
                "matches_played": played,
                "name_only_assists": total,
                "resolved_by_name": resolved,
                "still_unresolved": unresolved,
                "miss_examples": misses,
            },
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
