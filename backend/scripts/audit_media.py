"""Аудит медиа источника: лого клубов, фото игроков, цвет комплекта (QFL-W9, этап 1).

Три вопроса, от которых зависит вся неделя, и все три меряются по кешу, а не гаданием:

| Вопрос | Откуда берётся | Кому нужен ответ |
|---|---|---|
| У скольких клубов есть логотип | `detail.home_team.logo_url` матча | этап 7 (стенд демо) |
| У скольких игроков есть фото и в каких вариантах | `lineups.*.starters[].photo_url` | этапы 2–3 |
| Постоянен ли цвет комплекта между матчами | `lineups.*.kit_color` | гейт 3: откуда форма клуба |

Считается по составам, а не по страницам клубов: в `.probe-cache/` лежит одна страница клуба
из шестнадцати, а матчевых — 179. Состав несёт `photo_url` каждого вышедшего игрока и
`kit_color` своей стороны, то есть даёт и покрытие фото, и разрез цвета по матчам. Цена —
граница выборки: игрок, не выходивший на поле ни разу, в замер не попадает. Она названа в
отчёте числом, а не умолчана.

Ограничения §5.2 те же, что у соседних скриптов, но обещание «без сети» здесь выполняется
ЯВНО, а не подразумевается: `probe_source.fetch` при промахе кеша молча уходит в HTTP, и на
непрогретом клоне дефолтный прогон пошёл бы к источнику, упёрся в 403 и разомкнул общий
предохранитель `KffClient` для ingest-воркеров. Поэтому наличие страницы в кеше проверяется до
обращения, а пропуски считаются и печатаются: замер по половине сезона обязан выглядеть как
замер по половине сезона, а не как полный. Единственная дорога в сеть — флаг `--probe`.

**`--probe` отвечает на гейт недели: доступны ли файлы медиа сейчас.** Источник с 2026-09-15
отвечает `403` на `QFL-bot/0.1`, но это отказ ПАРСЕРУ на HTML-страницы, а картинки в
приложении грузит устройство пользователя с того же хоста. Проверка делается двумя честными
идентификаторами — нашего парсера и нашего же приложения (`dart:io`, его шлёт `Image.network`
с устройства). Браузерный User-Agent не подставляется: выдавать себя за браузер — это обход
защиты чужого ресурса, и решение не делать этого принято на неделе 8 (§11). Ответ на вопрос
«увидит ли пользователь картинку» он всё равно не дал бы: пользователь ходит не браузером.

Запросы — только `HEAD`: нужен код ответа и размер, а не байты картинки. За редиректом
проверка НЕ идёт: рантайм-клиент на каждом хопе заново проверяет хост и `robots.txt`
(`kff/client.py::_next_hop`), и повторять эту политику в разовом скрипте значило бы завести её
вторую копию — ровно то, чего сказано не делать. Редирект сам по себе ответ на вопрос «отдаётся
ли файл», и он попадает в отчёт как есть.

Запуск (из /app):  python -m scripts.audit_media [первый_id] [последний_id] [--probe]
"""

from __future__ import annotations

import collections
import json
import sys
import time
from typing import Any

import httpx

from apps.providers.kff.client import (
    DISALLOWED_PREFIXES,
    USER_AGENT,
    PageNotFoundError,
    path_matches,
)
from scripts.audit_assists import SEASON_ID
from scripts.probe_source import BASE_URL, CACHE_DIR, cache_path, match_payloads

# User-Agent нашего приложения на устройстве. `dio` своего не ставит, картинки грузит
# `Image.network` — обе дороги ведут в `dart:io`, который подписывается так.
APP_USER_AGENT = "Dart/3.9 (dart:io)"

# Пауза между живыми запросами. Своё число, а не импорт из клиента: там оно защищает
# источник при обходе сотен страниц, здесь запросов единицы, и связывать их значило бы
# завязать разовый скрипт на рантайм-константу, к которой он отношения не имеет.
PROBE_PAUSE_SEC = 2.0

# Варианты фото, которые источник отдаёт на каждого игрока. Порядок — от мелкого к
# крупному, он же порядок в отчёте.
PHOTO_FIELDS = (
    "photo_url_avatar",
    "photo_url_leaderboard",
    "photo_url_player_page",
    "photo_url",
)


