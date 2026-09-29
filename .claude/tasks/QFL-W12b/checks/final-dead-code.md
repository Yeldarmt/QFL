# Dead code — QFL-W12b, финальный прогон всей ветки

База: `git diff 7bf22d5..HEAD` (merge-base с `main`), ветка `feature/QFL-W12b-fdr-price-list`,
коммиты `ad852c7` + `c22e684`. Область — `mobile/`.

Этап 1 — skip («сиротеть было нечему»). Этап 2 — `checks/stage-2-dead-code.md`, 0 находок на
вынос трёх приватных виджетов (`_PlayerRow`→`PriceListRow`, `_ClubFilter`→`ClubFilterChip`,
`_SortFilter`→`SortFilterChip`) в публичные. Этот прогон смотрит на то, что видно только по
дифу всей ветки разом — три пункта из задания.

## 1. Точка входа «Күнтізбе» (замена ссылки на «Матчи» сеткой FDR в `home_screen.dart`)

Ссылка использовала **разделяемый** ключ `l10n.navMatches` (заголовок таба «Матчи» +
`AppBar` `matches_screen.dart`), не отдельный ключ под саму ссылку с дома. После замены
`navMatches` остаётся живым в двух других местах.

Как проверено: `grep -rn "navMatches" mobile/lib mobile/test` — 3 живых использования вне
объявлений (`app_shell.dart:46` нижняя навигация, `matches_screen.dart:23` заголовок экрана) плюс
объявления в `app_l10n*.dart`/ARB. Осиротевшего ключа нет — сироту искать было не в чем.

## 2. Новые файлы обоих этапов — импорт и использование

| Файл | Импортируется из | Как проверено |
|---|---|---|
| `features/fantasy/data/fixture_grid.dart` | `fixture_difficulty_screen.dart` (lib), `fixture_grid_test.dart` (test) | grep по `import 'package:qfl/features/fantasy/data/fixture_grid.dart'` |
| `features/fantasy/fixture_difficulty_screen.dart` | `core/router/app_router.dart` (роут `fixtures`) | grep импорта + роут `AppRoutes.fantasyFixtures` используется в `home_screen.dart:221` (`context.push`) и в `fixture_difficulty_screen_test.dart:127` |
| `features/fantasy/price_list_screen.dart` | `core/router/app_router.dart` (роут `price-list`) | grep импорта + роут `AppRoutes.fantasyPriceList` используется в `home_screen.dart:232` и `transfers_screen.dart:61` (`context.push`), в `price_list_screen_test.dart:107` |
| `features/fantasy/widgets/price_list_row.dart` | `price_list_screen.dart` и `player_picker_sheet.dart` (заменил приватный `_PlayerRow`, см. stage-2) | grep импорта в обоих файлах |
| `features/fantasy/widgets/price_filter_chips.dart` | `price_list_screen.dart` и `player_picker_sheet.dart` (заменил `_ClubFilter`/`_SortFilter`) | grep импорта в обоих файлах |
| `features/fantasy/fixture_difficulty_providers.dart` | **не новый в этой ветке** — существует с недели 11 (`a613579`), до merge-base; используется `fixture_difficulty_screen.dart` (новый), `widgets/opponent_label.dart`, и тестами | `git log --oneline` по файлу; grep импортов — 4 живых использования |

Все шесть файлов, названных в задании, реально используются. `fixture_difficulty_providers.dart`
не входит в диф ветки (создан на неделе 11) — упомянут в задании как контекст, а не как файл,
который эта ветка добавила; проверен наравне с остальными для полноты.

Попутно (не спрашивалось, но относится к «файлы целиком»): `flutter analyze` на всём `mobile/`
чист (0 issues, ожидаемый baseline), что исключает неиспользуемые импорты/приватные символы во
всём пакете, включая новые файлы.

## 3. Новые ARB-ключи обоих этапов — используются в коде

| Ключ | Использований (вне `l10n/app_l10n*.dart` и ARB) |
|---|---|
| `fixtureDifficultyTitle` | 2 (`home_screen.dart`, `fixture_difficulty_screen.dart`) |
| `fixtureGridPreviousRounds` | 1 (`fixture_grid.dart`/`fixture_difficulty_screen.dart`) |
| `fixtureGridNextRounds` | 1 |
| `fixtureDifficultyExplainedTitle` | 1 |
| `fixtureDifficultyExplainedBody` | 1 |
| `fantasyPriceListTitle` | 3 (`home_screen.dart`, `transfers_screen.dart` AppBar-кнопка, `price_list_screen.dart`) |
| `fantasyPriceListSearchHint` | 1 |
| `fantasyPriceListFilters` | 1 |
| `fantasyFilterPositionAll` | 1 |
| `fantasyPriceListMaxPriceLabel` | 1 |
| `fantasyPriceListMaxPriceUnlimited` | 1 |
| `fantasyPriceListFiltersClear` | 1 |

Как проверено: `grep -rl "\.<key>\b" mobile/lib mobile/test`, исключая файлы объявления
(`l10n/app_l10n*.dart`) — у каждого ключа минимум одно использование как геттера/метода `l10n.*`.
Ноль ключей с 0 использований.

## Попутные проверки (не находки, для полноты картины по «удалённым и заменённым» местам дифа)

- `home_screen.dart`: `go(AppRoutes.matches)` заменён на `push(AppRoutes.fantasyFixtures)` —
  недостижимого кода не оставляет, вся ветка условия удалена вместе со старым `onTap`.
- `player_panel_sheet.dart`: приватные `_Calendar`/`_CalendarRow` удалены целиком, заменены
  публичными `PlayerCalendarSection`/`CalendarRow` в `widgets/player_facts.dart` (уже добавлены
  этим же дифом) — импорты `points_format.dart`, `section_title.dart`, `data/player_calendar.dart`,
  `widgets/opponent_label.dart` ушли из `player_panel_sheet.dart`, но остались используемыми:
  подтверждено grep — все четыре импортированы в `player_facts.dart`, `CalendarRound` (тип из
  `player_calendar.dart`) используется в трёх файлах (`player_calendar.dart`, `player_facts.dart`,
  `price_list_row.dart`).
- `player_picker_sheet.dart`: аналогично — `player_avatar.dart`, `pick_refusal_label.dart`
  ушли из импортов файла, найдены живыми в `price_list_row.dart`.
- `core/time/league_time.dart`: новый метод `formatDate` — используется в
  `fixture_difficulty_screen.dart:297` и в тесте; правка соседней строки — только
  переформатирование (dart format), логика не менялась.
- `transfers_screen.dart`: правка чисто аддитивная (добавлена кнопка AppBar), ничего не
  осиротело.

## Итог

**0 удалить / 0 под вопросом.**

- Точка входа «Күнтізбе»: старая ссылка использовала общий ключ `navMatches`, который остаётся
  в 2 других живых местах — отдельного осиротевшего ключа нет.
- 6 названных в задании файлов (плюс сверх-проверенный `fixture_difficulty_providers.dart`,
  пре-существующий с недели 11) — все реально импортируются и используются.
- 12 новых ARB-ключей обоих этапов — у каждого ≥1 использование в коде, не только объявление.
- `flutter analyze` — 0 issues (подтверждает отсутствие неиспользуемых импортов/символов на
  уровне всего пакета).

**Осознанно оставлено:** ничего специфичного не потребовалось — все проверенные символы либо
используются напрямую, либо (widgets из stage-2) уже задокументированы как публичный API,
вынесенный из приватных виджетов тем же дифом. Пре-существующий код вне дифа (`reuse_baseline`)
не проверялся — не в области задания.
