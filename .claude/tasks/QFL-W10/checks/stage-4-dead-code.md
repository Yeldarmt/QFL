# Dead code — QFL-W10, этап 4 «Панель игрока вместо полосы действий»

База сравнения: `a7e4032` → рабочее дерево (включая неотслеживаемые
`player_calendar.dart`, `player_facts.dart`, `player_panel_sheet.dart`,
`player_panel_test.dart`).

## Итог

**0 удалить / 1 под вопросом.** Мёртвого кода, осиротевшего из-за этого дифа,
не найдено. Одна ARB-строка требует ручной сверки локалей (см. «под
вопросом»).

## Что проверено (диф этапа)

| # | Что | Где | Проверка | Результат |
|---|-----|-----|----------|-----------|
| 1 | `SquadSelectionBar` | `squad_selection_bar.dart` (удалён) | grep по `lib/` и `test/` на `SquadSelectionBar`/`squad_selection_bar` — 0 хитов; импорт убран и из `fantasy_screen.dart`, и из `squad_edit_test.dart` в этом же дифе | не сирота — файл и все ссылки удалены атомарно |
| 2 | `_PlayerCard`/`_Metrics`/`_Metric`/`_ownershipShare` | вынесены из `player_picker_sheet.dart` в `player_facts.dart` (`PlayerFacts`/`PlayerMetrics`/`_Metric`/`_ownershipShare`) | сверил построчно оба файла: все поля, импорты (`intl`, `points_format`, `fact_row`, `section_title`, `season_stats_table`, `form_sparkline`) и call-сайты (`player_picker_sheet.dart:513,519`, `player_panel_sheet.dart:123,172`) переехали вместе | не сирота — переезд без потерь, оба потребителя используют новые публичные классы |
| 3 | `SquadEditing.onTap` | убрано поле в `squad_field.dart` | grep `SquadEditing(` — 2 хита (`fantasy_screen.dart:230`, определение), ни один не передаёт `onTap`; `_TeamState._onTap` переименован в `_onPlayer` и используется через новый `SquadField.onPlayer` | не сирота — поле и его единственный call-site убраны согласованно |
| 4 | строка бейджей (капитан/вице/номер замены) под полосой отделки | `squad_field.dart`, `_FilledSlot` | замена на `Stack`+`Positioned` в углах формы подтверждена диффом; `flutter analyze` — 0 замечаний, `flutter test test/features/fantasy/ test/features/share/share_cards_test.dart test/core/l10n/arb_completeness_test.dart` — 188/188 passed, включая обновлённые `squad_field_test.dart` (новый тест на положение повязки) и `share_cards_test.dart` (холст с соперником) | не сирота — старая раскладка и её тест удалены вместе, новая раскладка покрыта новым тестом |
| 5 | ARB-ключ `fantasyPlayerSelected` | `app_{kk,ru,en}.arb` | grep по всем трём ARB и по `lib/l10n/app_l10n*.dart` (сгенерированным) — 0 хитов везде | не сирота, а уже убранный мусор — ключ удалён из ARB **в этом же дифе** вместе с генерируемыми файлами, значит `flutter gen-l10n` прогнан; отдельного действия не требует |
| 6 | ARB-ключи `fantasySwapHint`, `fantasyCancelSelection`, `fantasyBenchOrderSemantics`, `fantasyCaptainFromStarters` | ARB + генерированные `app_l10n_*.dart` | grep по `lib/` (исключая генерированные файлы) — каждый ключ используется: `fantasySwapHint`/`fantasyCancelSelection` → `_SwapHint` (`fantasy_screen.dart`) и `fantasyCancelSelection` ещё раз в `player_picker_sheet.dart`; `fantasyBenchOrderSemantics` → `_BenchOrderMark` (`squad_field.dart`); `fantasyCaptainFromStarters` → `_Actions` (`player_panel_sheet.dart`) | живые — унаследованы новыми виджетами, не сироты |
| 7 | семейство `fantasyPanel*` (11 ключей: `fantasyPanelSubtitle`, `PriceLabel`, `SwapPlaces`, `FullProfile`, `FormTitle`, `FixturesTitle`, `NoForm`, `NoFixtures`, `NoMatch`, `AvailabilityUnknown`, `NoSeriesData`) | добавлены в ARB этим дифом | grep каждого ключа по `lib/` (исключая `l10n/app_l10n*.dart`) — ровно 1 хит на ключ, все в `player_panel_sheet.dart` | не добавлены впустую — все использованы; `fantasyPanelSubtitle` внесён в whitelist склейки в `arb_completeness_test.dart` (интерполяция уже локализованных значений, тот же паттерн, что у соседних записей) |
| 8 | токены `AppSizes.playerAvatarPanel`, `AppSizes.squadSlotMark` | добавлены в `app_spacing.dart` этим дифом | grep — `playerAvatarPanel` используется в `player_panel_sheet.dart:207` (`PlayerAvatar` в шапке), `squadSlotMark` — в `squad_field.dart` (`_BenchOrderMark`, ширина/высота круга) | не сироты — оба применены сразу |
| 9 | `Armband.onKit` | добавлен параметр в `armband.dart` | grep `onKit` — используется в `_CaptainArmband`/`_ViceCaptainArmband` (`squad_field.dart`), проверяется тестом `squad_field_test.dart` («повязка стоит В углу плитки...», `armband.onKit == true`) | не сирота |
| 10 | недостижимые ветки в изменённых функциях | `_TeamState._onPlayer`/`_openPanel` (`fantasy_screen.dart`), ветвление `onTap` в `squad_field.dart` (`onPlayer == null ? null : ...`) | трассировал вручную обе ветки (обмен начат/не начат; `editing == null` на закрытом туре) — обе достижимы и покрыты тестами (`squad_edit_test.dart`: обмен, отмена, режим чтения после дедлайна) | недостижимого кода не найдено |

