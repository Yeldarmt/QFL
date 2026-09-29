# i18n sweep — QFL-W12b, этап 2 («Прайс-лист своим экраном»)

База сравнения: `git diff ad852c7` (рабочее дерево, некоммичено) + прямое чтение новых файлов
(`price_list_screen.dart`, `widgets/price_list_row.dart`, `widgets/price_filter_chips.dart`, не
отслежены git'ом на момент проверки).

Механизм — ARB (`flutter gen-l10n`), template kk, три локали kk/ru/en (`.claude/pipeline.config.md`).

## Находки

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| 1 | `fantasyPriceListMaxPriceLabel` в kk-словаре: «Баға потолоғы: {price}» — «потолоғы» это русское «потолок» + казахский аффикс «-ы», гибрид, а не казахское слово. Нигде больше в `app_kk.arb` слово «потолок» не встречается (проверено grep), то есть это не устоявшийся в проекте заимствованный термин вроде «Бюджет»/«лимит» — единичный разовый огрех перевода в отличие от корректных ru «Потолок цены» и en «Price ceiling» | `mobile/lib/l10n/arb/app_kk.arb:2228` | (вне таксономии — качество перевода/выбор слова) | Заменить на нормальное казахское выражение, напр. `"Баға шегі: {price}"` («ценовой предел») — по аналогии с уже принятым в проекте «лимит»/«шегі» (ср. `errorClubLimit`, `fantasyBudgetLabel`/«Бюджетке сай» рядом) |

Больше хардкода, неполных локалей, динамических ключей, ручной склейки/плюрализации или
форматирования без локали в дифе этапа не найдено.

## Что проверено

- Новые файлы целиком: `mobile/lib/features/fantasy/price_list_screen.dart`,
  `mobile/lib/features/fantasy/widgets/price_list_row.dart`,
  `mobile/lib/features/fantasy/widgets/price_filter_chips.dart`.
- Диф `home_screen.dart` (пункт «Тағы» → `fantasyPriceListTitle`), `transfers_screen.dart`
  (кнопка AppBar → `fantasyPriceListTitle` как tooltip), `player_facts.dart` (публичные
  `PlayerCalendarSection`/`CalendarRow`, перенесены из `player_panel_sheet.dart` без новой копии),
  `player_panel_sheet.dart` (только удаление приватных дублей `_Calendar`/`_CalendarRow`),
  `player_picker_sheet.dart` (только замена приватных `_ClubFilter`/`_SortFilter`/`_PlayerRow` на
  публичные версии, копия не изменилась).
- Все семь новых ключей (`fantasyPriceListTitle`, `fantasyPriceListSearchHint`,
  `fantasyPriceListFilters`, `fantasyFilterPositionAll`, `fantasyPriceListMaxPriceLabel`,
  `fantasyPriceListMaxPriceUnlimited`, `fantasyPriceListFiltersClear`) — во всех трёх ARB, ни один
  не используется в одностороннем порядке и ни один не остался неиспользуемым в коде.
- Плейсхолдер `{price}` в `fantasyPriceListMaxPriceLabel`: в коде
  (`price_list_screen.dart:333`) значение приходит из
  `Money.fromTenths(...).format(l10n.localeName)` — форматирование денег идёт через `Money`,
  ручной склейки числа со строкой нет.
- Динамические ключи: `PositionEnum.label(l10n)` (`core/l10n/enum_labels.dart:31-39`) — явный
  `switch`, не склейка строки с кодом; та же схема, что и у остальных enum-подписей проекта.
- Переиспользование `fantasyPickEmpty` для пустого результата поиска/фильтра прайс-листа —
  описание ключа уже общее («Прайс-лист пуст: сужен фильтрами»), подходит и для полноэкранного
  прайс-листа, дублирующего ключа заводить не пришлось.
- `club?.name` / `team.name` / `price.player.name` — данные из API (имена игроков/клубов), не
  пользовательская копия приложения; тот же паттерн уже был в `player_picker_sheet.dart` до этапа.
- Тестовые ожидания в `mobile/test/features/fantasy/price_list_screen_test.dart` (`find.text(...)`
  на казахские строки) — тестовые данные, не пользовательская копия приложения, не флагую.

## Сводка по языкам

- kk: +7 ключей (template), из них 1 — качество перевода (см. находку №1).
- ru: +7 ключей, расхождений с kk/en по покрытию нет.
- en: +7 ключей, расхождений с kk/ru по покрытию нет.

## Осознанно не переводится

- Имена игроков и клубов (`price.player.name`, `club.name`, `team.name`) — данные из бэкенда, не
  строки приложения; локализация справочника — явными полями `name_kk/name_ru/name_en` на
  бэкенде (CLAUDE.md), к копии экрана отношения не имеет.
- Тестовые строки-заглушки («Ойыншы Нөмір1» и т. п.) в `price_list_screen_test.dart` — тестовые
  данные, не пользовательская копия.