class MediaTally:
    """Счётчики одного прогона.

    Классом, а не полудюжиной словарей в `main`: их шесть, они заполняются в трёх местах
    и печатаются в четырёх — разъехались бы при первой же правке.
    """

    def __init__(self) -> None:
        self.team_logos: dict[int, str] = {}
        self.team_names: dict[int, str] = {}
        self.player_photos: dict[int, str] = {}
        self.players_seen: set[int] = set()
        # Цвет комплекта: клуб → сколько матчей сыграно в каждом цвете.
        self.kits: dict[int, collections.Counter[str]] = collections.defaultdict(
            collections.Counter
        )
        self.matches_scanned = 0
        # Страницы диапазона, которых в кеше нет: за ними скрипт в сеть не идёт.
        self.not_cached = 0

    def note_team(self, team: dict[str, Any] | None) -> None:
        """Логотип и имя клуба из сводки матча."""
        if not isinstance(team, dict):
            return
        team_id = team.get("id")
        if not isinstance(team_id, int):
            return
        self.team_names[team_id] = str(team.get("name") or "")
        logo = team.get("logo_url")
        if isinstance(logo, str) and logo:
            self.team_logos[team_id] = logo

    def note_side(self, side: dict[str, Any] | None) -> None:
        """Состав одной стороны: фото вышедших и цвет её комплекта в этом матче."""
        if not isinstance(side, dict):
            return
        team_id = side.get("team_id")
        kit = side.get("kit_color")
        if isinstance(team_id, int) and isinstance(kit, str) and kit:
            self.kits[team_id][kit.upper()] += 1
        for group in ("starters", "substitutes"):
            for player in side.get(group) or []:
                if not isinstance(player, dict):
                    continue
                player_id = player.get("player_id")
                if not isinstance(player_id, int):
                    continue
                self.players_seen.add(player_id)
                photo = player.get("photo_url")
                if isinstance(photo, str) and photo:
                    self.player_photos[player_id] = photo


def _percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f} %" if whole else "—"


def _extension(url: str) -> str:
    return url.rsplit(".", 1)[-1].lower() if "." in url.rsplit("/", 1)[-1] else "без расширения"


def cached_only(match_id: int) -> bool:
    """Лежит ли страница матча в кеше.

    Проверяется до `match_payloads`, потому что `fetch` при промахе уходит в сеть — см.
    докстроку модуля. URL собирается тем же выражением, что и там; разъехаться они не могут
    незаметно, потому что промах кеша сразу стал бы походом к источнику.
    """
    return cache_path(f"{BASE_URL}/ru/matches/{match_id}").exists()


def collect(first: int, last: int) -> MediaTally:
    """Обход матчевых страниц кеша: логотипы, фото составов, цвета комплектов."""
    tally = MediaTally()
    for match_id in range(first, last + 1):
        if not cached_only(match_id):
            tally.not_cached += 1
            continue
        try:
            detail, lineup, _events = match_payloads(match_id)
        except PageNotFoundError:
            # «Дыра» в нумерации — штатная ситуация при обходе диапазона.
            continue
        if detail is None or detail.get("season_id") != SEASON_ID:
            continue
        tally.matches_scanned += 1
        tally.note_team(detail.get("home_team"))
        tally.note_team(detail.get("away_team"))
        for key in ("home_team", "away_team"):
            tally.note_side(((lineup or {}).get("lineups") or {}).get(key))
    return tally


def sample_variants(team_id: int = 92) -> dict[str, str]:
    """Четыре варианта фото одного игрока — из payload страницы клуба.

    Состав матча несёт только `photo_url`; остальные три варианта источник называет на
    странице клуба. Имена файлов у них с хешем (`_player_page_6bd33445.png`), вывести их
    из основного URL нельзя — только прочитать. Страница берётся из кеша, сеть не трогается.
    """
    from apps.providers.kff.rsc import flight, json_after
    from scripts.probe_source import fetch

    url = f"{BASE_URL}/ru/team/{team_id}"
    if not cache_path(url).exists():
        return {}
    payload = flight(fetch(url))
    players = json_after(payload, f'"teams:{team_id}:{SEASON_ID}:ru:players":')
    for player in players if isinstance(players, list) else []:
        if not isinstance(player, dict):
            continue
        urls = {field: player.get(field) for field in PHOTO_FIELDS}
        if all(isinstance(url, str) and url for url in urls.values()):
            return {field: str(url) for field, url in urls.items()}
    return {}


