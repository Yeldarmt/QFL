# Dead code — QFL-W11, финальная проверка перед PR

База сравнения: `git diff ae0c152..HEAD` (ветка `feature/QFL-W11-transfers-fantasy-home`, 9 коммитов, 101 файл, backend + mobile).
Файлов, удалённых целиком, диф не содержит (`git diff --diff-filter=D` пуст); одно чистое переименование — `mobile/lib/features/fantasy/widgets/round_summary.dart` → `round_total_card.dart` (R097).

## Итог

**0 удалить / 1 под вопросом** (минорная, не код).

## Найдено на удаление

Пусто. Смотрел прицельно на все шесть точек риска, названных в задаче, — везде рефакторинг убрал старый код вместе с последним call-site в том же диффе (репозиторий уже прибран). Разбивка по точкам:

| # | Точка риска | Что проверено | Результат |
|---|---|---|---|
| 1 | Замена игрока с «Моей команды» убрана целиком (этап 1) | `_replace`, `_affordable`, `TeamHeader.preview`, `_priceOf`, `_Fact`, `_ViewModeSwitch` в `fantasy_screen.dart`/`team_header.dart` | Все удалены вместе с последним вызовом; логика не потеряна, а перенесена — `_Fact`→`HeaderFact` (`widgets/header_fact.dart`), `_ViewModeSwitch`→`SquadViewSwitch` (`widgets/squad_view_switch.dart`), `_affordable`→`affordableProvider` (`squad_summary_providers.dart`), сохранены и используются на обоих экранах (my-team + transfers) |
| 2 | `RoundSummary` → `RoundTotalCard` (этап 2) | grep `RoundTotalCard`/`class RoundSummary extends StatelessWidget` по `mobile/lib`, `mobile/test` | Старое имя виджета нигде не осталось; совпадения `RoundSummary` — это DTO из `mobile/lib/api/models/round_summary.dart` (сгенерирован из OpenAPI, другая сущность, не задета переименованием) |
| 3 | «Моя команда» перестала быть корнем таба, дом на её месте, роут `/fantasy/points/:team` (этап 3) | `app_router.dart`, `app_routes.dart`, `protected_paths.dart` | Роуты перевязаны согласованно: `AppRoutes.fantasy` → `FantasyHomeScreen`, `.../team` → `FantasyScreen`, `.../points/:team` → `PointsScreen(team: ...)`; `protected_paths.dart` расширен на `summary`, старый паттерн `points` не потерян, а объединён в один regex |
| 4 | Навигация 8 наборов тестов сведена в `test/support/fantasy_nav.dart` (этап 3) | Список импортёров (8 файлов совпадает с описанием), локальные `_open*`-хелперы в каждом из них | Дублирующих копий не осталось: `my_team_test.dart._openFantasy` теперь однострочно делегирует в `openMyTeam`, остальные `_open*` — не копии навигации, а собственные обёртки файла (продолжают использоваться внутри своего файла) |
| 5 | `OpponentLabel` → `ConsumerWidget` (этап 4) | Диф виджета | Чисто аддитивно: `StatelessWidget`→`ConsumerWidget`, старый `build(BuildContext)` не оставлен рядом с новым `build(BuildContext, WidgetRef)` |
| 6 | `integration_test/support/home_flow.dart` добавлен (этап 5) | Импортёры (`fantasy_home_flow_test.dart`, `player_picker_flow_test.dart`) | Используется по назначению, не дублирует `test/support/fantasy_nav.dart` (тот — для `flutter test`, этот — для `flutter drive`, разные раннеры) |

