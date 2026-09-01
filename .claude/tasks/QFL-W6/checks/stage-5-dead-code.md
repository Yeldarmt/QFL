# Dead code — QFL-W6, этап 5 «Выбор игроков, трансферы, фишки»

База сравнения: `d1b5cb1` + неотслеженные файлы (`git status --short`, `??`).
Область: `git diff d1b5cb1` (mobile + backend), плюс новые файлы `features/fantasy/data/*`,
`features/fantasy/*_providers.dart`, `widgets/assembly_field.dart`, `widgets/chips_sheet.dart`,
`widgets/player_picker_sheet.dart`.

## Итог

1 удалить / 0 под вопросом.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | ARB-ключ `fantasySortLabel` (общая подпись «Сортировка»/«Sort»/«Реттеу», без семантики конкретного значения) | `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, сгенерированные `app_l10n*.dart` | Ключ добавлен этим этапом вместе с остальными ключами сортировки прайс-листа, но `_SortFilter` в `mobile/lib/features/fantasy/widgets/player_picker_sheet.dart:302-333` рисует чип текстом ТЕКУЩЕГО значения (`fantasySortPriceDesc`/`fantasySortPriceAsc`/`fantasySortName`), а не общей подписью — под общий заголовок места в вёрстке не осталось. Не «осиротел от удаления», а «добавлен и не подключен» — тот же класс мёртвого кода, что и осиротевший символ. | `grep -rn "fantasySortLabel" mobile/lib mobile/test` — 0 вызовов `l10n.fantasySortLabel` (только объявления getter'а в четырёх файлах: `app_l10n.dart`, `app_l10n_kk/ru/en.dart` и определения в трёх `.arb`); `comm` по ключам всех трёх ARB между `d1b5cb1` и рабочим деревом подтвердил, что ключ добавлен в этом дифе (не переживший прошлый этап сирота); прочитан весь `player_picker_sheet.dart` — других мест, где мог бы стоять общий заголовок сортировки, нет. | высокая |

## Под вопросом

Пусто — всё, что вызывало сомнение, удалось подтвердить за разумное время (см. ниже).

## Осознанно оставлено

- **`_EmptySquad` и её ключи `fantasySquadEmptyTitle`/`fantasySquadEmptyBody`** (`mobile/lib/features/fantasy/widgets/squad_field.dart:279-318`) — ветка `layout.isEmpty` внутри `SquadField` больше не единственный путь показа «состав не собран»: при открытом туре `fantasy_screen.dart` теперь уводит в `AssemblyField` (`squadAssemblyProvider` возвращает не-`null`, пока `team.round != null`, состава на сервере нет и черновика нет — см. `squad_assembly_providers.dart:34-56`). Но при **закрытом дедлайне** (`_isLocked == true`) `assembly` принудительно `null` (`fantasy_screen.dart:128-129`), и `SquadField` рисуется с `layout = SquadLayout.of(widget.team.squad)` — если состав так и не был собран до дедлайна, `layout.isEmpty` истинно и `_EmptySquad` показывается с плашкой замка. Ветка достижима, как и ожидалось по брифу («да, при закрытом дедлайне»); её собственный тест (`my_team_test.dart`) заменён на сценарий сбора (`Құрам жинау`), но сама ветка кода и ключи не удалены и не осиротели — они переехали на более узкий, но реальный кейс. Автотеста именно на «дедлайн закрыт + состав никогда не собирался» в этом этапе нет (что не входит в область dead-code-проверки).
- **`PositionRow`** (был приватным `_PositionRow`, стал публичным, `squad_field.dart:326`) — намеренно расширен до публичного ради переиспользования: используется и в `squad_field.dart` (2 места — старт и пустая схема), и в новом `widgets/assembly_field.dart:80`. Комментарий в коде это же объясняет.
- **`_SlotBuilder`** — typedef удалён вместе со своим единственным использованием (заменён инлайновой сигнатурой в `_BenchRow`); `grep -rn "_SlotBuilder"` — 0 совпадений. Ничего не осталось висеть, поэтому это не «удалить», а подтверждение чистоты рефактора.
- **Новые файлы `features/fantasy/data/*` и `*_providers.dart`** (`pick_refusal_label.dart`, `price_catalog.dart`, `price_list_repository.dart`, `squad_assembly.dart`, `transfer_preview.dart`, `price_list_providers.dart`, `squad_assembly_providers.dart`, `squad_summary_providers.dart`, `widgets/assembly_field.dart`, `widgets/chips_sheet.dart`, `widgets/player_picker_sheet.dart`) — у каждого публичного экспорта (`PriceCatalog`, `PickRefusal`, `refuseToPick`, `SquadAssembly`, `defaultFormation`, `TransferPreview`, `transferPenalty`, `isWildcard`, `squadAssemblyProvider`, `priceCatalogProvider`, `seriesBudgetProvider`, `fantasySeriesProvider`, `pricesProvider`, `priceListRepositoryProvider`, `draftBudgetLeftProvider`, `transferPreviewProvider`, `AssemblyField`, `showChipsSheet`, `showPlayerPicker`, `PickRefusalLabel.label`) нашёлся хотя бы один вызов вне файла определения — все подключены через `fantasy_screen.dart`, `squad_draft_providers.dart`, `team_header.dart`, `squad_selection_bar.dart` или друг через друга. Проверено построчным grep по каждому символу. `mobile/lib/api/` (генерируемый OpenAPI-клиент, включая новые поля `transfer_baseline`, `Chip`, `ChipEnum`-эндпоинты) не проверялся на мёртвые модели — по условиям задачи это не в счёт.
- **`maxPlayersPerClub`, `defaultFormation`, `wholePriceList`** — публичные верхнеуровневые константы, но используются только внутри своего же файла (`price_catalog.dart`, `squad_assembly.dart`, `price_list_providers.dart`). Не мёртвый код (есть живой вызов), просто не вынесены наружу другими файлами.
- **`flutter analyze`** (very_good_analysis) прогнан по всему `mobile/` — 0 замечаний, включая `unused_element`/`unused_import`; подтверждает отсутствие осиротевших приватных символов и неиспользуемых импортов в изменённых файлах.
- **ARB-ключи**: сравнение множества ключей всех трёх `.arb` между `d1b5cb1` и рабочим деревом (`comm -23`/`-13` по отсортированным спискам `json.load`) показало **0 удалённых ключей** — только добавленные (31 новый ключ на серию/фишки/трансферы/сортировку/выбор игрока), из которых все, кроме `fantasySortLabel` (см. находку выше), подключены.
- **Backend (`serializers.py`, `teams.py`)** — правки полностью аддитивны (`transfer_baseline`), старый код не убирался, сирот нет.
