# Feature map: инфраструктура и живой тур (QFL-W13)
Дата: 2026-09-29  Репо: backend (this repo — backend/); нет отдельных webview/adaptive контекстов, задача бэкенд+DevOps

## Как работает сейчас (2–5 предложений)

Всё, что нужно неделе 13, сегодня существует только в **локальном** виде: `docker-compose.yml` в
корне репозитория поднимает `postgres`/`redis`/`web`/`worker`/`beat` для разработки, без `nginx`,
`minio`, TLS, лимитов ресурсов и рестарт-политик. Мониторинг частично готов: Sentry подключается
из `.env` (`config/sentry.py`, скраб ПДн уже покрыт тестами) и есть общий Telegram-канал алертов
(`config/alerts.py`), которым сейчас пользуется только ingest (`apps/ingest/alerts.py`, §11 —
пустые данные/смена структуры/медленный ответ) и доставка пушей (`apps/devices/delivery.py`). VPS,
Cloudflare, бэкапы Postgres, деплой-пайплайн и алерт на задержку Celery-очереди — **ничего из
этого в репозитории не заведено**, git-история подтверждает: ни одного коммита/PR с упоминанием
деплоя, VPS, Cloudflare или бэкапов нет.

## Точки входа

| Платформа | Роут/экран | Файлы |
|---|---|---|
| backend (dev) | контейнеры разработки | `docker-compose.yml:1` (web/worker/beat/postgres/redis, без nginx/minio) |
| backend (prod) | — не существует | нет `docker-compose.prod.yml`, нет `backend/config/settings/prod.py`-инфраструктуры хостинга (settings есть, окружение — нет) |
| CI | quality-гейт | `.github/workflows/backend.yml:1` (ruff/mypy/migrations-check/schema-diff/pytest на `push: main` и PR; шага деплоя нет вовсе) |
| ops-команды | `make` | `Makefile:1` — есть `up/down/logs/migrate/seed-*/schema/gen-api`; `backup`, `deploy`, `restore` — отсутствуют |

## Архитектура данных

- **Мониторинг ошибок**: `backend/config/sentry.py` — `init_sentry(dsn, environment, traces_sample_rate)`, скраб PII (`SECRET_KEY_PARTS`, `SECRET_KEYS`, `SECRET_LOGGER_PREFIXES`), тесты `backend/tests/test_sentry_scrub.py`. Включается пустым `SENTRY_DSN` → тихий выход, `apps/devices/checks.py:SENTRY_NOT_CONFIGURED` только предупреждает.
- **Алерты в Telegram**: `backend/config/alerts.py::send_telegram_alert(source, kind, message, context)` — общий канал, не роняет вызвавшую задачу при сбое доставки. Используется:
  - `backend/apps/ingest/alerts.py` — `AlertKind` (источник недоступен / структура изменилась / пустые данные / медленный ответ / ошибка обработки / дубль события / неразрешённый ассист), §11.
  - `backend/apps/devices/delivery.py` — провал доставки пушей как авария.
  - **Чего нет**: алерта на задержку Celery-очереди и на аномалии в данных фэнтези (§7 требует оба явно) — ни одного `AlertKind`, ни одной задачи, которая мерила бы длину/задержку очереди Celery.
- **Конфиг окружения**: `backend/.env.example` — уже содержит `SENTRY_DSN`, `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE`, `TELEGRAM_ALERT_BOT_TOKEN`, `TELEGRAM_ALERT_CHAT_ID`. Cloudflare/VPS/backup-переменных нет ни одной.
- **Боевые настройки**: `backend/config/settings/prod.py` — `DEBUG=False`, HSTS/SSL-редирект/secure cookies, гарды `refuse_dev_only_sms_provider`/`refuse_dev_only_push_provider` (`backend/config/settings/guards.py`) — процесс не поднимается с dev-заглушками. Хранилище файлов — не тронуто: `MEDIA_ROOT = BASE_DIR / "media"` (`backend/config/settings/base.py:138`), локальная ФС, ни `django-storages`, ни `boto3`, ни minio нигде не упомянуты (grep по `backend/config` и `backend/requirements` — пусто).
- **Живой тур / пересчёт очков**: движок уже работает и не требует правок для инфраструктурной недели — `apps/fantasy/tasks.py` (`recalculate_active_rounds_task` по расписанию, `lock_fantasy_round` раз в минуту, `recalculate_round_points`), сервис `apps/fantasy/recalculation.py`. Регулярность берётся из `django_celery_beat.schedulers:DatabaseScheduler` (`docker-compose.yml:59`), расписание создаётся идемпотентно командой `make schedule` → `manage.py setup_ingest_schedule`.
- **Гейт данных**: внешний источник (kffleague.kz) отвечает 403 боту с середины сентября — деталь в `.claude/pipeline.config.md` (Гейты задачи) и `.claude/tasks/QFL-W8/checks/stage-1-feed-audit.md §5`. Разблокировка не техническая, письмо в КФФ шлёт заказчик. **Это прямой блокер «живого тура» — без разблокировки боевой ingest недели 13 не подключить к реальным данным.**

