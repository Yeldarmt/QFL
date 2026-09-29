# security-review — QFL-W12b, финальный прогон (вся ветка)

База сравнения: `git diff 7bf22d5..HEAD` (merge-base с `main`, ветка `feature/QFL-W12b-fdr-price-list`, коммиты `ad852c7` + `c22e684`).

## Результат: находок нет

Скоуп подтверждён: диф трогает только `mobile/lib/**`, `mobile/test/**` и markdown-документы `.claude/tasks/QFL-W12b/*.md`. Бэкенд (`backend/`), манифесты, `.env`/ключи — не тронуты.

Просмотрены детально: `core/router/app_router.dart`/`app_routes.dart`, `core/time/league_time.dart`, `features/fantasy/fixture_difficulty_screen.dart` (новый), `data/fixture_grid.dart` (новый), `price_list_screen.dart` (новый), `transfers_screen.dart`, `home_screen.dart`, `widgets/player_facts.dart`, `widgets/player_panel_sheet.dart`, `widgets/player_picker_sheet.dart`, `widgets/price_filter_chips.dart` (новый), `widgets/price_list_row.dart` (новый), ARB-локали, тесты.

Ключевые проверки:
- **Публичность новых экранов не новая дыра.** В репо уже есть паттерн: экраны, требующие аккаунт (`TransfersScreen`), оборачиваются `AccountGuard`; реально публичные справочные экраны (таблица, каталог) — нет. Оба новых экрана (`FixtureDifficultyScreen`, `PriceListScreen`) намеренно не обёрнуты `AccountGuard` — это совпадает с уже существующим публичным (без аутентификации) бэкенд-контрактом (`/fantasy/series/current/`, `/fantasy/players/` через `PlayerPriceListView`), а не новый пробел авторизации.
- **Единственный новый пользовательский ввод** — поле поиска в `price_list_screen.dart` (`_search`), уходит только в `price.player.name.toLowerCase().contains(query)`: чистое сравнение подстрок Dart над уже полностью загруженным списком в памяти. Не строится `RegExp` из ввода, нет SQL/template/shell/eval-синков, запрос НЕ уходит в сеть (`pricesProvider(_filter)` ключуется только структурным `PriceFilter`, не строкой поиска).
- Нет новой десериализации, WebView, динамического исполнения кода, файлового I/O с пользовательским путём.
- Нет нового логирования PII/поискового запроса.
- Изменения роутера — два новых `GoRoute` в существующей ветке `fantasy`, тот же относительный паттерн, что у `transfers`/`points`; логика редиректов/гейтов не менялась.
- Рефакторинг (`PriceListRow`, `ClubFilterChip`, `SortFilterChip`, `PlayerCalendarSection`/`CalendarRow`) — перенос приватных виджетов в публичные с параметризацией, без изменения доступа к данным или границ доверия.

**Вывод:** диф — ровно то, чем и заявлен: два read-only справочных экрана поверх уже публичного, уже загруженного контракта, плюс клиентский поиск подстрокой без новых сетевых вызовов и без обращения к чувствительным синкам.
