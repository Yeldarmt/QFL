# pro-review — QFL-W3, этап 6 («Клуб, состав, карточка игрока»)

Режим: `--stage`. База сравнения: `git diff HEAD` + untracked (HEAD = `119d153`, этап ещё
не закоммичен). main_branch = `main`.

## Проверено фактическим прогоном (не только чтением)

- `docker compose exec web sh -c "ruff check . && ruff format --check ."` — ruff check: 0;
  **ruff format --check: 1 файл требует форматирования** (см. находку ниже).
- `docker compose exec web mypy .` — 0 ошибок (99 файлов).
- `docker compose exec web pytest` — **230 passed** (совпадает с журналом).
- `docker compose exec web python manage.py spectacular --format openapi` сверен с
  `docs/openapi.yaml` — **diff пуст**, схема не разошлась с кодом.
- `cd mobile && flutter analyze` — **4 info-уровня** в файлах этого этапа (см. находку).
- `cd mobile && flutter test` — **146 passed** (совпадает с журналом).
- `dart run build_runner build` в mobile — 0 конфликтующих выходов, сгенерированный
  Dart-клиент (`player.dart`, `player_with_season_stats.dart`, `team.dart`) уже совпадает
  с закоммиченной схемой — `make gen-api` реально выполнен, контракт не разошёлся.
- Прочитаны целиком: `backend/apps/catalog/{serializers.py,countries.py}`,
  `backend/apps/providers/mock.py`, `backend/apps/models_base.py`,
  `backend/tests/test_api_reference.py` (новые тесты),
  `mobile/lib/features/catalog/**` (repository, providers, team/player screens, widgets),
  `mobile/lib/features/standings/standings_screen.dart`,
  `mobile/test/features/catalog/**`, `mobile/test/support/fixtures.dart`, ARB-файлы.
- Дедуп сверен с `reuse_baseline` (`MatchesRepository`/`StandingsRepository`,
  `CacheFirstLoad`, `ResponseCache`, `DataAgeBanner`): `CatalogRepository` и провайдеры
  повторяют тот же паттерн один в один, дублей нет; `DataAgeBanner` корректно поднят в
  `core/widgets/` при появлении третьего потребителя.
- Приватные field-formal параметры конструкторов (`this._api`, `this._cache`), вызываемые
  извне как `api:`/`cache:`, — адверсариально перепроверено отдельным dart-снипетом:
  это валидный языковой механизм (публичное имя = имя поля без `_`), не баг.

## Находки

🔴 Critical: 0
🟠 Major: 2
🟡 Minor: 1
⚪ Nit: 0

[🟠 major] backend/tests/test_api_reference.py:377-379 — нарушение обязательного лишенности lint-бейзлайна
  Проблема: `ruff format --check .` (команда `lint` из `pipeline.config.md`, бейзлайн 0) падает
  на этом файле — вызов `seeded_api.get(...)` разбит на три строки, хотя форматтер сворачивает
  его в одну (умещается в лимит). Журнал этапа заявляет «ruff 0», это фактически не так.
  Фикс: `ruff format tests/test_api_reference.py` (собьёт до
  `response = seeded_api.get(f"/api/v1/players/{player.pk}/", headers={"accept-language": "kk"})`)
  и перепрогнать `make lint`.

[🟠 major] flutter analyze — 4 info-уровня в файлах этапа, конвенция «flutter analyze чисто» нарушена
  Проблема: `cd mobile && flutter analyze` даёт не 0, а 4 находки, все — в коде этого этапа:
  - `test/features/catalog/player_screen_test.dart:62:51,62:63` — `avoid_redundant_argument_values`
    (`fixtures.seasonStats(goals: 7, assists: 3)` дублирует дефолты самой фикстуры).
  - `test/features/standings/standings_screen_test.dart:72:81` — `lines_longer_than_80_chars`
    (добавленная в этом этапе строка `_teamPath: fixtures.fullTeam(4, 'Қайрат', city: 'Алматы', foundedYear: 1954),`).
  - `test/support/fixtures.dart:200:7` — `use_null_aware_elements`
    (`if (seasonStats != null) 'season_stats': seasonStats` вместо `?'season_stats': seasonStats`).
  CLAUDE.md требует `flutter analyze` чисто без исключений; журнал этапа заявляет «analyze 0» —
  расходится с фактическим прогоном.
  Фикс: убрать `goals`/`assists` из вызова в player_screen_test.dart (совпадают с дефолтом),
  перенести аргумент `foundedYear` на новую строку в standings_screen_test.dart, заменить `if`
  на `?` в fixtures.dart; перепрогнать `flutter analyze`.

[🟡 minor] backend/apps/providers/mock.py:71-91 — фикс контракта провайдера без регрессионного теста
  Проблема: `get_match_details`/`get_team` раньше роняли задачу `KeyError`, что ломало
  `make backfill` на моке целиком (это реальный баг, найденный и исправленный в этом этапе,
  см. журнал STAGES.md). Исправление на `ProviderPageMissingError` — правильное, но нигде в
  `backend/tests/` нет теста, что `MockProvider.get_match_details`/`get_team` с неизвестным
  `external_id` бросает именно `ProviderPageMissingError`, а не `KeyError`, — регрессия того
  же класса пройдёт незамеченной при следующей правке `mock.py`.
  Фикс: короткий тест в `backend/tests/test_providers.py` (или рядом), вызывающий
  `MockProvider().get_match_details("нет-такого")` / `.get_team("нет-такого")` и проверяющий
  `pytest.raises(ProviderPageMissingError)`.

## Что не является находкой (адверсариально отклонено)

- Nullable `Team.stadium` в сериализаторе: модель Django уже была `null=True` — миграция не
  нужна, схема (`docs/openapi.yaml`) и Dart-клиент (`Stadium? stadium`) синхронно обновлены
  и подтверждены прогоном `manage.py spectacular` + `build_runner build`.
- `CatalogRepository(api: ..., cache: ...)` при полях `_api`/`_cache`: проверено
  экспериментально — валидный Dart (публичное имя параметра = имя поля без ведущего `_`),
  а не расхождение сигнатур.
- Пустые блоки стадиона/цветов клуба в `TeamHeader` не реализованы вовсе (не «скрыты
  условно», а не построены): это документированное решение пользователя на kickoff
  (`STAGES.md`, «карточка клуба показывает только то, что есть в данных»), а не пропуск
  этапа — критерию «нет стадиона/цветов → блоки не рисуются» это удовлетворяет.
- `season_stats` пуст у игрока без матчей — проверено по факту в
  `backend/apps/ingest/aggregation.py:151-183`: `PlayerTotals` создаётся только для
  игроков с интервалом на поле или событием, значит запись `PlayerSeasonStats` для сезона
  не создаётся вовсе — `_SeasonStats.seasons.isEmpty` в `player_screen.dart` корректно ловит
  этот случай и рисует `playerNoStatsTitle`, а не нули.

## Вердикт

**Approve with comments.**

Функционально этап реализован полно и аккуратно: все девять критериев приёмки покрыты
собственными виджет-тестами (146/146 и 230/230 зелёные, живьём прогнано), OpenAPI и
Dart-клиент не разошлись с кодом, находки предыдущих итераций (nullable stadium,
`ProviderPageMissingError`, реальные данные вместо мок-заглушек) обоснованы и исправлены
по делу. Главный риск — два расхождения между тем, что заявляет журнал STAGES.md («ruff 0»,
«analyze 0»), и фактическим состоянием дерева: чинится за несколько минут, но перед
коммитом этапа `make lint` и `flutter analyze` нужно прогнать заново и обновить журнал.
