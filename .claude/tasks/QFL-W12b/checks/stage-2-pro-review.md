# pro-review — QFL-W12b, этап 2 («Прайс-лист своим экраном»)

База сравнения: `git diff ad852c7` (рабочее дерево против коммита предыдущего этапа этой же задачи, некоммичено). Режим `--stage`.

## Вердикт: Approve with comments

Severity: 🔴 critical: 0 · 🟠 major: 0 · 🟡 minor: 1 (исправлено на этом же прогоне) · ⚪ nit: 0

## Находка (minor, исправлена)

`mobile/lib/features/fantasy/price_list_screen.dart:274-280` — кнопка «Тазалау»/«Clear» листа фильтров сбрасывала не только position/club/maxPrice, но и молча откатывала `sort` к дефолту (`onChanged(const PriceFilter())`), хотя `sort` — отдельный контрол вне этого листа (чип сортировки в `_FilterBar`), а собственное описание ключа `fantasyPriceListFiltersClear` в ARB прямо говорит «сбросить позицию, клуб и потолок цены», без упоминания сортировки.

Сценарий: пользователь выбрал сортировку «по владению», затем открыл лист фильтров и нажал «Тазалау» только чтобы сбросить клуб — сортировка незаметно слетает на дефолтную «по цене ↓». Ни один из 8 тестов на момент проверки это не покрывал.

**Фикс:** `onChanged(PriceFilter(sort: filter.sort))` вместо `onChanged(const PriceFilter())` — применён; добавлен тест «Тазалау» сбрасывает позицию/клуб/цену, но не сортировку" в `price_list_screen_test.dart` (9-й тест файла).

## Проверено и отброшено (не находки)

1. Гонка `ref.read(seriesBudgetProvider)` в `initState` листа фильтров против ещё не загруженного бюджета серии — окно слишком узкое и не портит данные, только временно неверный потолок слайдера, самоисправляется при повторном открытии.
2. Опасение по поводу `playerCalendarProvider` на каждую строку списка — опровергнуто чтением `my_team_providers.dart:71`: синхронный `Provider.family`, считающий из уже загруженных данных, а не сетевой запрос на строку; `ListView.builder` и так ленивый.
3. Поиск по `price.player.name` без явного выбора `nameKk/nameEn` — не баг: по всему проекту (`player_panel_sheet.dart`, `transfer_confirm_sheet.dart`, `player_points_tile.dart`) `name` уже приходит локализованным `Accept-Language`; тот же паттерн, что и до этапа.
4. Отсутствие `resetPosition` в `PriceFilter.copyWith` — осознанное решение по договору класса (задаётся местом на поле, не пользователем), в коде явно объяснено, использован прямой конструктор вместо расширения общего контракта.

## Дедуп (rubric B, reuse_baseline)

Вынос `PriceListRow`/`ClubFilterChip`/`SortFilterChip`/`PlayerCalendarSection`+`CalendarRow` из приватных в публичные сделан чисто — идентичный код переехал без второй копии, оба места вызова (старое + новое) подтверждены. Отдельный dead-code-прогон (`dead-code-stage-2.md`) это уже подтвердил построчно.

## Дедуп между этапами (инвентарь этапа 1)

Сверено с добавлениями этапа 1 (`fixtureGridBandSize`/`fixtureGridBands` в `data/fixture_grid.dart`, `FixtureDifficultyScreen` + приватные виджеты в `fixture_difficulty_screen.dart`) — пересечений нет, ничего не задвоено.

## Конвенции

Бэкенд не тронут (по плану), контракт не менялся, i18n — все новые ключи присутствуют во всех трёх ARB (i18n-sweep проверил отдельно; там же отдельная находка по качеству казахского перевода одного ключа — не рубрика pro-review, не дублируется здесь). Роутинг — по паттерну соседних вложенных экранов фэнтези (`fixtures`/`transfers`/`points`). Тесты — 8 новых на момент проверки, покрывают заявленные критерии приёмки, кроме кнопки очистки фильтров (закрыто фиксом выше, тестов теперь 9).

## Что проверено

Полный диф `git diff ad852c7` (10 изменённых + 4 новых файла в `mobile/`), каждый файл целиком (не только хунки): `price_list_screen.dart`, `price_list_row.dart`, `price_filter_chips.dart`, диф `player_facts.dart`/`player_panel_sheet.dart`/`player_picker_sheet.dart`, роутинг (`app_router.dart`/`app_routes.dart`), оба входа (`home_screen.dart`/`transfers_screen.dart`), все три ARB, тестовый файл `price_list_screen_test.dart`, плюс смежные существующие файлы для контекста (`price_list_providers.dart`, `price_list_repository.dart`, `price_catalog.dart`, `my_team_providers.dart`). Известное отступление по клиентскому поиску (§11, зафиксировано в STAGES.md) учтено как согласованное решение, не как находка.
