# QFL-W6, этап 7 — точечный pro-review правок fix-loop

Область: только 7 пунктов из промпта (ds-parity, dead-code, 2 минора). Полный диф этапа не пересматривался — он уже получил Approve отдельным прогоном.

## Проверено

1. `mobile/lib/core/widgets/place_change.dart` (новый) + оба потребителя.
   - `features/standings/widgets/standings_table.dart`: `_PositionChange` по-прежнему сам резервирует ширину — `SizedBox(width: AppSpacing.sm)` при `null`/`0`, `SizedBox(width: AppSpacing.md, child: PlaceChange(...))` иначе. `PlaceChange` внутри тайтового `SizedBox` всегда занимает заданную ширину независимо от своего `SizedBox.shrink()` при пустом состоянии — колонка не резервируется самим `PlaceChange`, но это и не требуется: резервирует внешний `SizedBox`, как и раньше в `_PositionChange`. Регрессии нет.
   - `features/leagues/widgets/league_standings_table.dart`: `PlaceChange` живёт внутри `SizedBox(width: _placeWidth)` вместе с номером места — ширина ячейки места фиксирована независимо от наличия стрелки, разъезда нет.
   - Прогнаны `flutter test test/features/standings/standings_screen_test.dart test/features/leagues` — всё зелёное, включая новый тест на знак направления.
2. `mobile/lib/core/l10n/error_labels.dart::formFieldError` — порядок (поле → доменный код → общая подпись) не изменился. Сверены все четыре формы:
   - `team_creation_form.dart` (этап 4a) — было: `fieldMessage('name')` → `ApiDomainError.label` → фолбэк; стало: та же последовательность через `formFieldError`, плюс проверка пустого имени до вызова (как и раньше). Идентично по поведению.
   - `league_creation_sheet.dart`, `join_league_screen.dart` — тот же порядок, поле пустой формы проверяется до `formFieldError`.
   - `favorite_club_selector.dart` — использует `apiErrorLabel` (не `formFieldError`), что верно: это снекбар без поля ввода, а не форма.
   - `flutter analyze` — 0 замечаний; `flutter test test/features/fantasy test/features/leagues test/features/profile` — всё зелёное.
3. `app_spacing.dart`: `AppSizes.clubLogoRow` (32.0) и `AppSizes.placeChangeIcon` (16.0) — оба используются по назначению в `league_card.dart`, `favorite_club_selector.dart` (дважды) и `place_change.dart`, хардкода не осталось.
4. `app_routes.dart`: удалённые `leaguePattern`/`leagueTeamPointsPattern` — `grep` по всему `mobile/` не находит ни одной ссылки. `app_router.dart` строит вложенные роуты через `leaguesJoin`/`league()`/`leagueTeamPoints()` (билдеры без паттерна — по комментарию by design, так как это вложенные относительные пути `go_router`), все потребители (`leagues_screen.dart`, `league_screen.dart`, `join_league_screen.dart`) используют новые методы корректно. Регрессии в навигации нет.
5. Переименование ARB `leaguePlaceUp/Down` → `placeChangeUp/Down` в kk/ru/en — старых ключей не осталось (`grep` пуст), описания (`@placeChangeUp/Down`) обновлены и явно говорят про обе таблицы (§2.2 и §4.4). `arb_completeness_test.dart` зелёный.
6. `backend/tests/test_fantasy_leagues_api.py::test_locked_round_counts_no_more_than_an_open_one` — проверили вместе с сопутствующей правкой `backend/apps/fantasy/leagues.py` (`PLAYED_STATUSES`, фильтрация по `status__in` в `_last_scored_round`/`_previous_scored_round`): `FantasyRound.Status` содержит `UPCOMING/LOCKED/LIVE/PROVISIONAL/FINAL`, `PLAYED_STATUSES` корректно исключает `UPCOMING` и `LOCKED` — заморозка состава без начала матчей больше не считается «сыгранным туром». `ruff check` + `mypy` по файлу — чисто; `pytest tests/test_fantasy_leagues_api.py` — 21/21 зелёных, включая оба новых теста (`test_open_round_is_not_the_round_the_table_counts_points_for` и `test_locked_round_counts_no_more_than_an_open_one`).
7. `mobile/test/features/standings/standings_screen_test.dart` — новый тест `изменение места читается не только цветом` проверяет иконку `Icons.arrow_drop_up` и её `Semantics.label`, а также отсутствие `Icons.arrow_drop_down` во всём дереве экрана; убедился, что во всём приложении на этом экране нет других источников `arrow_drop_down` (нет `DropdownButton`/`PopupMenuButton`), так что негативная проверка не даёт ложноположительного прохождения. Фикстура второй строки (`positionChange: 2`) согласована с ожиданиями теста. Тест зелёный.

## Находки

Нет. Все семь пунктов адверсариально перепроверены на реальном коде и рантайм-прогонах (`flutter analyze`, `flutter test` по затронутым директориям, `ruff`/`mypy`/`pytest` по бэкенду) — сценариев дефекта построить не удалось.

## Вердикт

**Approve.**

Что проверено: все 7 пунктов промпта (place_change.dart и оба потребителя на регрессию ширины колонки; formFieldError и все 4 формы на неизменность порядка разбора отказа; новые токены AppSizes и их применение; удалённые route-константы и целостность роутера/навигации; переименование ARB-ключей в трёх локалях и актуальность описаний; новый backend-тест вместе с реализацией `PLAYED_STATUSES`; новый flutter-тест на знак изменения места и его фикстура) — статикой (grep, чтение файлов целиком) и динамикой (`flutter analyze`, целевые `flutter test`, `ruff`/`mypy`/`pytest` по бэкенду). Полный диф этапа не пересматривался.