Дополнительно проверено за пределами шести точек:
- `TransferPreview` (`data/transfer_preview.dart`) — убран из `TeamHeader`, но остался живым: используется в `transfer_diff.dart`, `squad_summary_providers.dart`, `transfer_confirm_sheet.dart`, `transfers_header.dart`, покрыт `transfer_preview_test.dart`.
- `priceCatalogProvider` — остался живым, используется в 6 местах (my_team_providers, squad_draft_providers, squad_summary_providers×3, transfers_screen, player_panel_sheet).
- `PlayerPanelActions` — конструктор без имени заменён на `.squad`/`.transfers`, все поля стали nullable с корректной проверкой на обеих сторонах вызова; недостижимого кода в `_Actions` нет (каждая кнопка под своим `if (... case final x?)`).
- `navFantasy` (ARB-ключ) — заголовок «Моей команды» переехал на `fantasyMyTeamTitle`, но `navFantasy` остался живым: подпись таба в `app_shell.dart`.
- ARB-ключи всех трёх локалей (kk/ru/en): состав ключей идентичен (456 = 456 = 456, сверено `json`, а не построчным grep — многострочные значения путают наивный подсчёт). Новые 27 ключей (`fantasyHome*`, `transfers*`, `fantasyOpponentDifficulty`, `fantasyPanelGoToTransfers`, `fantasySlotPriceSemantics`, `fantasyMyTeamTitle`) — у каждого нашёл хотя бы один живой call-site в `mobile/lib`.
- Контрактные поля бэкенда (`RoundFixtureSerializer.home_difficulty/away_difficulty`, `RoundSummarySerializer.*`, `FixtureDifficultyLevelSerializer.*`) — все читаются на клиенте: сгенерированные модели `fixture_difficulty_level.dart`, `round_fixture.dart`, `round_summary.dart` используются в `home_screen.dart`, `opponent_label.dart`, `fixture_difficulty_providers.dart`.
- Тест `test_seed_mock_loads_sixteen_clubs_and_three_rounds` переименован в `..._and_six_rounds` — не осиротевшая копия, тот же тест с обновлёнными числами (проверено `git diff`, старое имя нигде больше не встречается).
- Недостижимый код в изменённых функциях (return/throw, добавленный в середину) — не найден; проверены все изменённые функции в `fantasy_screen.dart`, `team_header.dart`, `player_panel_sheet.dart`, `opponent_label.dart`, `app_router.dart`, backend `serializers.py`/`views.py`.

## Под вопросом

1. **Сталый комментарий, не код.** ARB-ключ `fantasyTransferSummary` удалён этим диффом (заменён прямыми `fantasyTransfersMade`/`fantasyTransferCost` в `transfer_confirm_sheet.dart`/`transfers_header.dart`), но `@description` соседнего (не изменённого этим диффом) ключа `leagueCardSummary` во всех трёх ARB-файлах и в сгенерированном `app_l10n.dart` всё ещё упоминает `fantasyTransferSummary` как пример по аналогии — ссылка стала мёртвой. Не код и не ключ локали (это текст `description`, метаданные для переводчика, не участвует в рантайме и не ловится `arb_completeness_test.dart`), поэтому не включаю в «удалить». Правка — одна строка комментария, на усмотрение оркестратора/автора.

## Осознанно оставлено

- `RoundSummary` (DTO, `mobile/lib/api/models/round_summary.dart` + freezed/g.dart) — публичный сгенерированный API-клиент из OpenAPI, омоним переименованного виджета, живой и используется (`home_screen.dart`, `v1_client.dart`). Переименование виджета его не касается.
- `PriceRow`/`price_list_providers.dart`, `TransferPreview`, `priceCatalogProvider` — выглядели кандидатами на «осиротело вместе с `_replace`», но остались публичным API, потреблённым `transfers_screen.dart` и другими провайдерами, — трансфер переехал на свой экран, а не исчез.
- Восемь отдельных `_open*`/`_wrap` хелперов в тестовых файлах, оставшихся после вынесения общей навигации в `fantasy_nav.dart`, — не дубликаты общего хелпера, а частные обёртки конкретного теста (открытие панели, чипов, конкретного слота); дублирования логики между файлом и `fantasy_nav.dart` нет.
- `backend/apps/standings/difficulty.py`, `stand_calendar.py` — новые файлы этой задачи, потребители есть (`serializers.py`, management-команда `setup_fixture_difficulty`), не мёртвый код по определению (задача только добавила).

## Как проверено (методологически)
- `git diff ae0c152..HEAD --stat` / `--diff-filter=D` / `--diff-filter=R` — карта изменений, удалений файлов нет.
- `grep -rn` по `mobile/lib`, `mobile/test`, `mobile/integration_test` для каждого переименованного/удалённого символа, включая generated-код (`*.freezed.dart`, `*.g.dart`, `app_l10n_*.dart`) — barrel-эквивалентов (`export.dart`) тоже проверил на переэкспорт старых имён.
- ARB-ключи сверены программно (`python3 -c "import json..."`), а не построчным grep — построчный подсчёт кавычек соврал из-за многострочных ICU-шаблонов.
- Для каждого нового ARB-ключа — отдельный `grep -rl "\.<key>\b"` по `mobile/lib`/`mobile/test`, исключая сгенерированные `l10n/app_l10n*`.
- Backend: диф `serializers.py`/`views.py`/`standings/*` прочитан построчно — все новые сериализаторы/поля имеют DRF-view или клиентскую модель на другом конце.