## Матрица платформ

Мульти-платформенной фичи здесь нет — задача целиком в контексте `backend`/DevOps, `landing` и
`mobile` неделя не трогает (кроме, возможно, `QFL_MIN_APP_VERSION`/force-update, если понадобится
переключить прод-URL — не подтверждено, TODO у планировщика).

| Аспект | backend (единственный контекст) |
|---|---|
| Хостинг | нет — только `docker compose` для разработки |
| TLS/CDN | нет — Cloudflare не подключен |
| Файловое хранилище | локальный `MEDIA_ROOT`, не S3-совместимое |
| Бэкапы | нет — ни скрипта, ни расписания, ни проверки восстановления |
| Алерты | частично — Telegram-канал есть, но не для задержки очереди/аномалий данных фэнтези |
| CI | есть quality-гейт, деплоя в нём нет |

## Webview-бриджи

Не применимо — задача не про клиентские платформы.

## Зоны риска

- **§7 требует бэкапы Postgres «ежедневно, с проверкой восстановления»** — это не однострочная cron-задача: нужен реальный прогон restore на отдельной базе/контейнере, иначе бэкап и есть та самая «резервная копия, которую никто не проверял, пока не понадобилась». Ничего похожего в репозитории нет — писать с нуля.
- **Гейт 403 от источника (см. выше) блокирует именно «живой тур на реальных данных»**, который и есть DoD недели 13/14. Разблокировка не в руках агента — юридический вопрос переписки с КФФ, решает заказчик. При планировании этапов стоит явно развести: «инфраструктура готова и проверена» (не зависит от гейта) vs «живой тур с боевыми данными» (зависит).
- **Медиа-гейт**: `backend/media/mock/` — стендовые логотипы/фото не готовы к публикации (права не получены, `.claude/tasks/QFL-W9/TEST-PLAN.md`). Если «живой тур» подразумевает публичный показ (не только внутренний прогон), это второй блокер того же рода, что и 403.
- **CELERY_BROKER_URL/RESULT_BACKEND — обе базы Redis 0/1** (`backend/.env.example`) — при переносе на VPS стоит сохранить это разделение (комментарий в `.env.example` объясняет, почему `cache.clear()` иначе снесёт очередь).
- **`guards.py` уже отказывает стартовать боевой процесс** с dev-заглушками SMS/push, но НЕ проверяет ничего специфичного для хостинга/бэкапов/Cloudflare — если неделя 13 добавит новые обязательные боевые переменные (напр. S3-креды, если решат вводить minio), стоит продолжить тот же паттерн (`Error` в `guards.py` или `checks.py`), а не полагаться на ручную проверку при деплое.
- **Reverts/история**: `git log --all --grep` по W13/инфраструктуре/VPS/Cloudflare/backup/деплой — пусто. Это не проблемная зона, а чистый лист: рисков регрессии нет, но и переиспользовать в этом репо почти нечего, кроме уже готового мониторинга и alert-канала.

## Кандидаты на переиспользование

- `backend/config/alerts.py::send_telegram_alert` — **готовый канал доставки**, новым видам алертов (задержка Celery-очереди, аномалии данных фэнтези, провал/успех бэкапа) достаточно завести свой `AlertKind`-подобный набор констант и звать эту же функцию с `source="ops"` (или похожим) — паттерн уже задан `apps/ingest/alerts.py`.
- `backend/config/sentry.py` — переносить как есть, менять только `SENTRY_ENVIRONMENT` при деплое; скраб PII уже покрыт тестами, трогать не нужно.
- `backend/config/settings/prod.py` + `backend/config/settings/guards.py` — точка, куда естественно добавить боевые проверки инфраструктуры (S3-креды при переходе на minio, обязательные Cloudflare/VPS переменные), продолжая существующее разделение «Error = дыра/тишина» vs «Warning = слепота» (см. докстроки обоих файлов).
- `django_celery_beat.schedulers:DatabaseScheduler` (уже используется в `beat`) — расписание для задачи мониторинга задержки очереди можно завести тем же способом, что и ingest-расписание (`make schedule` → `setup_ingest_schedule`), не изобретая отдельный механизм.
- `Makefile` — паттерн `## описание` для `help` уже задан; новые цели (`deploy`, `backup`, `restore-check`) естественно добавляются в том же стиле, рядом с `seed-stand`/`schedule`.
- `apps/fantasy/tasks.py` + `apps/fantasy/recalculation.py` — движок «живого тура» полностью готов и не требует изменений; неделя 13 только подключает его к боевому окружению и реальным данным (при снятом гейте 403).
