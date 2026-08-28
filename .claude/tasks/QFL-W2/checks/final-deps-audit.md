# deps-audit — QFL-W2, финальный проход перед PR

База сравнения: `git diff 718d133cac0e9ffde0975d745b0f94e0362aec13` (87 файлов, +8674/-266). Пакетный менеджер: pip + `backend/requirements/{base,dev}.txt` (см. `.claude/pipeline.config.md`; `prod.txt` в репозитории не существует — Dockerfile выбирает раздел через `ARG REQUIREMENTS`, дефолт `dev.txt`). Landing (`package.json`, yarn) и Flutter в дифе не тронуты — не проверялись, проверять нечего.

## Диф манифестов за весь PR

```diff
# base.txt
+httpx==0.28.*

# dev.txt
-# Нужен пробнику источника (scripts/); станет рантайм-зависимостью с ScraperProvider на W2.
-httpx==0.28.*
```

Это тот же и единственный диф манифеста, что был на этапе 1 (`stage-1-deps-audit.md`) — за весь PR новых пакетов не добавлено, только перенос `httpx` из `dev.txt` в `base.txt`. `respx` в `dev.txt` не тронут. `sentry-sdk`, `pytest-cov` не менялись (см. ниже — статус с W1 не изменился).

Бинарных файлов, картинок, шрифтов, скопированных текстов источника в дифе нет: `git diff --stat` не содержит строк `Bin`, единственный новый нетекстовый артефакт — `backend/tests/fixtures/rsc/match_slice.txt` (515 байт, обрезанный синтетический срез RSC, не полная страница), уже проверен на этапе 1.

## Проверка трёх пунктов плана недели

**1. `httpx` в `base.txt` — обоснован ли перенос, используется ли в рантайме (не только в тестах).**

Да, подтверждено кодом на финальном срезе (на этапе 1 это было под вопросом). `backend/apps/providers/kff/provider.py` теперь реально импортирует и вызывает клиента:
```python
from apps.providers.kff.client import KffClient
...
def __init__(self, client: KffClient | None = None) -> None:
    self._client = client or KffClient()
```
и далее девять вызовов `self._client.fetch(...)` / `self._client.slow_requests()` по всем методам `ScraperProvider` (`get_matches`, `get_match_details`, `get_teams`, `get_team`, `get_match_ids`, `get_standings`, `slow_requests`). Плюс отдельный прямой потребитель — `backend/apps/ingest/alerts.py` вызывает `httpx.post(...)` напрямую (см. пункт 2). Итого `httpx` импортируется в рантайме в двух местах под `apps/`, не только в `backend/scripts/` и `backend/tests/`. Перенос в `base.txt` оправдан полностью, оговорка этапа 1 закрыта.

Версия та же (`0.28.*`), диапазона не поменяли. Разъезда версий по монорепо нет — в `landing/package.json` и Flutter (Flutter в ветке ещё нет) httpx не участвует. Установлено в контейнере `httpx==0.28.1` — совпадает с пином.

Транзитивный вес: `pip show httpx` → `Requires: anyio, certifi, httpcore, idna` — четыре лёгких транзитивных пакета, все обычные для HTTP-стека, ни один не тянет собственных тяжёлых поддеревьев. Лицензия httpx — BSD-3-Clause, транзитивные (anyio MIT, certifi MPL-2.0, httpcore BSD-3, idna BSD-3) — все permissive, совместимы с закрытым коммерческим продуктом.

**2. Отдельный клиент Telegram в `apps/ingest/alerts.py` — не появился ли.**

Не появился. Файл (62 строки) использует уже имеющийся в `base.txt` `httpx` напрямую — `httpx.post(f"{TELEGRAM_API}/bot{token}/sendMessage", ...)`, свой `httpx.HTTPError` перехватывается и не роняет задачу ingest. Никакой библиотеки вида `python-telegram-bot`/`aiogram`/`pyTelegramBotAPI` в манифестах и импортах нет — грепом по `backend/requirements/*.txt` и по коду подтверждено. Докстринг файла прямо ссылается на §11 CLAUDE.md («без зависимости... §11 же запрещает тянуть библиотеку туда, где хватает двадцати») — решение согласовано с правилом репозитория. Находок нет.

**3. `django-celery-beat` — в `INSTALLED_APPS` и рабочий.**