## Дополнительно (сборка/анализ, не только грепы)

- `flutter analyze` (baseline 0 issues) — 0 замечаний после дифа: не поймал бы неиспользуемые импорты/приватные символы, но подтверждает их отсутствие.
- `flutter test test/features/fantasy/ test/features/share/share_cards_test.dart test/core/l10n/arb_completeness_test.dart` — 188 passed, 0 failed (включая новый `player_panel_test.dart` и переписанный `squad_edit_test.dart`).

## Под вопросом

- ARB-ключ `fantasyPanelSubtitle` и остальные 10 ключей `fantasyPanel*` проверены построчным grep только по `mobile/lib`; не проверял, нет ли **старых снимков строк** (голден-файлы скриншотов/снапшотов вне `test/`, если такие в репо заведены отдельным механизмом) — не нашёл таких файлов при беглом поиске (`find mobile -iname '*golden*'` пуст), но специально не искал вне `mobile/`.

## Осознанно оставлено

- `player_picker_sheet.dart` — `_PlayerRow`/`_MissesRound` и остальная разметка листа выбора не тронуты этим пунктом задачи (не в диффе удаления/замены) — не анализировались на мёртвый код, это вне области этапа.
- `SquadEditing.canSwap`, `SquadEditing.onSwap` — сохранены как есть, используются и полем, и панелью (`onSwap` панели лишь переводит поле в режим ожидания второго игрока через `setState`, не дублирует логику обмена) — не дублирование, а разделение «выбрать» / «подтвердить».
- Комментарии-обоснования (простыни `///` с историей замеров переполнения холста и т. п.) не в счёт мёртвого кода — это документация решений по CLAUDE.md (комментарии по-русски), не код.
- `PlayerCalendarKey`, `playerCalendarProvider` (`my_team_providers.dart`) — новый код этапа, не может быть сиротой по определению методологии (файл/символ только добавлен).
