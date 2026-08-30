# QFL-W3 — финальный pro-review всей ветки

База: `874c8c3` (точка ветвления от `main`) → HEAD `6d2dc9f`, ветка
`feature/QFL-W3-flutter-skeleton`. 281 файл / ~33.9k строк. Рабочее дерево чистое,
committed HEAD == проверяемое состояние.

## Прогон на HEAD (не на рабочем дереве — они совпадают)
- `flutter analyze` (mobile): 0 замечаний.
- `flutter test` (mobile): 175 passed, 1 skipped (`live/backend_smoke_test.dart`, требует
  живой бэкенд — штатно пропущен без `--run-skipped -t live`).
- `ruff check . && ruff format --check .` (backend): чисто, 99 файлов отформатированы.
- `mypy .` (backend, strict): 0 ошибок, 99 файлов.
- `pytest` (backend): 232 passed.
- Симлинк/манифест: `mobile/pubspec.yaml` — обычные версии из pub.dev, локальных
  path/git-зависимостей нет; `node_modules`-класса риска в этом контексте нет.

Каждый изменённый файл в `mobile/lib/{core,features}`, `mobile/test`, `mobile/tool`,
`backend/apps`, `backend/tests`, `mobile/pubspec.yaml`, `.github/workflows` прочитан
целиком (по стадиям это уже делали пять чекеров, здесь — сверка на стыках между этапами).

## Дедуп-проход по всей задаче (отдельная явная цель этого ревью)

Проверено между `features/matches`, `features/standings`, `features/catalog`,
`core/widgets`:

| Категория | Результат |
|---|---|
| Состояния loading/error/empty | Один источник: `StatusView` + `LoadFailureView` + `ScrollableStatus` из `core/widgets/`, используются во всех четырёх экранах одинаково. Дублей нет. |
| Плашка возраста данных / `Cached` (модель) | `DataAgeBanner` и класс `Cached<T>` — по одному экземпляру, используются везде. |
| Строки состава по амплуа | `groupByPosition` вынесен в `core/football/positions.dart` и используется и `SquadList` (клуб), и `lineupFor` (матч) — общий код, не скопирован. |
| Разбор enum-кодов | Централизовано в `core/l10n/enum_labels.dart` (статус матча, амплуа, тип события, тип поля, вид турнира) — единственное место со `switch` на ARB-ключи. |
| Монограммы/логотипы | `ClubMonogram` (core/widgets) + `ClubLogo` (catalog) — используются `match_card`, `match_header`, `standings_table`, `team_screen`. Дублей нет. |
| Форматирование времени/чисел | `LeagueTime.formatTime/formatDayAndTime` — единственное место с `DateFormat`; единственный `NumberFormat` в `match_facts.dart` (посещаемость) не дублирует ничего. |
| Работа с кешем (репозитории) | См. находку 🟠 ниже — три репозитория заново реализуют одинаковый «записать в кеш + обернуть в `Cached(..., isStale: false)`» блок вместо общего метода `ResponseCache`. |

Итог дедупа: почти всё уже вынесено (видно по журналу STAGES.md — общие виджеты и
миксины сознательно выносились по ходу этапов 5–7). Единственный оставшийся
почти-дубль — в репозиториях, ниже.

## Находки

