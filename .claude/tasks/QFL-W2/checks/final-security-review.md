# QFL-W2 — финальное ревью безопасности перед PR

**База сравнения:** `git diff 718d133cac0e9ffde0975d745b0f94e0362aec13` (87 файлов, +8674/−266)
**Ветка:** `feature/QFL-W2-reference-api`
**Дата:** 2026-08-28
**Характер ревью:** внутреннее ревью собственного кода. Живые запросы к `kffleague.kz` не выполнялись; проверки рантайма делались только против локального `docker compose` (`/api/v1/*`) и на моках.

**Просмотренные зоны:**

- секреты: `.gitignore`, `.env.example`, `backend/config/settings/{base,dev,prod}.py`, `git diff`/`git log` по ветке, `.github/workflows/backend.yml`;
- разбор чужого payload: `backend/apps/providers/kff/{client,parsers,provider,rsc}.py`;
- исходящие запросы: `backend/apps/providers/kff/client.py`, `backend/apps/ingest/alerts.py`;
- публичный API: `backend/config/{urls,api_urls,api_views,pagination}.py`, `backend/apps/{catalog,matches,standings}/{serializers,views}.py`, `backend/apps/matches/services.py`, `docs/openapi.yaml`;
- ORM и инъекции: `backend/apps/ingest/{mappers,aggregation}.py`, весь `backend/` на сырой SQL/`eval`/`pickle`;
- модели и миграции: `backend/apps/models_base.py`, `apps/{catalog,matches,standings}/models.py`, `apps/accounts/models.py`;
- Celery/Redis/Docker: `docker-compose.yml`, `backend/Dockerfile`, `apps/ingest/tasks.py`, `apps/ingest/management/commands/setup_ingest_schedule.py`, конфиг Celery в рантайме;
- скрипты и команды: `backend/scripts/{probe_source,verify_round,audit_event_types,build_mock_fixtures}.py`, `apps/ingest/management/commands/backfill_season.py`, `apps/standings/management/commands/setup_standing_zones.py`;
- тесты: `backend/tests/*` (проверял, что сеть замокана и в фикстурах нет секретов).

**Замечание о состоянии дерева.** Во время ревью рабочее дерево правилось параллельно (рефакторинг иерархии исключений провайдера: `ProviderFormatError`, `ProviderPageMissingError`, `PREMIER_LEAGUE_SLUG`, проверка турнира в провайдерах). Все находки перепроверены против текущего состояния файлов: `alerts.py` рефакторинг не затронул, `except (ProviderError, IngestError)` в `tasks.py` остались теми же. Я ничего в дереве не менял.

## Summary

| Severity | Кол-во |
| --- | --- |
| 🔴 critical | 0 |
| 🟠 major | 1 |
| 🟡 minor | 6 |
| ⚪ nit | 4 |

## Findings

### 🟠 major

**1. Токен Telegram-бота утекает в логи при любой неудачной доставке алерта.**
`backend/apps/ingest/alerts.py:52-61`. URL собирается как `f"{TELEGRAM_API}/bot{token}/sendMessage"`, дальше `response.raise_for_status()`, а в обработчике — `logger.exception("Не удалось отправить алерт в Telegram: %s", exc)`. Проверено по исходнику установленного httpx 0.28.1 (`docker compose exec -T web python -c "import inspect, httpx; print(inspect.getsource(httpx.Response.raise_for_status))"`): сообщение `HTTPStatusError` формируется как `"{error_type} '{status} {reason}' for url '{0.url}'"`, то есть содержит полный URL вместе с `/bot<TOKEN>/`. httpx маскирует только userinfo, путь — нет. Механизм: любой ответ Telegram не-2xx (401 при неверном токене, 400 при неверном `chat_id`, 403 если бота выгнали из чата, 429 при флуде) пишет боевой токен в stdout контейнера, откуда он уходит в агрегатор логов, а на неделе 8 — ещё и в Sentry. То есть секрет утекает ровно в момент инцидента, когда логи начинают читать люди. Фикс: не отдавать объект исключения в лог. Например: `except httpx.HTTPStatusError as exc: logger.error("Telegram отклонил алерт: HTTP %s", exc.response.status_code)` и отдельный `except httpx.HTTPError as exc: logger.error("Алерт в Telegram не доставлен: %s", type(exc).__name__)`. Заодно уйдёт `logger.exception` с трейсбеком там, где он не нужен. Тест `tests/test_ingest_alerts.py:35-41` мокает только `ConnectError`, поэтому эту ветку он не ловит — стоит добавить кейс с `httpx.Response(401)` и проверкой, что токена нет в `caplog.text`.