Подтверждено кодом и рантаймом:
- `backend/config/settings/base.py:39` — `"django_celery_beat"` в `INSTALLED_APPS`.
- `backend/requirements/base.txt` — `django-celery-beat==2.8.*`; в контейнере фактически установлен `django-celery-beat==2.8.1` (сверено `pip show` внутри `web`) — манифест и рантайм совпадают, расхождения, из-за которого beat падал ранее на этой неделе, сейчас нет.
- `docker-compose.yml`, сервис `beat`: `celery -A config beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler`.
- Живые логи `docker compose logs beat` показывают штатную работу: `Scheduler: Sending due task ingest: календарь и статусы (ingest.sync_matches)`, `...sync_standings`, `...sync_live_matches` — расписание реально тикает через `DatabaseScheduler`.
- Отдельно замечен один инцидент в логах: `psycopg.errors.AdminShutdown: terminating connection due to administrator command` (12:19:51) — разовый обрыв соединения с Postgres (похоже на рестарт/переподключение БД в этом сеансе), после которого beat сам восстановился и продолжил слать задачи (12:20:21 и далее). Это не расхождение манифеста/настроек и не проблема зависимости — вне области deps-audit; если повторяется стабильно, стоит завести отдельно как ops/pro-review находку, не как deps-находку.

Раздел манифеста правильный: `django-celery-beat` в `base.txt` (нужен в проде для планировщика), не в `dev.txt`. Находок нет.

## Побочные проверки

- Скан импортов по всем новым/изменённым `.py`-файлам PR (`aggregation.py`, `alerts.py`, `tasks.py`, `backfill_season.py`, `setup_ingest_schedule.py`, `kff/client.py`, `kff/parsers.py`, `kff/provider.py`, `kff/rsc.py`, `verify_round.py`, `audit_event_types.py`, тесты) — сторонние пакеты только `httpx` и `respx`, оба задекларированы. Скрытых незадекларированных зависимостей не найдено.
- `.env.example` (новый файл) — только имена переменных с пустыми/дефолтными значениями (`TELEGRAM_ALERT_BOT_TOKEN=`, `SENTRY_DSN=`, `SMS_API_KEY=` и т.д.), секретов не закоммичено — соответствует §11.
- `sentry-sdk` (`base.txt`) и `pytest-cov` (`dev.txt`) в этом PR не менялись (не входят в диф манифеста), `.init()`/`--cov` по-прежнему нигде не вызываются — статус с этапа 1/W1 не изменился, адресуется на неделе 8 по `STAGES.md`, действий сейчас не требуется.
- Собственный HTTP-клиент/кеш/предохранитель (`KffClient`) не тянет доп. пакетов — троттлинг и circuit breaker реализованы вручную на `time.sleep`/cache-ключах, кеш — штатный `django.core.cache` (Redis-бэкенд уже был в `base.txt`), `tenacity`/`backoff`/`circuitbreaker`/`django-redis` не появились.
- `landing/package.json`, `docker-compose.yml` (кроме уже учтённого сервиса `beat`, который не новый), `backend/Dockerfile` — без изменений в этом PR, не в области.

## Итог

Зависимостей добавлено за весь PR: 0 новых пакетов, 1 перенос раздела (`httpx`: `dev.txt` → `base.txt`, без изменения версии). Оправдано: 1 из 1 — на финальном срезе подтверждено реальным вызовом из `ScraperProvider` и из `apps/ingest/alerts.py`, оговорка этапа 1 («провайдер ещё не вызывает клиента») закрыта. Дельта веса прод-образа: не растёт — httpx и раньше ставился в образ как часть `dev.txt` (дефолтный `ARG REQUIREMENTS`), перенос в `base.txt` состав пакетов в образе не меняет, добавляет только явную декларацию для гипотетической сборки на чистом `base.txt`. Ассетов новых нет, бинарных файлов не добавлено.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| — | — | Находок нет | — | — |

Всё чисто: httpx-перенос оправдан и подтверждён рантайм-вызовами, отдельного Telegram-клиента не появилось (алерты идут через уже имеющийся httpx), `django-celery-beat` в `INSTALLED_APPS`, версия манифеста совпадает с установленной в контейнере, планировщик реально тикает по логам. Разовый `AdminShutdown` в логах beat — не дефект зависимостей, вне области этого чекера.
