# Feature map: фэнтези во Flutter (QFL-W6)
Дата: 2026-09-01  Репо: QPL, контексты `mobile/` (основной), `backend/` + `docs/openapi.yaml` (контракт)
База: `main` = `8d121af` (неделя 5 влита, PR #5). Ветка `feature/QFL-W6-fantasy-flutter`, один коммит `ba0d0d4` — правка `pipeline.config.md`, кода не трогает.

## Как работает сейчас

**Фэнтези на клиенте не существует ни в каком виде — но всё, во что оно должно встроиться, готово и обкатано.** Табы «Фэнтези» и «Лиги» стоят в нижней навигации первым и четвёртым (`app_shell.dart:34-54`), роуты `/fantasy` и `/leagues` настоящие и адресуемые (`app_routes.dart:7,16`), а за ними — `ComingSoonView` (`fantasy_screen.dart:13`, `leagues_screen.dart:13`). Обе заглушки написаны на неделе 3 одним коммитом `232b40b` и с тех пор не менялись; reverts в истории репозитория нет вообще.

**Справочная часть недели 3 задаёт полный образец, по которому собирается любой экран данных**: репозиторий (сеть + кеш) → `AsyncNotifier` с примесью `CacheFirstLoad` → экран, разбирающий `AsyncData/AsyncError/_` через `switch`. Три фичи (`matches`, `standings`, `catalog`) следуют ему буква в букву, расхождений между ними нет. Отклоняться от него на неделе 6 нельзя — это и есть «не заводить вторую манеру писать экраны».

**Сгенерированный Dart-клиент уже покрывает ВСЮ фэнтези-API и весь вход в аккаунт.** `make gen-api` до старта недели не нужен: `docs/openapi.yaml` и `mobile/lib/api/` менялись одними и теми же коммитами недели 5 (`a1258b6`, `703e802`, `b6f383d`), 26 путей схемы = 26 путей клиента, модели `MyTeam`, `Squad`, `SquadWrite`, `TransferOutcome`, `PlayerPrice`, `RoundPoints`, `PointsEntry`, `League`, `LeagueStanding`, `TokenPair`, `PhoneCodeVerify`, `AppleSignIn` лежат в `lib/api/models/`. Перегенерация понадобится, только если неделя 6 попросит бэкенд о новом поле.

**Чего нет совсем и что придётся строить с нуля: аутентификация на клиенте.** `createApiClient` вешает на Dio ровно один интерсептор — языковой (`api_client.dart:34-41`). Ни хранилища токенов, ни `Authorization`-заголовка, ни обновления по `refresh`, ни экрана входа, ни понятия «текущий пользователь» в приложении не существует. При этом почти вся фэнтези-API требует аутентификации (`apps/fantasy/views.py:206,249,281,326,372,399,421`), кроме витрины серии и прайс-листа (`:116,152`). Это первый по порядку блокер недели: без него не открывается ни один экран, кроме выбора игроков.

## Точки входа

| Что | Роут | Файл сейчас | Состояние |
|---|---|---|---|
| Фэнтези (таб 1) | `/fantasy` | `lib/features/fantasy/fantasy_screen.dart` | заглушка `ComingSoonView`, 15 строк |
| Лиги (таб 4) | `/leagues` | `lib/features/leagues/leagues_screen.dart` | заглушка `ComingSoonView`, 15 строк |
| Профиль (таб 5) | `/profile` | `lib/features/profile/profile_screen.dart` | только выбор языка; комментарий `:14` — переключатель поставлен сюда, «чтобы на неделе 6 ему не пришлось переезжать» |
| Онбординг | нет роута | `lib/features/onboarding/language_prompt.dart` | НЕ экран: модальный лист поверх приложения, вешается в `AppShell` (`app_shell.dart:25`), показывается один раз |
| Матчи / Таблица / Клуб / Игрок / Матч | `/matches`, `/standings`, `/teams/:id`, `/players/:id`, `/matches/:id` | `features/{matches,standings,catalog}/` | готовы, эталон |

Стартовый экран приложения — `/matches`, а не `/fantasy` (`app_router.dart:26`), и в комментарии там прямо написано: так сделано, «пока в фэнтези заглушка». **Неделю 6 нужно закончить возвратом `initialLocation` на `AppRoutes.fantasy`** — иначе ядро продукта останется вторым экраном.

Экраны вне табов (`/teams/:id`, `/players/:id`, `/matches/:id`) объявлены на верхнем уровне роутера (`app_router.dart:54-77`) — по комментарию `app_routes.dart:26-28` именно затем, чтобы их открывали и из таблицы, и диплинком. Новые экраны фэнтези (выбор игроков, расшифровка очков, таблица лиги) ложатся туда же.

## Архитектура данных

### Образец, которому обязаны следовать экраны недели 6

Разложен на четыре слоя, все уже написаны:

1. **Репозиторий** — `features/<f>/data/<f>_repository.dart`. Конструктор принимает `api`, `cache`, `languageCode`; язык входит в ключ кеша (`standings_repository.dart:46`), потому что бэкенд локализует ответы по `Accept-Language`. Вызов API оборачивается в `callApi(() => _api.v1.…)` (`api_call.dart:13`), ответ кладётся через `_cache.writeAndWrap(...)` (`response_cache.dart:57`).
2. **Провайдер** — `features/<f>/<f>_providers.dart`. `AsyncNotifierProvider<…, Cached<T>>` с `retry: noAutomaticRetry` (`retry_policy.dart:21-27` объясняет, почему автоповтор Riverpod здесь запрещён), класс с примесью `CacheFirstLoad<T>` и тремя методами: `build` → `loadCacheFirst()`, `readCache`, `fetch`. Для параметризованных — `AsyncNotifierProvider.family` с `// ignore: specify_nonobvious_property_types` (`catalog_providers.dart:49`).
3. **Экран** — `switch (asyncValue) { AsyncData(:final value) => …, AsyncError(:final error) => LoadFailureView(error:, onRetry: () => ref.invalidate(…)), _ => CircularProgressIndicator() }` (`standings_screen.dart:79-104`).
4. **Состояние данных на экране** — `if (value.isStale) DataAgeBanner(fetchedAt: value.fetchedAt)`, `RefreshIndicator(onRefresh: ref.read(p.notifier).refresh)`, пустой список → `ScrollableStatus(child: StatusView(...))` (`standings_screen.dart:137-157`).

`CacheFirstLoad` (`cache_first_load.dart:12`) сам держит правило §3.4: кеш есть → рисуем его и догоняем сеть в фоне; сеть упала → данные остаются, но помечаются `isStale`, а не сменяются экраном ошибки.

### Кеш

Drift, одна таблица `CachedResponses` (`cache_database.dart:13-25`): ключ, тело ответа целиком как JSON, `fetchedAt`. Разложения по колонкам нет намеренно (`:8-12`) — модели генерируются из схемы, вторая схема расходилась бы с контрактом. `schemaVersion: 1`, при апгрейде таблицы сносятся и создаются заново (`:41-52`).

**Для фэнтези кеш применим не везде.** Прайс-лист серии и расшифровка финализированного тура кешируются нормально. Состав в открытом туре, бюджет и `free_transfers` — состояние, которое пользователь сам меняет; показывать его из кеша с плашкой «данные от HH:MM» бессмысленно, а `writeAndWrap` после `PUT` перезапишет ключ чужим ответом. **Это решение для kickoff первого этапа, а не для реализации по инерции.**

### Транспорт и ошибки

`Dio` собирается в `createDio` (`api_client.dart:21`): `baseUrl` из `--dart-define QFL_API_BASE_URL` (`app_config.dart:12`, дефолт `http://localhost:8000`), таймауты 10 с, `Accept: application/json`, один интерсептор — `LanguageInterceptor`.

`ApiException` — sealed-иерархия из шести вариантов (`api_exception.dart`): `ApiUnavailable`, `ApiTimeout`, `ApiNotFound`, `ApiBadStatus(statusCode)`, `ApiCancelled`, `ApiUnexpected`. **Тело ответа она не разбирает.** Бэкенд на любой отказ отдаёт `{code, detail, fields}` (`config/exceptions.py:73-92`), и фэнтези бросает тринадцать доменных кодов:

```
budget_exceeded  chip_spent  club_limit  league_not_found  player_not_in_series
round_not_found  series_not_started  squad_bench  squad_duplicate  squad_hidden
squad_scheme  squad_size  team_not_found
```

Сейчас все они схлопываются в `ApiBadStatus(statusCode: 400)`, и `LoadFailureView` покажет общее «не удалось загрузить». Для справочной части этого хватало — там 400 не бывает. **Для недели 6 не хватает принципиально:** DoD требует, чтобы невалидный состав отклонялся «с понятной ошибкой», а §11 запрещает считать клиент источником истины по валидации — значит именно серверный код должен превращаться в подпись. Нужен седьмой вариант (`ApiDomainError(code, detail)`) и разбор `error.response?.data` в `ApiException.fromDio`.

### Настройки

`SettingsStore` (`settings_store.dart`) — обёртка над `SharedPreferences` с двумя ключами: `settings.language`, `settings.language_prompt_seen`. Открывается асинхронно в `main.dart:11` и подставляется через `overrideWithValue`, поэтому экраны читают настройки синхронно.

**Токены сюда класть нельзя** — `SharedPreferences` не шифруются. Отдельного безопасного хранилища в проекте нет, зависимости под него тоже (`flutter_secure_storage` в `pubspec.yaml` отсутствует). Это вопрос на kickoff этапа регистрации, и он же — единственная новая зависимость, которую неделя 6 скорее всего оправданно потребует (§11: «не добавлять зависимость, если задача решается 20 строками» — здесь не решается).

### Время и обратный отсчёт

`LeagueTime` (`league_time.dart`) переводит момент в часовой пояс лиги из `/config/.timezone` и форматирует через `DateFormat` с явной локалью. Готово к дедлайну тура: `FantasyRoundShort.deadlineAt` — `DateTime`.

Тикающего каждую секунду виджета в проекте нет. Ближайший образец — `LiveRefreshTicker` (`live_polling.dart:21-53`): `Timer.periodic` + `AppLifecycleListener`, тикает только на переднем плане и обязательно тикает сразу после возврата из фона. Обратный отсчёт до дедлайна должен вести себя так же (свёрнутое приложение таймеров не крутит), и `LiveRefreshTicker` для этого почти подходит — отличается только интервалом.

### Config

`/config/` (`config.dart`) отдаёт `minAppVersion`, `clubLogosEnabled`, `languages`, `defaultLanguage`, `timezone`, `tournament`, `currentSeason`, `currentRound`, `roundsTotal`, `standingZones`. **Ничего фэнтезийного и никакого базового адреса для диплинков в нём нет** — если ссылка-приглашение должна строиться из домена, домен придётся либо зашить, либо добавить в `/config/` (правка бэкенда → перегенерация клиента в том же PR).

## Контракт: что доступно клиенту прямо сейчас

Все методы — `lib/api/clients/v1_client.dart`. Аутентификация нужна всюду, кроме помеченных «публичный».

| Экран недели 6 | Метод клиента | Возвращает | Заметки |
|---|---|---|---|
| Регистрация | `v1AuthPhoneRequestCodeCreate(PhoneCodeRequest)` | `void` | троттлинг `sms_code: 5/hour` на бэкенде |
| Регистрация | `v1AuthPhoneVerifyCreate(PhoneCodeVerify)` | `TokenPair{access, refresh}` | аккаунт заводится или находится |
| Регистрация | `v1AuthAppleCreate(AppleSignIn{identityToken})` | `TokenPair` | **см. зону риска 2** |
| — | `v1AuthRefreshCreate(TokenRefreshRequest)` | `TokenPair` | под интерсептор обновления |
| Профиль | `v1MeRetrieve()` / `v1MePartialUpdate(PatchedMe)` | `Me{id, phone, email, displayName, favoriteTeam, language}` | любимый клуб → клубная лига |
| Моя команда | `v1FantasySeriesCurrentRetrieve()` | `FantasySeries{budget, startRound, endRound, wildcardAvailable, currentRound}` | **публичный** |
| Моя команда | `v1FantasyMyTeamRetrieve()` | `MyTeam` | 404, пока команда не создана |
| Моя команда | `v1FantasyMyTeamCreate(TeamName)` | `MyTeam` | заведение команды — отдельный шаг |
| Моя команда | `v1FantasyMyTeamPartialUpdate(PatchedTeamName)` | `MyTeam` | переименование |
| Состав | `v1FantasyMyTeamSquadUpdate(SquadWrite)` | `SquadUpdated{transfers, budgetLeft}` | `PUT`, идемпотентен |
| Фишки | `v1FantasyMyTeamChipCreate(Chip)` / `…ChipDestroy()` | `MyTeam` | снятие — отдельный `DELETE`, не `chip: null` |
| Выбор игроков | `v1FantasyPlayersList(maxPrice, position, sort, team)` | `List<PlayerPrice>` | **публичный**, без пагинации; `sort` = `price` / `-price` / `name` |
| Очки | `v1FantasyRoundsPointsRetrieve(round, team?)` | `RoundPoints` | `round` — номер тура в серии, не id строки; чужая команда только после дедлайна |
| Лиги | `v1FantasyLeaguesList()` / `…Create(LeagueCreate)` | `List<League>` / `League` | без пагинации намеренно |
| Лиги | `v1FantasyLeaguesJoinCreate(LeagueJoin{code})` | `League` | вступление по коду |
| Лиги | `v1FantasyLeaguesStandingsList(league, limit, offset)` | `PaginatedLeagueStandingList` | limit/offset, НЕ курсор — в отличие от матчей |

Ключевые формы данных:

- `MyTeam{id, name, series, budgetLeft, chipsUsed: Map<String,int>, round: FantasyRoundShort?, squad: Squad?, freeTransfers: int?, chip: ChipEnum?}` — `round`, `squad`, `freeTransfers` **nullable**: открытого тура может не быть.
- `Squad{rows: List<SquadPlayer>, isInherited}` — `isInherited` означает «состав показан из прошлого тура, этот унаследует его, если не править». Экран обязан это показать.
- `SquadPlayer{player: PlayerShort, isStarter, benchOrder?, isCaptain?, isViceCaptain?}` — порядок скамейки для автозамен.
- `SquadWrite{starters: List<int>, bench: List<int>, captain: int, viceCaptain: int}` — тело `PUT`, состав заменяется целиком.
- `TransferOutcome{transfers, cost, freeLeft}` — сколько трансферов, во сколько очков обошлись, сколько бесплатных осталось. Приходит в ответе на сохранение, то есть цену трансфера пользователь узнаёт **после** нажатия «сохранить», если клиент не посчитает её сам для предпросмотра.
- `RoundPoints{round, team, squad, entries: List<PointsEntry>, matches, chip?, points?, transferCost?, adjustment?, total?, rank?}`; `PointsEntry{player, match, ruleCode, points, event?, isVoided?}` — расшифровка по игроку из §4.3 собирается группировкой `entries` по `player`.
- `PlayerPrice{id, player: PlayerShort, club: TeamShort?, price: String, position}`.

**Деньги приходят строками**: `price`, `budgetLeft`, `FantasySeries.budget` — `String`, не `double` (DRF отдаёт `Decimal` строкой). Складывать их как числа с плавающей точкой при подсчёте бюджета — прямой путь к «100.0 млн, а кнопка не нажимается». Разбор и арифметику имеет смысл завести один раз в `core/`.

Enum'ы генератор защитил от неизвестных значений (`$unknown`, `swagger_parser.yaml:18`): `ChipEnum{tripleCaptain, benchBoost, wildcard}`, `PositionEnum{gk, def, mid, fwd}`, `FantasyRoundStatusEnum{upcoming, locked, live, provisional, final}`, `LeagueKindEnum{global, mini, club}`.

## Тема, i18n, общие виджеты

**Тема готова и переиспользуется как есть.** `AppColors` — единственное место с числами-цветами, включая уже заведённые `win`, `draw`, `yellowCard`, `error`, `accent` (золото `#F5C04E`). `AppSpacing` xs/sm/md/lg/xl/xxl = 4/8/12/16/24/32, `AppRadius` sm/md/lg = 8/12/16. `AppTypography.textTheme` заполняет только роли, которыми пользовалась неделя 3 (`app_typography.dart:40-41` — «остальные наследуются и уточняются, когда понадобятся»); поле со схемой и крупные числа очков, вероятно, потребуют добавить роли **туда**, а не задавать размеры в виджетах. Светлой темы нет и по §8 не нужно.

**i18n: 129 ключей, три локали, все полные.** `l10n.yaml` объявляет `untranslated-messages-file: l10n_untranslated.json`, файл сейчас `{}` — неполнота ловится сборкой, а не глазами. Шаблон — казахский (`app_kk.arb`), новые строки заводятся сначала в нём. `flutter gen-l10n` гоняется автоматически (`generate: true`), сгенерированное в git не идёт.

Плюрализации в ARB **сейчас нет ни одной** (`grep plural app_kk.arb` → 0). Неделя 6 её почти наверняка потребует: «осталось N трансферов», «N игроков выбрано», «до дедлайна N часов». Формы множественного числа в казахском и русском разные, ручную склейку §11 запрещает — нужен ICU-синтаксис в ARB, и это первый такой случай в проекте.

Готовые к переиспользованию виджеты `core/widgets/`:

| Виджет | Что делает | Где пригодится на W6 |
|---|---|---|
| `StatusView` | иконка + заголовок + текст + необязательная кнопка | «команда не собрана», «лиг пока нет», «тур ещё не начался» |
| `LoadFailureView` | различает офлайн и ошибку, кнопка «повторить» | все экраны данных |
| `DataAgeBanner` | плашка «данные от HH:MM» | расшифровка очков, таблица лиги |
| `ScrollableStatus` | пустое состояние, которое тянется под `RefreshIndicator` | все списки |
| `ClubMonogram` | монограмма клуба на фирменном цвете (§11 — логотипов в репо нет) | карточка игрока на поле, строка прайс-листа |
| `FactRow` | строка «подпись — значение — бейдж» | бюджет, трансферы, стоимость фишки |
| `ExternalLinkButton` | открывает внешнюю ссылку через `url_launcher` | шеринг приглашения (частично; полноценный шеринг — неделя 7) |
| `ComingSoonView` | заглушка раздела | **исчезнет вместе с обеими заглушками** — после недели 6 останется без единого вызова, проверить в `dead-code` |

`groupByPosition` (`core/football/positions.dart:25`) уже группирует кого угодно по амплуа в футбольном порядке GK→DEF→MID→FWD — ровно то, что нужно и полю, и прайс-листу.

`enum_labels.dart` переводит коды бэкенда в локализованные подписи явными `switch`-расширениями — **не** склейкой ключа из значения (`:9-12`: такой ключ не проверяется ни компилятором, ни `gen-l10n`). Готовы `StatusEnum`, `PositionEnum`, `EventTypeEnum`, `FieldTypeEnum`, `TournamentKindEnum`. Фэнтезийных нет: `ChipEnum`, `LeagueKindEnum`, `FantasyRoundStatusEnum` и тринадцать доменных кодов ошибок ложатся сюда же, тем же приёмом.

## Тестовая инфраструктура

Готова и снимает с недели 6 бóльшую часть цены на тесты:

- `test/support/app_harness.dart` — `pumpApp(tester, language:, languagePromptSeen:, backend:, database:)` поднимает приложение целиком с роутером, темой и локализацией; `restartApp` проверяет переживание перезапуска.
- `test/support/fake_backend.dart` — `HttpClientAdapter`, отвечающий по путям; умеет `offline`, `delay` (медленная сеть §3.4), `failing` (ошибка на конкретном пути), `sequences` (разные ответы на последовательные запросы), считает запросы через `requestsTo(path)`.
- `test/core/l10n/arb_completeness_test.dart` — регресс на полноту локалей.
- `test/core/theme/app_font_test.dart` — регресс на казахские глифы в Inter.

Текущий baseline: `flutter analyze` — 0 issues, `flutter test` — 175 passed, 1 skipped.

## Зоны риска

1. **Аутентификации на клиенте нет вообще, а от неё зависит всё остальное.** Ни хранилища токенов, ни `Authorization`, ни обновления по `refresh`, ни guard'а в роутере. §4.5 требует, чтобы справочная часть работала **без аккаунта**, а аккаунт спрашивался только на входе в фэнтези — значит guard нужен точечный (табы «Фэнтези» и «Лиги»), а не глобальный редирект. Порядок этапов недели этим и задаётся: регистрация первой.

2. **`QFL_APPLE_CLIENT_IDS` пуст** (`.env.example:61`), и бэкенд об этом предупреждает системной проверкой при каждой команде: `accounts.W001` — «вход через Apple вернёт ошибку конфигурации». Хинт проверки прямо запрещает показывать кнопку до получения идентификатора из Apple Developer. Значит кнопка Apple Sign In на экране входа должна быть **скрыта по умолчанию**, а не «показана и падает». Флага в `/config/`, которым это можно переключить без релиза, сейчас нет.

3. **SMS-провайдер не выбран заказчиком** (§12; `QFL_SMS_PROVIDER=console` в `base.py:246`). В dev код подтверждения уходит в лог; в бою `console` заблокирован сразу двумя предохранителями недели 5 (`config/settings/guards.py:28`, `apps/accounts/checks.py:49`). На клиент это не влияет — экран ввода кода одинаков, — но **прогнать DoD «полный сценарий от установки до собранного состава»** на реальном телефоне до выбора провайдера нельзя: код придётся брать из логов бэкенда. Ограничение теста, а не реализации.

4. **Доменные коды ошибок теряются в `ApiException`** (см. «Транспорт и ошибки»). Без правки `api_exception.dart` DoD недели 5 «невалидный состав отклоняется с понятной ошибкой» на клиенте не выполняется — пользователь увидит «не удалось загрузить» вместо «превышен лимит: 3 игрока из одного клуба».

5. **Диплинков нет ни на одной платформе.** `AndroidManifest.xml` содержит только `MAIN`/`LAUNCHER` (`:30-33`), никаких `VIEW`-фильтров; у iOS нет ни `Runner.entitlements`, ни `CFBundleURLTypes` в `Info.plist`. Приглашение в мини-лигу по ссылке (§4.4) требует настроить обе платформы с нуля и проверить на устройстве, а не в web-сборке. Роутер к этому готов (пути централизованы в `AppRoutes` именно ради диплинков, `app_routes.dart:1-4`), но `/leagues/join/:code` в нём ещё нет. Пересекается с неделей 7 (диплинки из пушей) — стоит заложить общий разбор ссылки, а не частный случай под лигу.

6. **Drag-and-drop без новой зависимости.** §11 требует не тянуть пакет ради того, что решается своими силами. Flutter из коробки даёт `Draggable`/`DragTarget`/`LongPressDraggable`, и поле со схемой на них собирается. Проверять актуальность сторонних пакетов раскладки (`reorderables` и подобные) стоит только если своими руками не выйдет — и это решение для kickoff, с обоснованием в журнале.

7. **Кеш поверх изменяемого состава** — см. «Кеш». Слепое применение `CacheFirstLoad` к `MyTeam` даст экран, показывающий вчерашний состав как текущий, и `writeAndWrap` после `PUT`, перезаписывающий ключ ответом другой формы (`SquadUpdated`, а не `MyTeam`).

8. **Деньги строками** — см. «Контракт». Общая утилита разбора и сравнения, один раз, до первого экрана с бюджетом.

9. **Плюрализации в ARB ещё не было ни разу.** Первый ICU-plural в проекте появится на этой неделе; казахские и русские формы должен проверить `i18n-sweep`, а не автор.

10. **Стартовый экран останется «Матчи», если про него забыть** (`app_router.dart:26`). Строчка выглядит как настройка, а на деле это временное решение недели 3 с комментарием-напоминанием.

11. **`ComingSoonView` осиротеет.** Оба его вызова — снимаемые заглушки. После недели 6 виджет и пара ключей `comingSoonTitle`/`comingSoonBody` останутся без ссылок; `dead-code` перед PR должен это поймать.

12. **Web-сборка врёт про drag-and-drop и глифы.** Рантайм-проверка через Chrome DevTools MCP (`flutter run -d chrome --web-port=5000`) видит вёрстку и логику, но не жест длинного нажатия на тачскрине и не рендер казахских букв системным шрифтом Android. К DoD недели («сценарий проходится без подсказок») нужен прогон на устройстве — iPhone в сети есть, Android-эмулятор не проверялся.

## Кандидаты на переиспользование

Берутся как есть, без правки:

- `CacheFirstLoad` (`core/cache/cache_first_load.dart`) — для прайс-листа серии и расшифровки завершённого тура; **не** для открытого состава.
- `callApi` + `ApiException` (`core/api/`) — с одной добавкой: разбор `{code, detail, fields}`.
- `noAutomaticRetry` / `retryNetworkFailures` (`core/api/retry_policy.dart`).
- `ResponseCache.writeAndWrap` (`core/cache/response_cache.dart:57`).
- `LeagueTime` + `leagueTimeProvider` — дедлайн тура в часах лиги.
- `LiveRefreshTicker` (`features/matches/data/live_polling.dart:21`) — как образец таймера обратного отсчёта, уважающего жизненный цикл приложения.
- `groupByPosition` (`core/football/positions.dart:25`) — поле и прайс-лист.
- `StatusView`, `LoadFailureView`, `DataAgeBanner`, `ScrollableStatus`, `ClubMonogram`, `FactRow` (`core/widgets/`).
- `AppColors` / `AppSpacing` / `AppRadius` / `AppTypography` — расширять здесь, не в виджетах.
- `LanguageSelector` (`features/profile/widgets/language_selector.dart`) — онбординг §10 просит «выбор языка», и он уже написан; вопрос лишь в том, переиспользуется ли текущий модальный `LanguagePromptHost` или онбординг становится полноценным экраном.
- `pumpApp` / `FakeBackend` (`test/support/`) — виджет-тесты экранов недели без своей обвязки.

Строится с нуля:

- хранилище токенов и интерсептор `Authorization` + `refresh` (`core/auth/`),
- guard роутера «фэнтези требует аккаунта»,
- экран входа (телефон → код), экран онбординга,
- поле со схемой и drag-and-drop,
- разбор доменных кодов ошибок в подписи,
- утилита денег (`Decimal` из строки),
- разбор диплинка приглашения + конфигурация Android/iOS.