### 🟡 minor

**2. Ответ источника читается без ограничения размера.**
`backend/apps/providers/kff/client.py:270-280` (`_request_once` → `response.text`) и `fetch` (`self._cache.set(cache_key, html, ...)`). У httpx нет лимита по умолчанию, поэтому весь body попадает в память воркера Celery, а затем целиком в Redis, который на этой неделе стал ещё и брокером задач (см. находку 7). Сегодня страницы ~800 КБ, но размер ответа целиком под контролем чужого сайта: подмена страницы, ошибка на их стороне или сжатая «бомба» превращается в OOM воркера, а при `bypass_cache=False` — ещё и в раздувание Redis. Механизм не требует злого умысла: достаточно, чтобы источник начал отдавать что-то большое. Фикс: качать через `client.stream("GET", url)` и обрывать по счётчику байт (`if downloaded > MAX_RESPONSE_BYTES: raise ProviderUnavailableError(...)`), лимит порядка 5 МБ — на порядок больше сегодняшних страниц; предварительно можно отсекать по `Content-Length`, но проверка на потоке обязательна, потому что заголовок необязателен.

**3. Невалидированные query-параметры дают 500 на всех публичных эндпоинтах.**
`backend/apps/matches/views.py:47-54,73-74`, `backend/apps/standings/views.py:17-20`. `int(requested)` и `filter(season=...)`/`filter(round=...)`/`filter(home_team_id=...)` получают строку из запроса как есть; `ValueError` из `int()` и из ORM не является `APIException`, поэтому DRF отдаёт 500, а не 400. Проверено на локальном контейнере: `GET /api/v1/standings/?season=abc` → 500, `/api/v1/matches/?season=abc` → 500, `/api/v1/matches/?team=abc` → 500, `/api/v1/matches/rounds/?season=abc` → 500, `/api/v1/matches/?status=%00` → 500 (Postgres не принимает NUL в строке). Механизм: неаутентифицированный клиент одним GET-ом генерирует 500 и трейсбек; при `DEBUG=true` (dev/staging по `dev.py`) страница отладки Django раскрывает трейсбек, локальные переменные, имя БД и конфигурацию, а в проде это бесконечный источник шума в канале ошибок (после включения Sentry на неделе 8 — ещё и алертов и денег). Фикс: валидировать параметры сериализатором (`serializers.Serializer` с `IntegerField(required=False)` + `ChoiceField(choices=Match.Status.choices)`) во вьюхе и отдавать 400 через `is_valid(raise_exception=True)`; тогда и OpenAPI-схема начнёт честно описывать 400.

**4. На публичном API нет троттлинга DRF.**
`backend/config/settings/base.py:138-146`: в `REST_FRAMEWORK` заданы `DEFAULT_THROTTLE_RATES` с одним ключом `sms_code`, но `DEFAULT_THROTTLE_CLASSES` не задан вовсе, то есть ни один запрос не троттлится. `DEFAULT_PERMISSION_CLASSES` — `AllowAny`, все эндпоинты справочной части читаются анонимно. Механизм: любой клиент без ключа может лить запросы к `/api/v1/matches/{id}/` (детали тянут `prefetch_related("events", "lineups")`, то есть три запроса в БД на ответ) и упереть базу и воркеры gunicorn ещё до появления фэнтези-части. Наличие ставки `sms_code` в конфиге создаёт ложное впечатление, что троттлинг настроен. Фикс: добавить `"DEFAULT_THROTTLE_CLASSES": ("rest_framework.throttling.AnonRateThrottle",)` и ставку `"anon": "120/min"` (значение согласовать с §6.3); троттлинг DRF использует `CACHES["default"]`, который уже есть.

