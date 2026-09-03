# Dead-code check — QFL-W7, этап 1

База сравнения: `git diff 38207df` (незакоммиченные правки, ветка `feature/QFL-W7-push-share-landing`).

## Итог

Осиротевшего кода не найдено. 0 удалить / 0 под вопросом.

## Что смотрел

**Триггер проверки** — замена `ClubMonogram` на `ClubLogo` в трёх файлах
(`mobile/lib/features/standings/widgets/standings_table.dart`,
`mobile/lib/features/matches/widgets/match_card.dart`,
`mobile/lib/features/matches/widgets/match_header.dart`) и удаление в них импорта
`core/widgets/club_monogram.dart`.

- `mobile/lib/core/widgets/club_logo.dart` — не новый файл этого этапа: не изменился между `38207df` и рабочим деревом (`git diff 38207df -- .../club_logo.dart` пуст), уже существовал на базе и уже использовался в 9 продовых файлах (`team_screen.dart`, `player_screen.dart`, `catalog/widgets/team_list.dart`, `leagues/widgets/league_card.dart`, `profile/widgets/favorite_club_selector.dart`, `fantasy/widgets/player_picker_sheet.dart` и др., все не тронуты этим дифом). Этап лишь довёл оставшиеся 3 прямых использования `ClubMonogram` до общего паттерна.
- `ClubLogo.build()` (`mobile/lib/core/widgets/club_logo.dart:44`) сам инстанцирует `ClubMonogram(...)` и использует его как fallback на пустой `logoUrl`, на время загрузки (`loadingBuilder`) и на ошибку сети (`errorBuilder`). То есть `ClubMonogram` остаётся живой прямой зависимостью `ClubLogo`, а не сиротой.
- **Как проверено (`ClubMonogram` как символ):** `grep -rn "ClubMonogram" mobile/lib mobile/test` — есть использование в `club_logo.dart:44` (прод) и в `test/core/widgets/club_monogram_test.dart` + `test/features/catalog/team_screen_test.dart` (последний тестирует `team_screen.dart`, который использует `ClubLogo`/монограмму-фолбэк и этим дифом не затронут). `grep -rln "widgets/club_monogram.dart"` — импортируют `club_logo.dart` (прод-код) и два тестовых файла. Ни один barrel/export-файл виджет не ре-экспортирует (в `lib/core/widgets/` барреля нет).
- **Тест `mobile/test/core/widgets/club_monogram_test.dart`:** не тронут этим дифом (`git diff 38207df` пуст), проверяет живой публичный виджет — не сирота.
- **ARB-ключи:** диф трогает `app_kk/ru/en.arb` только добавлением новых ключей `errorRetryAfterSeconds` / `errorRetryAfterMinutes` (используются из `error_labels.dart` → `load_failure_view.dart`, оба изменения аддитивные). Удалённых ключей нет — `git diff 38207df -- lib/l10n/arb/*.arb` показывает только `+` строки. `ClubMonogram`/`ClubLogo` строковых ключей ARB не используют (виджет без текста, буква не локализуется).
- **Импорты в трёх изменённых файлах:** в каждом заменена ровно одна строка импорта (`club_monogram.dart` → `club_logo.dart`), остальные импорты и код файлов не менялись — новых неиспользуемых импортов не появилось.
- **Остальные файлы дифа** (`error_labels.dart`, `load_failure_view.dart` + тест, `app_theme.dart`, `seed_fantasy_rivals.py` + тест, `AndroidManifest.xml`, `Info.plist`, `web/index.html`, `web/manifest.json`) — просмотрены построчно: везде только добавления (новые геттеры/методы/поля темы/гард команды) и переименования строковых констант (`qfl` → `QFL`). Ни одного удалённого или замененного символа, который мог бы оставить сироту — раздел неприменим.

## Осознанно оставлено

- `mobile/lib/core/widgets/club_monogram.dart` и `mobile/test/core/widgets/club_monogram_test.dart` — публичный виджет-фолбэк, встроенная зависимость `ClubLogo` (пустой `logoUrl`, `loadingBuilder`, `errorBuilder`); тест по-прежнему покрывает единственную реализацию монограммы, живую в проде.
- `mobile/test/features/catalog/team_screen_test.dart` (импортирует `ClubMonogram` напрямую) — вне области этого дифа, файл не менялся; проверяет `team_screen.dart`, где логотип-фолбэк остаётся монограммой.

## Под вопросом

Нет пунктов — все находки подтверждены за разумное время.