🟠 **Major** — `mobile/lib/features/matches/data/matches_repository.dart:104-108`,
`mobile/lib/features/catalog/data/catalog_repository.dart:75-89`,
`mobile/lib/features/standings/data/standings_repository.dart:35-42` — три репозитория
заново пишут один и тот же блок «взять `_now()`, записать JSON в `ResponseCache`, вернуть
`Cached(value, fetchedAt, isStale: false)»: `MatchesRepository._store`,
`CatalogRepository._store`/`_storeOne` и инлайн-код в `StandingsRepository.fetchStandings`
делают буквально то же самое тремя разными сигнатурами.
  Проблема: та же категория дублирования, которую задача явно просила проверить
  («работа с кешем и `Cached`») и которую же команда явно выносила у других находок
  этой недели (`CacheFirstLoad`, `DataAgeBanner`, `FactRow` — все по записи в STAGES.md
  выносились именно потому, что вторая копия расходилась с первой). Здесь копий уже три,
  и следующий репозиторий (не в этом PR, но по прецеденту недели — на фэнтези-неделе)
  добавит четвёртую вручную; расхождение здесь тихое — например, если один из трёх
  забудет `isStale: false` при рефакторинге, плашка возраста данных станет показываться
  для только что загруженных данных на одном экране и не показываться на других.
  Фикс: добавить в `ResponseCache` (core/cache/response_cache.dart) метод вида
  `Future<Cached<T>> writeAndWrap<T>(String key, Object? json, T value, {DateTime Function()? now})`,
  который делает `write` + собирает `Cached`, и переиспользовать его в трёх репозиториях
  вместо трёх приватных `_store`/`_storeOne`/инлайна.

## Что не проверялось этим ревью (закрыто предыдущими чекерами по стадиям, не входит
в дедуп-фокус финального прогона)
- Пиксель-перфект/DevTools-рантайм — `design_source: none`, каждый экранный этап уже
  прошёл `devtools-verify` (протоколы `checks/stage-{4..7}-devtools-verify.md`).
- i18n-полнота ARB и хардкод строк — `i18n-sweep` пройден по каждому этапу и по всей
  ветке на этапе 8 (1 находка, починена — `leagueSeasonSummary`).
- Мёртвый код — `dead-code` по каждому этапу, 0 находок с этапа 4.
- Зависимости/ассеты — `deps-audit` по каждому этапу, добавившему пакет (2, 4, 7),
  обоснования в `pubspec.yaml` соответствуют факту использования.
- DoD на симуляторе/эмуляторе — отчёт `checks/stage-8-dod-report.md`, оба сценария
  без падений, офлайн с плашкой, девять глифов на обеих платформах.

## Вердикт

**Approve with comments.**

Ветка в отличном состоянии: HEAD компилируется и проходит все прогоны (analyze/test на
мобиле, ruff/mypy/pytest на бэкенде) без единой ошибки, контракт и Dart-клиент
синхронизированы, CI (`mobile.yml`) сверяет перегенерацию. По каждому из явно
запрошенных категорий дедупа (loading/error/empty, состав по амплуа, enum-коды,
монограммы/логотипы, время/числа) команда уже вынесла общий код по ходу этапов —
это видно и по коду, и по журналу решений. Единственная оставшаяся находка (Major) —
тройной почти-дубль сборки `Cached` в трёх репозиториях данных; исправление
локальное, безрисковое и укладывается в 15–20 минут, блокировать PR им нецелесообразно,
но исправить до мержа стоит, раз уж прецедент с той же категорией дублирования уже
случался на этой неделе трижды и каждый раз чинился.

Что проверено: полный `git diff 874c8c3...6d2dc9f` по `mobile/lib/{core,features}`
(без `api/`, `*.g.dart`, `*.freezed.dart`, `l10n/app_l10n*.dart`), `mobile/test/**`,
`mobile/tool/normalize_openapi.dart`, `backend/apps/{catalog,matches,standings,providers}`
(изменённые файлы), `backend/tests/{test_api_contract,test_api_reference,test_dev_access,test_providers}.py`,
`mobile/pubspec.yaml`, `.github/workflows/mobile.yml` — каждый файл целиком; прогон
analyze/test/ruff/mypy/pytest на закоммиченном HEAD; отдельный дедуп-проход между
четырьмя фичами и `core/widgets`; проверка радиуса изменённых бэкенд-сериализаторов
(`PlayerSerializer`, `StadiumSerializer` и др.) — все импортёры внутри диффа задачи,
внешних потребителей вне скоупа нет.
