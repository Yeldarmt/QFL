# Dead code — QFL-W12b, этап 2 («Прайс-лист своим экраном»)

База сравнения: `git diff ad852c7` (рабочее дерево против предыдущего этапа, некоммичено).

## Итог

0 удалить / 0 под вопросом.

Осиротевшего кода из-за этого дифа не нашлось. Вынос трёх приватных виджетов в публичные сделан «дочиста»: старые приватные классы полностью удалены из исходных файлов (не оставлены рядом с новыми публичными), импорты в обоих файлах-источниках подрезаны ровно до того, что ещё используется, и `dart analyze` по всем шести затронутым/новым файлам не даёт ни одного замечания (что ловит как раз неиспользуемые импорты и мёртвые приватные элементы).

## Проверено предметно

| # | Что | Где | Проверка | Результат |
|---|-----|-----|----------|-----------|
| 1 | `_PlayerRow`/`_MissesRound` | `widgets/player_picker_sheet.dart` (до дифа) | grep по `mobile/lib` и `mobile/test` на `_PlayerRow`, `_MissesRound` | 0 совпадений вне нового `widgets/price_list_row.dart` — старый код удалён целиком, не задвоен |
| 2 | `_ClubFilter`/`_SortFilter` | `widgets/player_picker_sheet.dart` (до дифа) | grep на `_ClubFilter`, `_SortFilter` по репо | 0 совпадений — удалены, заменены вызовами `ClubFilterChip`/`SortFilterChip` |
| 3 | `_Calendar`/`_CalendarRow` | `widgets/player_panel_sheet.dart` (до дифа) | grep на `_Calendar\b`, `_CalendarRow` по репо | 0 совпадений в fantasy-виджетах; единственное совпадение `_Calendar` — не связанный класс в `features/matches/matches_screen.dart` (свой приватный виджет того же имени, существовал до этой задачи, не путается импортами — разные файлы) |
| 4 | Импорты `player_picker_sheet.dart` | сам файл | построчное чтение diff + полный текущий листинг файла | `player_avatar.dart` и `pick_refusal_label.dart` удалены (переехали в `price_list_row.dart`), `player_facts.dart` удалён (использовался только из `_PlayerRow`), добавлены `price_filter_chips.dart`/`price_list_row.dart` — все текущие импорты используются в теле файла |
| 5 | Импорты `player_panel_sheet.dart` | сам файл | построчное чтение diff + полный текущий листинг файла | `points_format.dart`, `section_title.dart`, `data/player_calendar.dart`, `widgets/opponent_label.dart` удалены (использовались только внутри удалённых `_Calendar`/`_CalendarRow`) — в оставшемся теле файла на них ссылок нет |
| 6 | `PriceListRow`, `ClubFilterChip`, `SortFilterChip`, `PlayerCalendarSection`, `CalendarRow` (новые публичные символы) | `widgets/price_list_row.dart`, `widgets/price_filter_chips.dart`, `widgets/player_facts.dart` | grep каждого имени по `mobile/lib` и `mobile/test` | у каждого ≥2 вызывающих места: старый (панель/пикер) + новый `price_list_screen.dart` — публичность оправдана реальным вторым потребителем, не задел на будущее |
| 7 | `dart analyze` на 6 изменённых/новых файлах | `player_picker_sheet.dart`, `player_panel_sheet.dart`, `price_list_row.dart`, `price_filter_chips.dart`, `player_facts.dart`, `price_list_screen.dart` | `dart analyze <файлы>` | «No issues found!» — 0 неиспользуемых импортов, 0 недостижимого кода, 0 неиспользуемых приватных элементов |
| 8 | Новые ARB-ключи `fantasyPriceListTitle`, `fantasyPriceListSearchHint`, `fantasyPriceListFilters`, `fantasyFilterPositionAll`, `fantasyPriceListMaxPriceLabel`, `fantasyPriceListMaxPriceUnlimited`, `fantasyPriceListFiltersClear` | добавлены в `app_kk.arb`/`app_ru.arb`/`app_en.arb` | grep `l10n.<key>` по `mobile/lib`/`mobile/test` на каждый из 7 ключей | все 7 использованы: 5 — только в `price_list_screen.dart`, `fantasyPriceListTitle` — ещё и в `transfers_screen.dart`, `home_screen.dart` (тултип/заголовок входов на новый экран) — ни один ключ не осиротел |
| 9 | Роутинг/точки входа на новый экран | `app_router.dart`, `app_routes.dart`, `home_screen.dart`, `transfers_screen.dart` | чтение diff | новый роут `AppRoutes.fantasyPriceList` подключён в `app_router.dart` и используется двумя вызывающими местами (`home_screen.dart`, `transfers_screen.dart`) — не осиротевший маршрут |

## Под вопросом

Нет пунктов под вопросом.

## Осознанно оставлено

- `_MissesRound` в новом `widgets/price_list_row.dart` (строки 170+) — приватный хелпер внутри самого файла, где он используется (`PriceListRow` строит `if (missesRound) const _MissesRound()` в том же файле). Не является дубликатом старого `_MissesRound` из `player_picker_sheet.dart` — это тот же виджет, переехавший вместе со строкой прайс-листа в её новый дом; старая копия удалена (см. пункт 1 таблицы).
- `_Calendar` в `features/matches/matches_screen.dart` — не связан с вынесенным `_Calendar` из `player_panel_sheet.dart`: другой файл, другой домен (сетка календаря матчей тура, а не календарь игрока), существовал до этой задачи и не тронут диффом. Оставлен как есть — вне области проверки (пре-существующий код).
