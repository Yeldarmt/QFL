# deps-audit — QFL-W11, финальная проверка перед PR

База сравнения: `git diff ae0c152..HEAD` (9 коммитов, 101 файл, +7336/-405).

## Область (независимая проверка, не на слово)

- `git diff ae0c152..HEAD --name-only` не содержит ни `mobile/pubspec.yaml`, ни `mobile/pubspec.lock`, ни `backend/requirements/*.txt`, ни `package.json`/`yarn.lock`.
- `git diff ae0c152..HEAD --numstat` — бинарных изменений (`- -`) нет; grep по расширениям (`png|jpg|jpeg|gif|svg|webp|ttf|otf|woff2?|ico|pdf|mp4|mov`) по списку изменённых файлов — пусто.
- `grep -il pillow backend/requirements/*.txt` — не найдено; Pillow с недели 10 в манифест не просочился.

**Вывод: манифестов и новых бинарных файлов в дифе нет.**

## Точечные проверки из промпта

1. **`mobile/pubspec.yaml`** — `git diff ae0c152..HEAD -- mobile/pubspec.yaml backend/requirements/` пустой. Ни зависимости, ни ассета не добавлено.
2. **`backend/requirements/*`** — файлов два (`base.txt`, `dev.txt`), диф по ним пуст, Pillow отсутствует.
3. **`backend/apps/providers/fixtures/season_2026.json`** — диф добавляет ровно 24 объекта матчей (`external_id` 1077–1100, тур 24, сезон 2026), проверено `grep -c` по добавленным строкам. Ни одна из добавленных строк не содержит `http`, `storage`, `logo`, `photo`, `kffleague`, `.pdf`, `.png`, `.jpg` — новых ссылок на медиа источника нет. В файле действительно есть ссылки `https://kffleague.kz/storage/qfl-files/protocol_pdfs/*.pdf`, но они лежат в строках 4058–4298, а диф этой недели начинается с хунка `@@ -4416,366 @@` — это старые записи из предыдущих недель, неделя W11 их не касалась и не добавляла новых.
4. **Dart-клиент `mobile/lib/api/`** — соответствует `docs/openapi.yaml`: диф схемы добавляет один путь `/api/v1/fantasy/rounds/{round}/summary/` и схемы `FixtureDifficultyLevel`, `RoundSummary`; в клиенте это ровно `v1FantasyRoundsSummaryRetrieve()` в `v1_client.dart` + новые файлы `models/fixture_difficulty_level.dart` и `models/round_summary.dart`. Импорты во всех новых/изменённых generated-файлах — только уже используемые в проекте пакеты (`dio`, `retrofit`, `freezed_annotation`) и относительные импорты внутри `mobile/lib/api/`. Новых pub-пакетов генерация не тянет.

## Находки

Нет. Всё чисто.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| — | — | находок нет | — | — |

**Итог:** зависимостей добавлено — 0 (манифесты backend и mobile не тронуты, Pillow из W10 не просочился); новых ассетов/медиа-ссылок — 0 (в т.ч. в фикстуре season_2026.json, добавившей 24 матча); дельта веса бандла — не измерялась, т.к. измерять нечего.
