# Dead code — QFL-W9, этап 5 «Экран команды по раскладке FPL»

База сравнения: `git diff 492b485...` (коммит этапа 4) → рабочее дерево.

## Итог

1 удалить / 0 под вопросом.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `AppSizes.playerAvatarSlot` (константа `40.0`) | `mobile/lib/core/theme/app_spacing.dart:114` | Добавлена этим этапом как фиксированный размер фото на карточке места, но реальный размер фото на `_FilledSlot` считается динамически через `AppSizes.squadSlotPhotoRatio` (`squad_field.dart:665`, `size: width * AppSizes.squadSlotPhotoRatio`) — константа осталась от промежуточного варианта (фикс. размер → доля от ширины) и ни разу не подключена. | `grep -rn "playerAvatarSlot" mobile/` — единственное совпадение — само определение; в `mobile/lib`, `mobile/test`, `mobile/integration_test` вызовов нет. | высокая |

## Осознанно оставлено / подтверждено живым

- **`PositionRow`** (`squad_field.dart:378`) — из состава и черновика поля этап убрал (заменено на `_Pitch`), но у виджета остался вызывающий — `assembly_field.dart:63` (`AssemblyField`, экран сбора состава, не тронут этим этапом). Параметр `position` там используется по назначению — рисует подпись линии (`position.label(...)`, `squad_field.dart:400`). Не мёртв.
- **`PriceCatalog` / `PriceCatalog.empty` / `PriceCatalog.of` / `priceCatalogProvider`** — из `SquadShareCard` и `squad_share_button.dart` соединение с прайс-листом убрано этим этапом, но у типа и провайдера остались другие вызывающие: `squad_summary_providers.dart:33`, `squad_draft_providers.dart:114`, `fantasy_screen.dart:322`, `squad_assembly.dart:74` (`PriceCatalog.of`). Проверено grep по `mobile/lib` — 4 живых call-site вне удалённого.
- **`_Slot`, `_logoSize`** (были в `squad_share_card.dart`) — удалены целиком тем же файлом, где определялись (private-классы, `_`-префикс, видимость только внутри файла) — сироты в принципе невозможны, других файлов с этим именем нет.
- **`logoUrls` → `imageUrls`** — геттер переименован и на новое имя переключён единственный вызывающий (`squad_share_button.dart:49`, `images: card.imageUrls`). Старое имя `logoUrls` по всему `mobile/` не встречается (grep 0 хитов) — переименование, не осколок.
- **`Armband`** — используется помимо `squad_field.dart` (`_CaptainArmband`/`_ViceCaptainArmband`) также в `player_points_tile.dart:56`. Живой.
- **`ClubLogo`** — потерял вызывающего в `squad_share_card.dart` (там теперь цвет формы вместо логотипа), но используется в 8 остальных местах: `standings_table.dart`, `player_screen.dart`, `team_screen.dart`, `team_list.dart`, `league_card.dart`, `match_card.dart`, `match_header.dart`, `club_sheet.dart` (+ юнит-тесты `club_logo_test.dart`). Живой, потеря одного вызывающего не осиротила виджет.
- **`ClubMonogram`** — используется из `ClubLogo` (фолбэк без картинки, `club_logo.dart:60`) и напрямую тестами (`club_monogram_test.dart`). Живой.
- **`AppSizes.squadSlot`, `AppSizes.squadSlotTrim`, `AppSizes.squadSlotPhotoRatio`** — все три подключены в `squad_field.dart` (строки 474, 696, 665 соответственно). Живые.
- **`AppColors.pitch`, `AppColors.pitchLine`** — подключены в `_Pitch`/`_PitchMarkings` (`squad_field.dart:295`, `:344`). Живые.
- **`readableOn` (`hex_color.dart`)** — не осколок, а извлечённая общая функция: логика была инлайн в `club_monogram.dart`, этим этапом вынесена и используется в двух местах (`club_monogram.dart`, `squad_field.dart:_FilledSlot`). Оба вызывающих живы.

## Что смотрел, но не нашёл проблем

- Недостижимый код после замены `for (position, players) in layout.starters) PositionRow(...)` на `_Pitch(...)` внутри `SquadField`/`_EmptySquad` build-методов — веток без выхода нет, замена полная.
- Ключи локалей ARB (`app_en/kk/ru.arb`) — диф добавляет только новые ключи (`fantasySlotSemantics` и т.п.), удалённых копий, оставляющих осиротевшие строки, нет; `arb_completeness_test.dart` обновлён синхронно.
- Ассеты — этап не добавлял и не убирал файлы-картинки/шрифты (только рисование `CustomPainter`), ссылок из CSS/манифестов нет (Flutter-проект).
- Barrel-файлы (`api/export.dart` и подобные) — не переэкспортируют ни один из удалённых символов (`_Slot`, `_logoSize`, старый `logoUrls`).