**5. URL из чужих данных пишутся в БД и отдаются клиенту без проверки схемы.**
`backend/apps/providers/kff/parsers.py` (`logo_url`, `website` в `team_from_center`/`team_from_overview`; `protocol_url`, `ticket_url` в `match_from_detail`) → `apps/ingest/mappers.py` (`Team.objects.create/save`, `upsert_match`) → `apps/catalog/models.py:63,69`, `apps/matches/models.py:52,56` (`models.URLField`). Валидаторы `URLField` срабатывают только в `full_clean()`, а ingest пишет через `objects.create`/`save` — `full_clean` в проекте не вызывается нигде (проверено `grep -rn full_clean backend/apps` — пусто). Значит любая строка из payload источника (в пределах 200 символов `URLField`) сохраняется и отдаётся в `/api/v1/teams/`, `/api/v1/matches/{id}/` как поле с `format: uri`. Механизм требует компрометации или подмены содержимого `kffleague.kz` (TLS-проверка на месте, MITM исключён), поэтому severity — minor, но последствие адресное: сгенерированный Dart-клиент откроет `ticket_url` во внешнем браузере/WebView, а схемы вида `javascript:`/`intent:`/`file:` там уже небезопасны. Фикс: в парсере провести URL через общий хелпер (`_url(payload, key)`), который принимает только `http`/`https` (`urlparse(value).scheme in {"http", "https"}`) и иначе возвращает `""`.

**6. Данные источника могут уронить задачу ошибкой уровня БД, минуя алерт §11.**
`backend/apps/ingest/tasks.py:145,177,216,235` перехватывают только `(ProviderError, IngestError)`. Строковые поля пишутся из payload без обрезки по длине: `parsers.standings_from` кладёт `zone=_text(row, "zone")` в `Standing.zone` (`CharField(max_length=32)`), `logo_url`/`website` — в `URLField` (varchar(200)), названия — в `CharField(max_length=200)`; заметно, что `form` обрезается (`[:5]`), а остальные — нет. Механизм: источник отдаёт значение длиннее лимита колонки → psycopg поднимает `django.db.utils.DataError`, который не является ни `ProviderError`, ни `IngestError`, проходит мимо `_alert_for` и задача падает без алерта в Telegram. Формально «падаем громко», но громко не в тот канал: §11 требует именно алерт при изменении данных источника. Фикс: либо добавить `django.db.Error` в кортеж перехвата (`_alert_for` уже отправит `INGEST_FAILED`), либо обрезать строки в парсере по лимитам моделей — лучше и то, и другое.

**7. Кеш Django и брокер Celery живут в одной базе Redis.**
`.env.example:16-18`: `REDIS_URL=redis://redis:6379/0` и `CELERY_BROKER_URL=redis://redis:6379/0` — один и тот же DB 0 (`base.py:89-100` использует `REDIS_URL` для `CACHES`). Сами строки старше этой ветки, но именно на этой неделе кеш стал нагруженным и load-bearing: в нём лежат слот троттлинга источника (`kff:request_slot`), предохранитель (`kff:breaker_*`), счётчик медленных ответов, окна idle-троттлинга задач и страницы источника по ~800 КБ. Механизм: `cache.clear()` в Django Redis-бэкенде делает `FLUSHDB`, то есть штатная операция «сбросить кеш» вычищает очередь задач Celery; в обратную сторону — страницы источника едят память той же базы, где стоит очередь, а `maxmemory-policy` в compose не задан. Фикс: отдать кешу свою базу (`REDIS_URL=redis://redis:6379/2`), оставив `/0` брокеру и `/1` результатам; правка на одну строку в `.env.example` и в деплое.

### ⚪ nit

**8. `/api/docs/` и `/api/schema/` открыты безусловно.**
`backend/config/urls.py:8-9` — Swagger и схема отдаются анонимно в любом окружении (проверено локально: 200/200). Для публичного read-only API это не утечка, но в проде удобнее закрыть или спрятать за флагом/аутентификацией администратора, чтобы схема будущих приватных фэнтези-эндпоинтов не публиковалась автоматически.

