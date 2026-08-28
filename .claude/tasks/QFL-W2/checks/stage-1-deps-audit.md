# deps-audit — QFL-W2, этап 1

База сравнения: `git diff main` + untracked. Пакетный менеджер: pip + `backend/requirements/*.txt` (см. `.claude/pipeline.config.md`).

## Диф манифестов

```diff
# base.txt
+httpx==0.28.*

# dev.txt
-# Нужен пробнику источника (scripts/); станет рантайм-зависимостью с ScraperProvider на W2.
-httpx==0.28.*
```

Новых пакетов не добавлено — только перенос `httpx` между разделами одного и того же требования. `respx` в `dev.txt` не тронут.

## Проверка по пунктам ТЗ проверяющего

**1. Обоснован ли обратный перенос httpx.**
Да, с уточнением. `backend/apps/providers/kff/client.py` (`KffClient`) реально импортирует `httpx` и использует `httpx.Client`/`httpx.Response`/`httpx.HTTPStatusError` для сети, кеша (через `django.core.cache`), троттлинга и предохранителя — это не скрипт и не тест, а модуль под `apps/`. НО на этом этапе `KffClient` ещё не вызывается изнутри `ScraperProvider` (`backend/apps/providers/kff/provider.py`): все шесть методов провайдера — по-прежнему `raise NotImplementedError` / `NotSupportedByProviderError`, `client.py`/`rsc.py` они не импортируют. Реальные вызовы `KffClient()` есть только в `backend/scripts/probe_source.py` (ручной скрипт аудита) и в тестах. Это ожидаемо и не является дефектом: по `STAGES.md` QFL-W2 wiring `ScraperProvider` → `KffClient` явно запланирован этапом 2 в рамках того же PR («одна задача — один PR», §11), а перенос `httpx` в `base.txt` — пункт именно этапа 1. К моменту закрытия PR httpx будет реальной рантайм-зависимостью. Фиксирую как информационный нюанс, не как находку с действием.

Прод-образ: `backend/Dockerfile` — `ARG REQUIREMENTS=requirements/dev.txt` (default), `RUN pip install -r ${REQUIREMENTS}`. Поскольку `dev.txt` начинается с `-r base.txt`, httpx попадает в образ независимо от того, собран он с `dev.txt` (по умолчанию) или явно с `base.txt` (`--build-arg REQUIREMENTS=requirements/base.txt`, для будущей прод-сборки). Явного прод-докер-компоуза/CI-шага со сборкой на `base.txt` в репозитории пока нет (`docker-compose.yml` — один сервис, `.github/workflows/backend.yml` ставит `dev.txt`), поэтому регрессии сейчас в любом случае нет — перенос корректен независимо от того, какой REQUIREMENTS реально пойдёт в прод-сборку позже.

**2. `respx` — появился ли потребитель.**
Да. `backend/tests/test_kff_client.py` — 14 использований `@respx.mock` / `respx.get(...)`, сеть в тестах клиента полностью замокана через respx (docstring файла это подтверждает явно). W1-находка «неиспользуемый пакет» закрыта.

**3. Лишние зависимости под HTTP-клиент/кеш/предохранитель.**
Не добавлено. Грепом по `backend/requirements/*.txt` и по коду (`tenacity|backoff|requests-cache|circuitbreaker|pybreaker`) — ничего, кроме слова «backoff» в комментариях/именах констант (`BACKOFF_BASE_SEC`, ручной `2 ** (attempt-1)` в `client.py`). Кеш — штатный `django.core.cache` с бэкендом `django.core.cache.backends.redis.RedisCache` (встроен в Django ≥4.0, `redis` в `base.txt` уже был, отдельный `django-redis` не нужен и не добавлен — проверено по `backend/config/settings/base.py:94-96`). Предохранитель и ретраи с backoff — ручная реализация на `time.sleep`/cache-ключах (`BREAKER_*`, `_note_failure/_note_success`), не пакет.

**4. Версия по монорепо-каталогу.**
`httpx==0.28.*` — тот же пин, что был в `dev.txt`, перенесён без изменения диапазона. Разъезда версий нет, других мест с httpx-пином в репо нет (Flutter/Nuxt его не используют).

**5. Новый ассет `backend/tests/fixtures/rsc/match_slice.txt`.**
515 байт, 5 строк — обрезанный синтетический RSC-срез (`self.__next_f.push(...)` с минимальным набором полей одного матча), а не полная страница ~800 КБ. Ссылается на него ровно один потребитель: `backend/tests/test_kff_rsc.py:9` (`FIXTURE = Path(...) / "match_slice.txt"`). Решение kickoff по этапу 1 явно фиксирует отказ от полных страниц в пользу обрезанных срезов — фикстура соответствует. Формат (`.txt` с сырым HTML/JS-чанками) согласован с тем, что парсит `rsc.py`. Размер и назначение оправданы, находок нет.

**6. Отложенные пункты — статус подтверждён, без адресации на этой неделе.**
- `sentry-sdk` в `base.txt`: `grep -rn sentry backend --include="*.py"` — пусто, `.init()` нигде не вызван. Пакет в образе, но не активен. Статус не менялся с W1.
- `pytest-cov` в `dev.txt`: `--cov` не встречается ни в `.github/workflows/backend.yml`, ни в `backend/pyproject.toml` (`[tool.pytest.ini_options]` без покрытия), ни в `Makefile`. Статус не менялся с W1.
Оба пункта по `STAGES.md` адресуются на неделе 8 — на этом этапе трогать не требовалось, действий не жду.

## Итог

Зависимостей добавлено: 0 (только `httpx` — перенос раздела manifest, версия та же). Оправдано: 1 из 1 (`httpx`) — с оговоркой, что фактический вызов из `ScraperProvider` в код ещё не попал (запланирован этапом 2 того же PR). Дельта веса бандла: не измерялась отдельно — `httpx` уже стоял в образе через `dev.txt` до этого этапа, включение в `base.txt` веса прод-образа не меняет (он и раньше ставился как транзитив `dev.txt`, если сборка шла с дефолтным ARG).

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| 1 | `httpx` (base.txt) | На момент этого этапа реального вызова из `ScraperProvider` нет — `KffClient` вызывается только скриптом и тестами | Не блокирует: wiring — явный скоп этапа 2 того же PR (см. `STAGES.md`); проверить при закрытии PR, что провайдер реально импортирует `client.py` | info |

Остальное — respx, отсутствие новых пакетов под HTTP/кеш/предохранитель, версия httpx, фикстура `match_slice.txt`, sentry-sdk/pytest-cov — без находок.