def probe(sample_photo: str, sample_logo: str, variants: dict[str, str]) -> list[dict[str, Any]]:
    """Живая проверка CDN: отдаются ли файлы и сколько весят варианты фото.

    `HEAD`, а не `GET`: нужен код ответа и `Content-Length`, а качать картинку ради этого —
    лишний трафик чужого хоста. Редирект не разворачивается — см. докстроку модуля.
    """
    checks: list[tuple[str, str, str]] = [
        ("гейт: наш парсер", sample_photo, USER_AGENT),
        ("гейт: наше приложение", sample_photo, APP_USER_AGENT),
        ("логотип клуба", sample_logo, APP_USER_AGENT),
    ]
    # Веса вариантов фото: тот же игрок, четыре размера — от них зависит, какой вариант
    # уедет в карточку на поле, а какой на экран игрока.
    checks += [(f"вариант {field}", url, APP_USER_AGENT) for field, url in variants.items()]

    results: list[dict[str, Any]] = []
    for index, (label, url, agent) in enumerate(checks):
        path = url.removeprefix(BASE_URL)
        if any(path_matches(path, prefix) for prefix in DISALLOWED_PREFIXES):
            results.append({"label": label, "url": url, "skipped": "закрыт robots.txt"})
            continue
        if index:
            time.sleep(PROBE_PAUSE_SEC)
        try:
            response = httpx.head(
                url, headers={"User-Agent": agent}, follow_redirects=False, timeout=15
            )
        except httpx.HTTPError as exc:
            results.append({"label": label, "url": url, "error": type(exc).__name__})
            continue
        row: dict[str, Any] = {
            "label": label,
            "url": url,
            "agent": agent,
            "status": response.status_code,
            "bytes": int(response.headers.get("Content-Length") or 0),
            "type": response.headers.get("Content-Type", ""),
        }
        if response.is_redirect:
            row["redirect_to"] = response.headers.get("Location", "")
        results.append(row)
    return results


def report(tally: MediaTally, probes: list[dict[str, Any]]) -> None:
    """Печать сводки: доли, форматы, разрез цвета комплекта, результаты живой проверки."""
    teams = len(tally.team_names)
    print(f"\nМатчей разобрано: {tally.matches_scanned}, клубов встречено: {teams}")
    if tally.not_cached:
        print(f"Страниц диапазона нет в кеше: {tally.not_cached} — за ними в сеть не ходили")

    print(f"\n## Логотипы клубов: {len(tally.team_logos)} из {teams}")
    formats = collections.Counter(_extension(url) for url in tally.team_logos.values())
    print("Форматы:", ", ".join(f"{ext} — {count}" for ext, count in formats.most_common()))
    for team_id, name in sorted(tally.team_names.items(), key=lambda pair: pair[1]):
        if team_id not in tally.team_logos:
            print(f"  БЕЗ ЛОГОТИПА: {name} (id {team_id})")

    seen = len(tally.players_seen)
    share = _percent(len(tally.player_photos), seen)
    print(f"\n## Фото игроков: {len(tally.player_photos)} из {seen} вышедших на поле ({share})")
    photo_formats = collections.Counter(_extension(url) for url in tally.player_photos.values())
    print("Форматы:", ", ".join(f"{ext} — {count}" for ext, count in photo_formats.most_common()))

    print("\n## Цвет комплекта по клубам (гейт 3)")
    stable = 0

    def by_name(pair: tuple[int, collections.Counter[str]]) -> str:
        return tally.team_names.get(pair[0], "")

    for team_id, colors in sorted(tally.kits.items(), key=by_name):
        name = tally.team_names.get(team_id, f"id {team_id}")
        if len(colors) == 1:
            stable += 1
        shown = ", ".join(f"{color} ×{count}" for color, count in colors.most_common())
        print(f"  {name}: {len(colors)} цвет(ов) — {shown}")
    print(f"Постоянен ровно один цвет у {stable} из {len(tally.kits)} клубов")

    if probes:
        print("\n## Живая проверка CDN")
        for row in probes:
            if "skipped" in row:
                print(f"  {row['label']}: пропущен — {row['skipped']}")
            elif "error" in row:
                print(f"  {row['label']}: ошибка {row['error']}")
            else:
                size = f"{row['bytes'] / 1024:.0f} КБ" if row["bytes"] else "размер не указан"
                print(f"  {row['label']}: {row['status']}, {size}, {row['type']}")


def main(argv: list[str]) -> int:
    positional = [arg for arg in argv if not arg.startswith("--")]
    first = int(positional[0]) if positional else 884
    last = int(positional[1]) if len(positional) > 1 else 1060

    tally = collect(first, last)
    if not tally.matches_scanned:
        print("В кеше нет ни одной матчевой страницы этого диапазона — замер невозможен")
        return 2

    probes: list[dict[str, Any]] = []
    if "--probe" in argv:
        photo = next(iter(tally.player_photos.values()), "")
        logo = next(iter(tally.team_logos.values()), "")
        if photo and logo:
            probes = probe(photo, logo, sample_variants())

    report(tally, probes)

    summary = {
        "matches_scanned": tally.matches_scanned,
        "not_cached": tally.not_cached,
        "teams": len(tally.team_names),
        "teams_with_logo": len(tally.team_logos),
        "players_seen": len(tally.players_seen),
        "players_with_photo": len(tally.player_photos),
        "kits": {str(team): dict(colors) for team, colors in tally.kits.items()},
        "probes": probes,
    }
    out = CACHE_DIR / "media_audit.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nСводка: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