**9. `KffClient.fetch` принимает произвольный абсолютный URL.**
`backend/apps/providers/kff/client.py:124`: `url = url_or_path if url_or_path.startswith("http") else urljoin(BASE_URL, url_or_path)`. SSRF сегодня не воспроизводится, и я это проверял отдельно: все вызовы в `provider.py` — литеральные пути с числовым `external_id`, `urljoin` с путём не может сменить хост, редирект на сторонний хост отбивается (`_next_hop`), а единственный вызов с внешним URL — операторский скрипт `scripts/probe_source.py`. Инвариант стоит зафиксировать в коде: проверять `urlparse(url).netloc == urlparse(BASE_URL).netloc` в начале `fetch`, чтобы будущий вызов с URL из payload источника (например «ссылка на протокол матча») не открыл дыру молча.

**10. Фрагмент страницы источника попал в репозиторий как фикстура.**
`backend/tests/fixtures/rsc/match_slice.txt` (515 байт) содержит настоящий кусок RSC-payload `kffleague.kz`, включая название стадиона. CLAUDE.md: «тексты с внешних сайтов в репозиторий не кладутся». Кусок структурный и минимальный, так что это вопрос дисциплины, а не риска — но если правило соблюдается буквально, значения стоит заменить синтетическими (структура разбора от этого не пострадает).

**11. Алерты `sync_live_matches` не имеют кулдауна.**
`backend/apps/ingest/tasks.py:203-217`: `_alert_for` вызывается на каждый неудавшийся матч, задача идёт каждые 30 секунд. Кулдаун есть только у SLOW-алерта. При падении источника в день тура с 8 живыми матчами это 16 сообщений в минуту — Telegram ответит 429, канал алертов оглохнет (а вместе с ним, до фикса находки 1, каждый 429 напишет токен в лог). Это надёжность канала, не уязвимость; фикс — такой же кулдаун по ключу вида `ingest:alert:{kind}`, как у SLOW.

## Проверено и подтверждено безопасным

**Секреты.** В индексе git нет ни `.env`, ни `google-services.json`, ни ключей: `git ls-files | grep -Ei '\.env|google-services|\.pem|\.key|secret|credential'` даёт единственный `.env.example`. `.gitignore` закрывает `.env`, `*.env.local`, `google-services.json`, `GoogleService-Info.plist`, `*.jks/*.keystore/*.p8/*.p12`, а также `.probe-cache/` (сырые ответы источника). `.env.example` содержит только плейсхолдеры (`change-me-locally`, `qfl/qfl`, пустые `SENTRY_DSN`, `TELEGRAM_ALERT_BOT_TOKEN`, `TELEGRAM_ALERT_CHAT_ID`, `SMS_API_KEY`); диффом этой недели туда добавлены только три `QFL_*` флага. Прогон `git diff 718d133 | grep -E` по паттернам токена Telegram (`bot<digits>:`), `AAA…`-строк, `sk-…`, присваиваний `password=/api_key=/secret=` и PEM-заголовков — ни одного попадания. `.github/workflows/backend.yml` использует заведомо фиктивные `DJANGO_SECRET_KEY: ci-secret` и `POSTGRES_PASSWORD: qfl` против эфемерного service-контейнера — это не секрет.

**Опасные конструкции.** `grep -rn` по `backend/` на `eval(`, `exec(`, `pickle`, `yaml.load`, `os.system`, `subprocess`, `cursor()`, `.raw(`, `.extra(`, `RawSQL` — ни одного вхождения. Celery в рантайме принимает только JSON (`accept_content=('json',)`, `task_serializer=json`, проверено в контейнере), то есть десериализации pickle из брокера нет даже при доступе к Redis.

**XXE.** Sitemap разбирается регуляркой `_MATCH_ID_RE = re.compile(r"/matches/(\d+)</loc>")` (`parsers.py:370-372`), XML-парсер нигде не создаётся, `lxml`/`ElementTree`/`xmltodict` в зависимостях отсутствуют. Класс уязвимости неприменим.

**ReDoS в разборе payload.** Обе регулярки `rsc.py:15-16` используют `(?:[^"\\]|\\.)*` — альтернативы с непересекающимися первыми символами, то есть однозначный разбор без экспоненциального бэктрекинга; худший случай линеен по длине payload на каждое вхождение маркера. `json_after` — однопроходный посимвольный сканер с учётом строк и экранирования, без рекурсии; отсутствие закрывающей скобки даёт `RscFormatError`, а не зависание.

