# pro-review — QFL-W12b, этап 1 (сетка FDR)

Область: диф этапа (uncommitted, база — merge-base 7bf22d5 с `main`).
Изменённые файлы: `app_router.dart`, `app_routes.dart`, `home_screen.dart`, `app_en/kk/ru.arb`, `test/support/fixtures.dart`.
Новые файлы: `fixture_grid.dart`, `fixture_difficulty_screen.dart`, `fixture_grid_test.dart`, `fixture_difficulty_screen_test.dart`.

Прочитаны целиком: все 4 новых файла + все 6 изменённых + переиспользуемые зависимости
(`round_opponents.dart`, `opponent_label.dart`, `fixture_difficulty_providers.dart`, `round_fixture.dart`/`.g.dart`,
`app_shell.dart`, `app_router_test.dart`, `home_screen_test.dart`, `fantasy_nav.dart`).

Независимо перепроверено (не со слов оркестратора):
- `flutter analyze` → No issues found (совпадает с заявленным).
- `flutter test test/features/fantasy/fixture_grid_test.dart test/features/fantasy/fixture_difficulty_screen_test.dart` → 11/11 passed.
- `flutter test` (весь мобильный пакет) → 695 passed, 1 skipped — совпадает с заявленным приростом (+11 к базлайну 684+1).
- Контракт не менялся: `RoundFixture.homeDifficulty/awayDifficulty`, `FantasyRoundShort`, провайдеры (`fixtureDifficultyProvider`, `fantasySeriesProvider`, `teamsProvider`, `leagueTimeProvider`) уже существовали до этого этапа — `gen-api` не требовался.
- Дедуп: `fixtureGridBands` — новая чистая функция, похожего разбиения по турам-полосам в кодовой базе нет (`player_calendar.dart.sublist` режет по глубине с конца, другая семантика). Фиксированная ширина колонки `84.0` в новом файле — тот же паттерн, что уже в `standings_table.dart:119` (`width: 28`), не хардкод токена темы, а структурная ширина таблицы — не нарушение §11.
- Радиус изменений: `home_screen.dart` — ссылка «Матчи» заменена на «Сложность соперника», `AppRoutes.matches`/`navMatches` не осиротели (используются в `app_shell.dart`, `matches_screen.dart`, `app_router_test.dart`); существующий `home_screen_test.dart` не ссылается на старую ссылку — регрессии в чужих тестах нет.
- `push` для новой записи дома согласован с соседями (`fantasyTransfers`, `fantasyPoints` тоже `push`), только `clubBattle` — `go` (другая вкладка-контекст, не задет этим дифом).

Замечаний не нашёл — 0 critical/major/minor/nit. Разобранные и отброшенные гипотезы (адверсариальная проверка):
- `didUpdateWidget`: `oldWidget.series.value.rounds != widget.series.value.rounds` — сравнение `List` по ссылке, а не глубокое. Не баг: в худшем случае лишний пересчёт полос при переприехавших идентичных данных (дешёвая чистая функция на ≤26 турах), user-visible следствий нет — отброшено.
- Дублирование `parseHexColor(...) ?? theme.colorScheme.surfaceContainerHighest` в `_Legend` и `_DifficultyBadge` (`opponent_label.dart`, не в этом дифе) — тот же паттерн уже жил в проекте до этапа, три строки, не тянет на Major.
- Незакоммиченный `.claude/tasks/QFL-W13/` — вне области, не трогал (инструкция).

## Вердикт: Approve

Что проверено: полный текст всех изменённых/новых файлов, независимый прогон `flutter analyze` и `flutter test` (весь пакет + точечно новые тесты), сверка с реестром роутов и i18n-ключами на дубли/сироты, радиус правки `home_screen.dart` на внешних потребителей `AppRoutes.matches`/`navMatches`, дедуп новой логики (`fixtureGridBands`) против существующих паттернов среза списков.
