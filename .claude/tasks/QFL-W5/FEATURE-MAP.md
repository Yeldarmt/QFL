# Feature map: аккаунты и API фэнтези (QFL-W5)
Дата: 2026-08-31  Репо: QPL, контексты `backend/` (основной), `mobile/` (перегенерация клиента), `docs/` (контракт)
База: `main` = `81dd720` (неделя 4 влита, PR #4 `140c7f6`). Ветка `feature/QFL-W5-fantasy-api` создана, коммитов пока нет, дерево чистое.

## Как работает сейчас

**Аутентификации не существует ни в одном виде** — ни эндпоинта, ни сериализатора, ни
`urls.py` у `accounts`. Есть только фундамент: своя модель `accounts.User` с `phone`,
`display_name`, `favorite_team`, `language` (`backend/apps/accounts/models.py:15-38`),
`AUTH_USER_MODEL = "accounts.User"` (`config/settings/base.py:135`), пакет
`djangorestframework-simplejwt==5.5.*` в `requirements/base.txt:4` и уже включённый
`JWTAuthentication` в `DEFAULT_AUTHENTICATION_CLASSES` (`base.py:142-145`). Ставка
`sms_code: 5/hour` объявлена (`base.py:160`), но ни одна вьюха её не использует —
`grep` по репо даёт ровно два вхождения: настройка и тест, что она объявлена
(`tests/test_smoke.py:40`). `SMS_PROVIDER`/`SMS_API_KEY` пусты в `.env.example:46-47`,
провайдер заказчиком не выбран (открытый вопрос §12).

**HTTP-слой справочной части готов и является образцом**: 12 путей в `/api/v1/`
(`config/api_urls.py`), курсорная пагинация с двумя классами, локализация ответов через
`Accept-Language` + `LocaleMiddleware`, разбор query-параметров одной утилитой
`config/query_params.py`, кеш `cache_page(10)` только на `/matches/live/`. Схема
выгружается в `docs/openapi.yaml` (35 KB, OpenAPI **3.1.0**) и сверяется с кодом в CI
(`.github/workflows/backend.yml:50-56`). Схема **уже объявляет `jwtAuth`**
(`docs/openapi.yaml:1352-1356`) и на каждом пути `security: [jwtAuth: [], {}]` — то есть
добавление аутентифицированных эндпоинтов схему по части security не меняет, только
добавляет пути.

**Движок фэнтези готов, но наружу не выведен**: в `apps/fantasy/` нет ни `views.py`, ни
`serializers.py`, ни `urls.py`. Сервисы недели 4 (`lineup`, `transfers`, `recalculation`,
`schedule`) принимают уже найденные объекты `FantasyTeam`/`FantasyRound` и **прав не
проверяют вовсе** — это осознанное разделение, зафиксированное в
`checks/final-security-review.md:404-441`.

**Лиги заведены пустыми таблицами.** `FantasyLeague` (`models.py:460-505`) и
`FantasyLeagueEntry` (`models.py:508-526`) существуют с миграции этапа 1, но кода
создания, генерации `invite_code`, вступления и агрегирования таблиц нет ни строки.

Итого неделя 5 — это **весь HTTP-слой фэнтези с нуля** плюс аутентификация с нуля, поверх
двух готовых и стабильных слоёв: справочного API (образец конвенций) и движка фэнтези
(готовый вход).

## Точки входа

| Что | Состояние | Файлы |
|---|---|---|
| Корень API | `/api/v1/`, `DefaultRouter` + одна `APIView` | `backend/config/api_urls.py:11-20` |
| `/config/` | отдаёт `min_app_version`, языки, зоны, текущий сезон/тур | `backend/config/api_views.py:22-68` |
| Модель пользователя | заведена, полей входа нет (`phone` без верификации) | `backend/apps/accounts/models.py:15-38` |
| `accounts` HTTP | **не существует**: нет `views.py`/`serializers.py`/`urls.py`/`admin.py` | — |
| `fantasy` HTTP | **не существует**: нет `views.py`/`serializers.py`/`urls.py` | — |
| Сервисы фэнтези | готовы, права не проверяют | `apps/fantasy/{lineup,transfers,recalculation,schedule}.py` |
| Админка фэнтези | 12 моделей зарегистрированы | `apps/fantasy/admin.py` |
| Админка аккаунтов | **не существует** (`accounts/admin.py` нет) | — |
| Схема контракта | 12 путей, 3.1.0, в git, diff-проверка в CI | `docs/openapi.yaml`, `.github/workflows/backend.yml:50-56` |
| Dart-клиент | сгенерирован по `make gen-api`, `V1Client` на retrofit+freezed | `mobile/lib/api/clients/v1_client.dart`, `mobile/lib/api/qfl_api.dart` |
| Экраны фэнтези/лиг | заглушки `ComingSoonView` (неделя 6) | `mobile/lib/features/fantasy/fantasy_screen.dart`, `mobile/lib/features/leagues/leagues_screen.dart` |

## 1. Аутентификация: что есть и чего нет

**Есть (менять не надо):**
- `AUTH_USER_MODEL = "accounts.User"` заведён на неделе 1 (`75f3ec7`) именно затем, чтобы
  неделя 5 не переливала данные (`accounts/models.py:3-7`).
- `FantasyTeam.user` смотрит на `settings.AUTH_USER_MODEL` через `related_name="fantasy_teams"`
  с `on_delete=CASCADE` и уникальностью пары `(user, series)`
  (`apps/fantasy/models.py:255-278`). То есть эндпоинт берёт команду как
  `request.user.fantasy_teams.get(series=...)` — ровно так требует инвариант 1 из
  security-review. `FantasyLeague.owner` — тот же `AUTH_USER_MODEL`, `null=True`
  (`models.py:471-477`). `Device.user` — тоже, `null=True` (`devices/models.py:20-26`).
- `JWTAuthentication` **уже стоит** в `DEFAULT_AUTHENTICATION_CLASSES`; `simplejwt` в
  зависимостях. Схема уже содержит `securitySchemes.jwtAuth` (bearer/JWT).
- Ставки: `anon: 120/min`, `user: 300/min`, `sms_code: 5/hour` (`base.py:154-163`).
  `AnonRateThrottle`+`UserRateThrottle` включены глобально.

**Нет (пишется на неделе 5):**
- `SIMPLE_JWT`-блок настроек отсутствует целиком — время жизни токенов, ротация refresh,
  blacklist. `rest_framework_simplejwt` **не в `INSTALLED_APPS`** (`base.py:32-49`); для
  blacklist-приложения его придётся добавить.
- Ни одного `permission_classes` / `IsAuthenticated` в репо; глобальный дефолт —
  `AllowAny` (`base.py:146`). Справочная часть обязана остаться публичной (§4.5), значит
  дефолт не меняется, а `IsAuthenticated` ставится точечно на вьюхи фэнтези.
- Ни одной вьюхи с `throttle_scope = "sms_code"` — ставка объявлена вхолостую.
- Хранилища SMS-кодов нет. Redis-кеш настроен (`CACHE_URL`, база 1, `base.py:92-101`) и
  уже используется `cache_page`, но модели/ключей кода нет.
- Apple Sign In: ни зависимости, ни настроек, ни ключей. `.env.example` про Apple молчит.
- `phone` — `unique=True, null=True, blank=True` без нормализации формата и без
  верификации; уникальность на уровне БД есть, приведение `+7…` к канону — нет.

## 2. HTTP-слой справочной части: что переиспользуется

| Механизм | Где | Годится ли фэнтези |
|---|---|---|
| Курсорная пагинация | `config/pagination.py:38-49` — `CreatedAtCursorPagination` (`-created_at`,`-pk`) и `KickoffCursorPagination` | **Да** для списка игроков фэнтези и таблиц лиг; для таблицы лиги понадобится третий класс с `ordering` по месту/очкам — курсор требует устойчивого порядка с `pk` |
| `NullAwareSchemaMixin` | `config/pagination.py:22-36` | **Обязателен** любому новому paginator: без него `next: null` ломает разбор в Dart |
| Разбор query-параметров | `config/query_params.py` — `int_param`, `choice_param`, дают 400 вместо 500 | **Да**, напрямую: фильтры `/fantasy/players/?position=&team=&max_price=&sort=` (§6.3) |
| Локализация ответа | `LocaleMiddleware` (`base.py:55`) + `models_base.localized_name*`; каждый сериализатор отдаёт **все три языка** плюс вычисленное `name` | **Да** — правило «три языка в каждом ответе» (`catalog/serializers.py:3-13`) распространяется на клубы/игроков внутри ответов фэнтези |
| Никаких `get_*_display()` | `catalog/serializers.py:10-12` | **Да** — коды enum, подписи собирает клиент из ARB |
| Кеш | только `cache_page(10)` на `/matches/live/` (`matches/views.py:80`) | Персональные ответы фэнтези кешировать нельзя; кандидат — общий прайс-лист серии |
| CORS | `config/middleware.py`, только dev, список источников явный | Без изменений; **`authorization` уже в `_ALLOWED_HEADERS`** (`middleware.py:12`) |
| Параметры объявляются у действия, не у класса | `matches/views.py:26-45` + тест `test_operations_declare_only_parameters_they_read` | **Обязательно** повторить: иначе Dart-клиент получит аргументы-пустышки |
| Логика вне вьюх | `matches/services.py` | §11; вьюхи фэнтези зовут `lineup`/`transfers` и ничего не считают |

**Обработки ошибок как слоя не существует.** Кастомного `EXCEPTION_HANDLER` в
`REST_FRAMEWORK` нет; сегодня 400 порождается только `rest_framework.exceptions.ValidationError`
из `query_params.py`. Формат ответа — дефолтный DRF.

## 3. Сервисы фэнтези как вход для API

| Сервис | Сигнатура | Что проверяет сам | Что бросает |
|---|---|---|---|
| `lineup.set_squad` (`lineup.py:202-266`) | `(team, round, *, starters, bench, captain_id, vice_captain_id) -> TransferOutcome`, `@transaction.atomic` | серия тура = серия команды; `assert_open()`; схема 11 (`formation_is_valid`); капитан и вице из старта и различны | `FormationError`, `RoundLockedError` |
| `transfers.play_chip` (`transfers.py:120-160`) | `(team, round, chip) -> None`, atomic, `select_for_update` на команду | `assert_open()`; код фишки в `Chip.values`; Wildcard только серии ≥9 туров; фишка не потрачена; одна фишка на тур | `ChipError`, `RoundLockedError` |
| `transfers.cancel_chip` (`transfers.py:162-183`) | `(team, round) -> str \| None`, atomic, `select_for_update` | `assert_open()` | `RoundLockedError` |
| `transfers.free_transfers_for` / `price_transfers` | чтение/пересчёт цены | — | — |
| `recalculation.recalculate_round` (`recalculation.py:78-125`) | `(round) -> RoundRecalculation`, atomic, `select_for_update` на тур | `final` пропускает (`skipped=True`) | — |

**Главная ловушка контракта: все доменные исключения — это
`django.core.exceptions.ValidationError`, а не DRF-овский.**
`RoundLockedError` (`models.py:19`), `FormationError` (`lineup.py:46`),
`ChipError` (`transfers.py:59`) наследуют `django.core.exceptions.ValidationError`
(импорты: `models.py:10`, `lineup.py:25`, `transfers.py:26`). Дефолтный
`exception_handler` DRF таких не знает — он обрабатывает только `APIException`, `Http404` и
`django.core.exceptions.PermissionDenied`. Без моста **каждая попытка выставить состав после
дедлайна вернёт 500, а не 400**, то есть DoD недели («невалидный состав отклоняется с
понятной ошибкой») провалится молча. Варианта два, и выбрать надо на этапе 1:
кастомный `EXCEPTION_HANDLER` в `REST_FRAMEWORK`, переводящий эти три класса в 400 с кодом,
либо перевод исключений во вьюхе/сервисном слое. Первый предпочтительнее — точек вызова
будет больше одной.

**Кодов ошибок у исключений сегодня нет** — только человекочитаемое русское сообщение
(«Тур 23: дедлайн прошёл 29.08 12:00.»). Клиенту нужен стабильный машинный код
(`round_locked`, `formation_invalid`, `chip_spent`, `budget_exceeded`, `club_limit`), а текст
— из ARB на трёх языках: русская строка из сервиса в казахский интерфейс попадать не должна
(то же правило, что запрет `get_*_display()`). Значит на неделе 5 к исключениям добавляется
`code`, а сообщение остаётся для админки и логов.

**`TransferOutcome`** (`transfers.py:64-75`) возвращается из `set_squad` специально, чтобы
ответ эндпоинта показал «2 трансфера, −4 очка, бесплатных не осталось» готовым числом —
поля `transfers`, `cost`, `free_left`. Не пересчитывать дифф своим кодом.

## 4. Лиги: что заведено и чего не хватает

`FantasyLeague` (`models.py:460-505`): `name`, `owner` (nullable), `series`, `kind`
(`global|mini|club`), `invite_code` (`CharField(16)`, **blank, без генератора**), `team`
(для клубной). Уникальность `invite_code` — частичная, только для непустых
(`models.py:496-502`).
`FantasyLeagueEntry` (`models.py:508-526`): `league`, `team`, `joined_at`, уникальность пары.

**Чего нет:**
- Генерации `invite_code`. Инвариант 6 security-review: только
  `secrets.token_urlsafe`/`secrets.choice`, никакого `random` — код одновременно и
  идентификатор, и единственный ключ вступления.
- Проверки, что `entry.team.series_id == league.series_id`. Констрейнта нет
  (`models.py:518-524`), и это та же дыра, что M2 у составов — только для лиг она ещё не
  закрыта нигде.
- Автосоздания общей лиги при заведении серии и клубной лиги по `User.favorite_team`
  (§4.4 требует клубные лиги автоматическими).
- Агрегирования таблицы лиги: место, изменение места за тур, очки за тур, всего (§4.4).
  Сырьё готово — `FantasyRoundScore` (`models.py:438-457`) с `points`, `transfer_cost`,
  `total`, `rank`; **`rank` не заполняется никем** (`recalculation._write_scores` пишет
  только три поля, `recalculation.py:163-178`). Кто и когда считает `rank` — открытый вопрос
  недели 5.
- Ограничений на размер мини-лиги и на выход из лиги. Решение W4 от 2026-08-30: уход игрока
  из лиги посреди серии моделью не описывается (`STAGES.md:277-280`).

## 5. Админка: что есть и что требует чеклист

**Есть** (`apps/fantasy/admin.py`, 224 строки, 12 моделей):
- `ScoringRulesAdmin` — правила начисления, валидатор набора на `clean()`
  (`models.py:88-99`, `rules.validate_rules`), правки без релиза.
- `PlayerPriceAdmin` — цены и фэнтези-позиции, `list_editable`, поиск по игроку.
- `FantasyRoundAdmin` — экшены «Пересчитать очки тура» (в очередь Celery) и
  «Пересчитать и зафиксировать (final)» — единственный переход статуса, который делает
  человек, с явным перечислением недоигранных туров.
- `FantasyRoundMatchAdmin` — перепривязка перенесённого матча к туру серии.
- `ReadOnlyAdmin` (`admin.py:159-172`) — база для шести таблиц движка; её докстрока прямо
  говорит: «Ручная корректировка очков (§4.3) появится отдельным экраном с обязательным
  комментарием и логом».

**Требует чеклист недели 5, но не существует:**
- **Ручная корректировка очков с логом.** Ни модели корректировки, ни экрана, ни
  `LogEntry`-обвязки. Ключевая сложность: `recalculate_round` **удаляет и пересчитывает
  начисления тура целиком** — пересчёт есть функция от данных (`recalculation.py:1-13`).
  Значит корректировка не может быть правкой строки `FantasyPointsEntry`: следующий тик
  регулярной задачи (раз в 5 минут) её сотрёт. Она обязана быть либо отдельной сущностью,
  которую пересчёт складывает поверх, либо применяться только к `final`-турам. Это
  архитектурная развилка этапа, а не деталь формы.
- Админки `accounts` нет вовсе — при появлении входа по телефону администратору нужен
  экран пользователя.
- `django.contrib.admin` подключён, доступ штатный `is_staff`.

## 6. Контракт и генерация клиента

Цепочка: `make schema` (`python manage.py spectacular --validate > docs/openapi.yaml`) →
`make gen-api-only` → `mobile/tool/normalize_openapi.dart` (разворачивает `$ref` на
схемы-`null` инлайном, иначе swagger_parser 1.44.1 генерирует нерабочий код) →
`dart run swagger_parser` → `build_runner`. Конфиг — `mobile/swagger_parser.yaml`:
freezed 3, `root_client_name: QflApi`, `unknown_enum_value: true`.

**Что сломает добавление эндпоинтов:**
- CI падает, если `docs/openapi.yaml` разошёлся с сериализаторами
  (`.github/workflows/backend.yml:50-56`) — схему обязательно перегенерировать в том же PR.
- Генератор кладёт все операции пути `/api/v1/*` в **один** `V1Client` (тег `v1`), метод
  именуется от `operationId` (`v1MatchesList`). Эндпоинты фэнтези попадут туда же, если не
  задать теги — файл разрастётся, но ломающего в этом нет. Стоит решить, разносить ли
  фэнтези отдельным тегом (тогда появится второй клиент `FantasyClient`).
- **Тела запросов (`PUT`/`POST`) в контракте ещё не встречались ни разу** — все 12
  существующих операций read-only. Как swagger_parser 1.44.1 генерирует request-body модели
  и как `normalize_openapi.dart` ведёт себя на них — не проверено; это риск этапа, где
  появится первый `PUT /fantasy/my-team/squad/`.
- Авторизация в Dart-клиенте не реализована: `createDio` (`mobile/lib/core/api/api_client.dart:21-42`)
  добавляет один интерцептор — `LanguageInterceptor`. Интерцептора `Authorization: Bearer`,
  хранилища токена и рефреша нет. Формально это неделя 6, но контракт токена (поля ответа,
  TTL, схема refresh) фиксируется здесь.
- `ApiException` (`mobile/lib/core/api/api_exception.dart`) различает только транспорт и
  `404`/прочий код: **401 и 400 с телом ошибки не разбираются**. Коды доменных ошибок
  фэнтези должны быть такими, чтобы неделя 6 могла их разобрать из тела.
- `Accept-Language` шлётся на каждый запрос (`LanguageInterceptor`), в схеме как параметр
  не объявлен — так же останется и у фэнтези.

## Сверка с девятью инвариантами входа (`QFL-W4/checks/final-security-review.md:404-441`)

| # | Инвариант | Состояние на входе недели 5 |
|---|---|---|
| 1 | Владение командой: брать команду от `request.user`, не по `team_id` из тела | Модель готова (`fantasy_teams`, уникальность `(user, series)`), кода нет. Сервисы права не проверяют — это по-прежнему обязанность вьюхи |
| 2 | Тур принадлежит серии команды | **Частично закрыто на W4**: проверка добавлена в `set_squad` (`lineup.py:223-228`, коммит `e98db12`). В `play_chip`/`cancel_chip` её **нет** — `transfers.py:120,162` серию не сверяют. Долг открыт |
| 3 | Ровно 15 игроков, скамейка ровно 4, нет пересечения старта и скамейки, у каждого цена серии | **Не закрыто.** `set_squad` валидирует только старт (`formation_is_valid`) и повязки; `bench` не проверяется ни по длине, ни по цене, ни на пересечение. Усиливается фишкой `BENCH_BOOST` (`lineup.py:105-113` берёт все строки состава). Долг W4 → закрывается здесь, **внутри `set_squad` до `bulk_create`** |
| 4 | Бюджет и лимит «не больше трёх из клуба» | **Не закрыто.** `FantasySeries.budget` и `FantasyTeam.budget_left` существуют (`models.py:42`, `models.py:263`) и `CheckConstraint budget_left >= 0` стоит (`models.py:277-280`), но **ни одна строка кода бюджет не считает** — `grep budget` по `apps/` даёт только объявления полей и `list_display` админки. `budget_left` не выставляется даже при создании команды (default 0). Лимита по клубам нет нигде. Второй долг W4 |
| 5 | Идемпотентность повторной отправки и `select_for_update` на команду | `set_squad` атомарна, но команду и тур под блокировку **не берёт** (L3 security-review). `play_chip`/`cancel_chip` берут (`transfers.py:141,171`) |
| 6 | `invite_code` только через `secrets` | Поля есть, генератора нет — писать с нуля |
| 7 | Идентификаторы игроков проверять против `PlayerPrice` серии, не против `Player` | Сегодня `player_id` из тела уходит прямо в `bulk_create` (`lineup.py:238-262`); `formation_is_valid` игнорирует игрока без цены, а не отвергает его (`lineup.py:74-88`). Проверка «у каждого есть цена серии» отсутствует. `series_positions` (`scoring.py:277-288`) — готовый источник для неё |
| 8 | Валидация кода фишки остаётся в сервисе | Закрыто: `play_chip` сверяет с `Chip.values` до записи (`transfers.py:132-133`). В сериализаторе дублировать можно, заменять нельзя |
| 9 | Скрытие чужих составов до дедлайна | Не закрыто и не может быть: модели этого не различают. Обязанность эндпоинта — отдавать чужой состав только когда `assert_open` перестал пропускать правку |

Дополнительно из того же отчёта, что касается недели 5:
- **M1 закрыт на W4** (`_last_squad_before`, `transfers.py:278-303`) — состав будущего тура
  больше не сравнивается с пустотой.
- **L4** — при изменении размера состава лишние трансферы не создаются и достаются
  бесплатно; лечится инвариантом 3.

## Зоны риска

1. **`django.core.exceptions.ValidationError` → 500.** Самый дорогой сюрприз недели:
   без моста весь DoD («понятная ошибка», «изменение состава после дедлайна невозможно»)
   проверяется на ответах 500. Закрывать в первом же этапе, до первой вьюхи.
2. **Ручная корректировка очков против идемпотентного пересчёта.** Пересчёт стирает
   начисления тура целиком раз в 5 минут. Наивная правка `FantasyPointsEntry` из админки
   исчезнет молча — то есть сломает ровно ту метрику (§1.3, ноль расхождений), ради которой
   экран и делается.
3. **Первое тело запроса в контракте.** `PUT`/`POST` через swagger_parser + нормализатор не
   проверялись ни разу; неизвестно, как генератор поведёт себя с `requestBody` и nullable в
   нём. Проверять на маленьком эндпоинте раньше, чем на `set_squad`.
4. **Бюджет — не только валидация, но и состояние.** `budget_left` сегодня всегда 0 и
   защищён `CheckConstraint >= 0`. Как только эндпоинт начнёт его писать, любой расчёт,
   уводящий в минус, даст `IntegrityError` (500), а не 400. Считать до записи.
5. **SMS-провайдер не выбран заказчиком** (§12, открытый вопрос). Абстракция провайдера
   нужна такая же, как `DataProvider` у источника данных, иначе выбор провайдера станет
   правкой вьюхи. `.env.example` уже держит для него два пустых ключа.
6. **`FantasyRoundScore.rank` не заполняется никем** — таблицы лиг не на что опереть, пока
   не решено, кто его считает (пересчёт тура? отдельная задача после `final`?).
7. **Схема расходится с реальностью молча.** Все три расхождения недели 3 (статистика мимо
   сериализатора, необъявленный `?season=`, параметры класса вместо действия) стоили
   сломанного клиента. Тесты `tests/test_api_contract.py` — образец того, как их ловить;
   новые эндпоинты обязаны получить такие же.
8. **Публичность API.** Дефолт `AllowAny` глобальный. Забытый `permission_classes` на вьюхе
   фэнтези — не 500, а тихая утечка чужих составов. Кандидат: тест, проверяющий, что каждый
   путь `/api/v1/fantasy/*` анониму отвечает 401.

## Кандидаты на переиспользование

- `config/query_params.py` — `int_param`, `choice_param` для фильтров прайс-листа.
- `config/pagination.NullAwareSchemaMixin` — обязателен любому новому paginator.
- `apps/models_base.py` — `localized_name`, `localized_name_order` для сортировки списков
  игроков по языку запроса (ICU-коллации `qfl_kk/ru/en` из `catalog/0003`).
- `apps/catalog/serializers.PlayerShortSerializer`, `TeamShortSerializer` — готовая форма
  игрока и клуба с тремя языками; прайс-лист фэнтези = этот сериализатор + `price`,
  `position` из `PlayerPrice`.
- `apps/fantasy/scoring.series_positions` (`scoring.py:277-288`) — единственный источник
  фэнтези-позиций; валидация состава обязана читать его, а не `Player.position`.
- `transfers.TransferOutcome`, `transfers.free_transfers_for`, `transfers.chip_of_round` —
  готовые числа для экрана «Моя команда».
- `FantasyRound.assert_open()` (`models.py:135-152`) — единственная проверка заморозки,
  дублировать в сериализаторе нельзя.
- `recalculation.RoundRecalculation.changed` — шов, оставленный под корректирующий пуш W7.
- `apps/fantasy/admin.ReadOnlyAdmin` — база для новых read-only экранов.
- `tests/conftest.py` — фикстуры `series`, `fantasy_round`, `Squad`, `fantasy_team_factory`
  уже создают пользователей через `get_user_model()`; тесты API получат их даром.
- `tests/test_api_reference.py` (фикстура `seeded_api` через `seed_mock`) и
  `tests/test_api_contract.py` (проверки самой схемы) — две готовые формы тестов эндпоинта.