**Инъекции в ORM.** Единственная динамическая сборка lookup — `_lookup` в `mappers.py:60-65`: `filter(**{f"external_ids__{source}": external_id})`, где `source` — внутренняя константа провайдера (`ScraperProvider.source_key = "kff"`, `MockProvider` — `"mock"`), а не внешние данные; значение `external_id` уходит параметром. Все остальные фильтры — статические kwargs. JSONField читается как `dict`, без десериализации произвольных типов.

**Путь к файлу из внешних данных.** В рантайме (`apps/`) файлы не пишутся вообще. Единственная сборка имени файла из URL — `scripts/probe_source.py:cache_path`, где `urlparse(url).path.strip("/").replace("/", "_")` не оставляет разделителей пути (`..` превращается в часть имени), плюс URL приходит из argv оператора, который и без того запускает код. Traversal невозможен.

**Исходящие запросы.** Таймауты стоят на обоих клиентах: 20 с на `httpx.Client` источника (`client.py:229-233`) и 10 с на `httpx.post` в Telegram. `verify=False` не встречается в проекте ни разу — TLS-проверка включена по умолчанию у обоих. Ретраи ограничены `MAX_ATTEMPTS = 3` с backoff и уважением `Retry-After` на 429; поверх — предохранитель (3 отказа подряд → 300 с без запросов), редиректы ограничены `MAX_REDIRECTS = 3`. `User-Agent` — `"QFL-bot/0.1 (fantasy app research for Kazakhstan Premier League)"`, внутренних данных, версий и хостов не содержит; из заголовков ещё только `Accept-Language`. `robots.txt` соблюдается честно и в правильном месте — до сетевого вызова (`_assert_allowed`), запрет распространяется и на префикс `/ru`, и на цель редиректа; тест `tests/test_kff_client.py:47-55` проверяет, что запрос к `/api/` не уходит вовсе. Троттлинг «не чаще 1 запроса в 2 с» общий на все процессы через атомарный `cache.add` (SETNX) с таймаутом ожидания слота — то есть при четырёх воркерах источник по-прежнему видит один запрос в 2 секунды.

**Публичный API — состав ответа.** `external_ids` не сериализуется ни разу: `grep -n "external_ids" docs/openapi.yaml` — пусто, ни один `Meta.fields` его не перечисляет (проверил все шесть сериализаторов). Данные пользователей не утекают: в `apps/accounts` нет ни сериализаторов, ни вьюх, `User` нигде не сериализуется, `devices` в `api_urls.py` не зарегистрирован. Отдаются только публичные справочные данные (клубы, стадионы, игроки, матчи, таблица) и `/config/`, где из настроек публикуются лишь `QFL_MIN_APP_VERSION`, `QFL_CLUB_LOGOS_ENABLED`, языки и таймзона — ни DSN, ни токенов, ни строк подключения. Флаг логотипов реализован правильно: `LogoUrlMixin` убирает ссылку из ответа, а не помечает её.

**Публичный API — IDOR и запись.** Все четыре вьюсета — `ReadOnlyModelViewSet`, объекты не принадлежат пользователям, аутентификации на этих эндпоинтах нет вовсе — то есть нет и объекта авторизации, который можно было бы обойти. `POST /api/v1/teams/` возвращает 405 (проверено). Ни одного write-эндпоинта в ветке нет.

**Публичный API — пагинация.** Глобальный дефолт — курсорная `CreatedAtCursorPagination`; `page_size_query_param` не включён, поэтому размер страницы клиентом не задаётся. Три места с `pagination_class = None` проверены на ограниченность: `/teams/` (16 клубов, список ещё и фильтруется по `is_active`), `/standings/` (16 строк, фильтр по сезону), `/matches/live/` (число живых матчей), плюс `teams/{id}/squad/` (состав одного клуба) и `matches/rounds/` (агрегат по турам). Неограниченного списка нет ни одного. `/matches/` и `/players/` пагинированы курсором.

**Кеш `/matches/live/`.** Проверил гипотезу о смешивании языков в `cache_page`: ответы на `Accept-Language: kk` и `ru` различаются (`name` приходит на нужном языке), `Vary: Accept, Accept-Language` присутствует. Утечки между локалями нет, персональных данных в этом эндпоинте нет вовсе.

