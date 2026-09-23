# Dead code — QFL-W11, этап 1 «Экран трансферов»

База: `git diff ae0c152` + 6 untracked новых файлов
(`transfers_screen.dart`, `data/transfer_diff.dart`, `widgets/transfers_header.dart`,
`widgets/transfer_confirm_sheet.dart`, `widgets/header_fact.dart`, `widgets/squad_view_switch.dart`).
Область: только mobile (Flutter), только осиротевшее из-за этого дифа.

## Итог: 0 удалить / 0 под вопросом

Ничего осиротевшего не найдено. Автор сам вычистил все прямые последствия
переноса трансфера на новый экран; ниже — подтверждение по каждому
заявленному удалению плюс независимый проход по диффу.

## Проверено и подтверждено удалённым (0 ссылок, зачищено корректно)

| # | Что | Где было | Почему осиротело | Как проверено | Уверенность |
|---|-----|----------|------------------|----------------|-------------|
| 1 | `_replace` + `onReplace` (callback на «Моей команде») | `fantasy_screen.dart` (`_TeamState`) | Замена ушла на экран трансферов (`PlayerPanelActions.squad` больше не даёт `onReplace`) | `grep -rn "onReplace"` по `lib/` и `test/` — только определение `PlayerPanelActions.onReplace` (поле, живо) и его использование в новом `transfers_screen.dart:235` (`PlayerPanelActions.transfers(onReplace: () => _replace(...))`); `_replace(` в `fantasy_screen.dart` отсутствует, живёт только в `transfers_screen.dart:244` (новая функция с тем же именем и назначением — не сирота, а перенос) | высокая |
| 2 | `_ViewModeSwitch` (приватный виджет) | `fantasy_screen.dart` | Переехал в `widgets/squad_view_switch.dart` как публичный `SquadViewSwitch`, нужный обоим экранам | `grep -rn "_ViewModeSwitch" lib test` — 0 совпадений; `SquadViewSwitch` используется в `fantasy_screen.dart` и `transfers_screen.dart`, `flutter analyze` чист | высокая |
| 3 | `_Fact` (приватный виджет факта шапки) | `widgets/team_header.dart` | Переехал в `widgets/header_fact.dart` как публичный `HeaderFact`, нужный шапке трансферов | `grep -rn "\b_Fact\b" lib test` — 0; `HeaderFact` используется в `team_header.dart` и новом `widgets/transfers_header.dart` | высокая |
| 4 | Параметр `preview` у `TeamHeader` и функция `_priceOf` | `widgets/team_header.dart` | Шапка «Моей команды» больше не показывает цену несохранённой правки — это теперь показывает шапка трансферов из `transferDiffProvider`/`transferPreviewProvider` | `grep -rn "TeamHeader(" -A5` — ни одного `preview:` аргумента; `grep -rn "_priceOf" lib test` — 0; `transferPreviewProvider` жив — используется в `squad_summary_providers.dart` (внутри `transferDiffProvider`) и в `transfers_screen.dart:150` | высокая |
| 5 | Ключ локали `fantasyTransferSummary` | `l10n/arb/app_{en,ru,kk}.arb` | Строка «N трансферов · −K очков» в шапке «Моей команды» ушла вместе с `_priceOf`; в трансферах цена и список подтверждения оформлены отдельными ключами (`transfersCostLabel`, `transfersCostExplained` и т.д.) | Ключ отсутствует во всех трёх ARB (`grep -n "\"fantasyTransferSummary\"" lib/l10n/arb/*.arb` → 0); удалён из исключений `arb_completeness_test.dart` (диф подтверждён); единственные оставшиеся упоминания строки — текст `description` соседнего ключа `leagueSeasonSummary` в трёх ARB и в сгенерированном `app_l10n.dart` («по тому же правилу, что ... `fantasyTransferSummary`») — это документационная ссылка на паттерн, не код, и `app_l10n.dart` не коммитится (генерируется `flutter gen-l10n` из ARB, источник правды — ARB) | высокая |