**Django-гигиена.** `SECRET_KEY = env("DJANGO_SECRET_KEY")` без default — приложение не стартует без явно заданного ключа (`env()` бросает `RuntimeError`), захардкоженного ключа в репозитории нет. `prod.py`: `DEBUG = False`, `SECURE_SSL_REDIRECT`, `SECURE_PROXY_SSL_HEADER`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HSTS на год с `INCLUDE_SUBDOMAINS` и `PRELOAD`. `ALLOWED_HOSTS` по умолчанию `localhost,127.0.0.1`, то есть при забытой переменной прод падает в 400 (fail closed), а не открывается. CORS: `django-cors-headers` не установлен, заголовков `Access-Control-Allow-Origin` нет — разрешительной политики нет по построению. DRF-аутентификация только JWT, `SessionAuthentication` в `DEFAULT_AUTHENTICATION_CLASSES` отсутствует, поэтому API не подвержен cookie-riding; `CsrfViewMiddleware` на месте и защищает админку. `accounts.User` наследует `AbstractUser` — хеширование (PBKDF2), `AUTH_PASSWORD_VALIDATORS` и механика аутентификации Django не переопределены; `phone` — `unique=True, null=True`; никаких самописных проверок пароля в ветке нет.

**Celery/расписание.** Расписание задаётся идемпотентной командой в БД (`django_celery_beat`), правится только через админку; задачи не принимают аргументов от пользователя (все параметры — константы модуля), поэтому очередь не является входной точкой для внешних данных. Мутирующих ORM-операций во вьюхах нет — запись только через `ingest/mappers.py`.

**Тесты.** Сеть в тестах не используется: все HTTP-взаимодействия через `respx` (проверил `tests/test_kff_client.py`, `test_kff_provider.py`, `test_ingest_alerts.py`), а `conftest.py` автоюзной фикстурой подменяет кеш на `LocMemCache`, чтобы тесты не писали в рабочий Redis. В тестах фигурирует только фиктивный `test-token`.

## Не подтверждено, стоит посмотреть глазами

- **Топология прода.** Есть ли у Redis-брокера пароль и разнесены ли кеш и брокер в деплое — из репозитория не видно (в `docker-compose.yml` это локальное окружение без аутентификации). Смежно с уже записанным на неделю 8 пунктом про экспозицию портов; находка 7 добавляет к нему аргумент про разные базы.
- **`backend/Dockerfile` (вне диффа, не менялся на этой неделе).** Нет `USER` — контейнеры идут root'ом; `ARG REQUIREMENTS=requirements/dev.txt` означает, что образ, собранный без `--build-arg`, тянет dev-зависимости (`pytest`, `mypy`, `ruff`) в прод. Оба пункта предсуществующие, но их логично сложить в тот же week-8 hardening.
- **`QFL_CLUB_LOGOS_ENABLED=true` по умолчанию.** Механика гашения ссылки реализована корректно, но сейчас API реально отдаёт `https://kffleague.kz/storage/qfl-files/public/team-logos/*.png` (видел в ответе локального `/api/v1/teams/`). Это продуктово-правовое решение (§5.2, договорённость с КФФ), не техническое — вопрос к заказчику, а не к коду.

## Вердикт

**Approve with comments.**

Критических находок нет. Обязательным к правке до PR считаю только находку 1 (токен Telegram в логах) — это одна строка в `alerts.py` плюс тест. Находки 2-4 (лимит размера ответа, 500 на невалидных query-параметрах, отсутствие троттлинга) закрываются небольшими правками и лучше бы попали в этот же PR, поскольку именно на этой неделе появились и живые исходящие запросы, и публичные эндпоинты. Находки 5-7 допустимо вынести в бэклог явными задачами. В целом код по этой неделе аккуратен: TLS, таймауты, ретраи с предохранителем, соблюдение `robots.txt` и общий на процессы троттлинг сделаны правильно, внешние данные не доходят ни до сырого SQL, ни до файловой системы, ни до десериализации, `external_ids` и данные пользователей в публичный контракт не утекают.