## Независимый проход (что ещё могло осиротеть)

- **`PlayerPanelActions` — старый безымянный конструктор.** Заменён на `.squad`/`.transfers`. `grep -rn "PlayerPanelActions("` по `lib/`+`test/` — только вызовы двух именованных конструкторов, старой формы нет. `flutter analyze` чист (конструктор всё равно был бы отмечен неиспользуемым импортом/типом, если бы что-то осталось).
- **`squad_field.dart` / `squad_rows.dart`: новый параметр `prices`.** Не сирота — активно используется в обоих виджетах (`SquadSlot.price`, `_SquadRow.price`) для показа цены на «Моей команде» (пустой каталог — no-op) и на трансферах (реальный каталог).
- **Тестовые хелперы.** `player_panel_test.dart`: тест `'замена из панели открывает прайс-лист своей линии'` переписан в `'панель «Моей команды» уводит в трансферы, а не меняет игрока'`, старых ссылок на кнопку «Ауыстыру» на «Моей команде» не осталось (`expect(..., findsNothing)` явно проверяет исчезновение). `transfers_and_chips_test.dart`: локальный `_replace` — тестовый хелпер, а не осиротевший код продукта.
- **Импорты во всех тронутых файлах** (`fantasy_screen.dart`, `team_header.dart`, `squad_summary_providers.dart`, `player_panel_sheet.dart`) — построчно сверены, неиспользуемых нет; подтверждено также прогоном `flutter analyze` (0 замечаний, baseline проекта — 0).
- **Недостижимый код в изменённых функциях.** В `_TeamState.build`/панели ветвления (`if (actions.onCaptain != null && !actions.isStarter)`, `if (actions.onTransfers case final onTransfers?)` и т.п.) просмотрены построчно — все ветки достижимы, недостижимых `return`/`throw` не внесено.

## Осознанно оставлено (выглядит смежным, но живое)

- **`showPlayerPicker` и `widgets/player_picker_sheet.dart`** — вход сбора состава на «Моей команде» (пустые слоты при незавершённой сборке) остаётся; используется в `fantasy_screen.dart:347`. Дополнительно теперь вызывается и из нового `transfers_screen.dart:248` (замена на экране трансферов) — общий шит, два вызывающих места.
- **`fantasyReplacePlayer`** — подпись кнопки «Заменить», её больше не показывает панель на «Моей команде» (там теперь `onTransfers`/`fantasyPanelGoToTransfers`), но показывает панель на новом экране трансферов (`PlayerPanelActions.transfers` → `onReplace` → кнопка с этим лейблом, `player_panel_sheet.dart:380`). Ключ жив во всех трёх ARB и в `app_l10n.dart`.
- **`transferPreviewProvider`** — раньше читался только шапкой «Моей команды» (удалено), теперь читается `transferDiffProvider` (`squad_summary_providers.dart`) и напрямую `transfers_screen.dart` — публичный провайдер модуля, не сирота.
- **`fantasyPanelSwapPlaces` / обмен местами (`onSwap`)** — не тронут этой задачей, остаётся действием «Моей команды» (kickoff-решение: расстановка — не трансфер), используется как и раньше.
- **Упоминания `fantasyTransferSummary` в `description` соседнего ключа `leagueSeasonSummary`** (три ARB + сгенерированный `app_l10n.dart`) — это текст комментария-обоснования паттерна («по тому же правилу, что...»), не ссылка на несуществующий ключ и не код; безопасно оставить, при следующей правке `leagueSeasonSummary` можно почистить формулировку, но это уже пре-существующая мелочь не в объёме этого дифа.

## Проверки окружения
- `flutter analyze` (mobile): "No issues found!" — 0 issues, соответствует baseline проекта.
- Диф проверен как отслеживаемыми изменениями (`git diff ae0c152`), так и содержимым 6 untracked новых файлов (прочитаны/учтены как источники использования, не как объект поиска сирот — сироты ищутся в удалённых/заменённых кусках, не в добавленном).
