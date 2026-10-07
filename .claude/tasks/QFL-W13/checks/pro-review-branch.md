# pro-review whole-branch — QFL-W13

whole-branch: merge-base origin/main@86184c5..HEAD@7a7c460, 11 коммитов, 47 файлов вне `.claude` (+3696/−301).
Рабочее дерево = HEAD по коду (изменён только `.claude/tasks/QFL-W13/STAGES.md`).

## Прогоны по HEAD (контейнер `web`)
- `ruff check . && ruff format --check .` — 0 ошибок, 265 файлов.
- `mypy .` (strict) — 0 ошибок, 265 файлов.
- `pytest` — 1130 собрано, 1129 passed, 1 failed: `test_fantasy_phases::test_setup_command_refuses_to_cover_a_hand_made_phase`.
  Это известное падение на границе месяца, к ветке не относится (журнал, implement этапов 3 и 4).
  Первый прогон дал 14 ERROR в `test_accounts_telegram`/`test_api_auth_contract`. Причина — параллельный
  прогон другого чекера на той же тестовой базе. Повторный прогон этих файлов и всего набора — зелёный.
- В образе `pg_dump` 16.15 (PGDG), сервер — `postgres:16`.

## Находки

### 🟠 Major

**[major] backend/config/settings/base.py:415-421 (+ config/sentry.py:124) — токен бота Telegram всё ещё уходит в Sentry, через крошку `httplib` от HttpxIntegration (AC-этапа 4: —, §7/§11 секреты)**
- Проблема. Комментарий фикса d6ef6fe утверждает, что уровень логгера `httpx` закрывает утечку «в хлебные
  крошки Sentry». Это не так. Пакет sentry-sdk 2.71.0, `sentry_sdk/integrations/httpx.py`, автоматически
  подключает `HttpxIntegration`. На каждый `Client.send` она вызывает `add_http_breadcrumb` с
  `data["url"] = parse_url(str(request.url), sanitize=False).url`. Это полный путь
  `https://api.telegram.org/bot<TOKEN>/sendMessage`, и от уровня логгера он не зависит. Почему крошку ничто не чистит:
  `drop_secret_logs` отбрасывает только категории `apps.accounts.sms*`/`apps.devices.push.console`,
  а `_scrub` маскирует значения по имени ключа (`url` не секретный).
- Сценарий. Ветка добавила путь «алерт, затем raise»: `apps/backups/services.py:175-181`
  (`create_backup`) и `:250-257` (`verify_latest_backup`). Пусть бэкап упал, `SENTRY_DSN` задан, Telegram настроен.
  `send_alert` делает POST и оставляет крошку с токеном. Затем `raise`, CeleryIntegration ловит
  исключение задачи, и событие уходит в Sentry с этой крошкой. Боевой токен оказывается в стороннем сервисе вне РК.
- Фикс. В `before_breadcrumb` (`config/sentry.py::drop_secret_logs`) для `category == "httplib"` маскировать
  сегмент `/bot<...>/` в `data["url"]`. Можно и выбрасывать такие крошки целиком при URL на `api.telegram.org`. Плюс тест в
  `tests/test_sentry_scrub.py`, плюс поправить комментарий в `base.py`. При включённом трейсинге то же
  самое касается имени span (`"POST <url>"`), поэтому то же правило — в `before_send_transaction`.

### 🟡 Minor

**[minor] backend/apps/monitoring/fantasy_audit.py:246-264 — `_confirmed` по-прежнему «прочитать, потом записать». Это тот же класс гонки, что 9a8303f починил в `queue.py` (AC-3/AC-5 этапа 4)**
- Сценарий. Воркер простаивает дольше 30 мин, а beat тем временем копит в брокере 2 и больше
  `monitoring.audit_fantasy_data`. Перед простоем последний проход записал `pending=S`. После подъёма
  два процесса prefork берут задачи одновременно. Оба читают `pending == S`, оба возвращают True, и чат получает
  два одинаковых «очки расходятся» / «неполные данные».
- Фикс. Самый дешёвый — `expire_seconds=14*60` у записи `audit_fantasy_data` в
  `setup_monitoring_schedule.py`: устаревшие проходы не копятся, и на паузе повтора это ничего не меняет.
  Зонду очереди `expires` не ставить: ему как раз нужно опаздывать. Вариант — `cache.add`-замок на время прохода.

**[minor] deploy/README.md:111-146 + Makefile — рецепт «Первый разворот» не заводит расписание ingest и фэнтези**
- После шагов README у beat на бою есть только задачи `backups.*` и `monitoring.*`. В Makefile нет
  `deploy-*` для `setup_ingest_schedule`/`setup_fantasy_schedule`, а в README они не упомянуты вовсе.
  Получается, что сервер, поднятый строго по рецепту, не синхронизирует данные и не пересчитывает туры. При этом
  мониторинг этапа 4 сверяет движок, который на таком сервере не работает. Для этапов 1–4 не блокирует, но этап 5
  стартует ровно с этого.
- Фикс. Цель `deploy-schedule` (ingest + fantasy) и строка в «Первом развороте». Либо явная пометка в README, что это
  шаг этапа 5/W14.

**[minor] Дедуп: четвёртая и пятая копии цикла «get_or_create Schedule + update_or_create PeriodicTask»**
- `apps/monitoring/management/commands/setup_monitoring_schedule.py:27-36` — почти дословная копия
  `apps/ingest/management/commands/setup_ingest_schedule.py`. `setup_backup_schedule.py:55-59` повторяет
  тот же `update_or_create`. Вместе с `setup_fantasy_schedule` таких копий теперь четыре.
- Фикс. Общий хелпер, например `config/schedule.py::upsert_periodic_task(name, task, *, interval=None, crontab=None)`,
  и команды зовут его. Не блокер: паттерн «команда на приложение» сохраняется.

### ⚪ Nit

**[nit] deploy/README.md:142-145** — комментарий после `deploy-backup-schedule`/`deploy-monitoring-schedule`
советует обходить проверки «`manage.py migrate`/`collectstatic` напрямую с `--skip-checks`». При этом сами
schedule-команды стоят строкой выше и падают так же. Обход для них описан только ниже, в разделах этапов 3/4 (`:298-304`, `:386-390`).
Стоит перечислить все четыре команды в одном месте.

**[nit] backend/apps/monitoring/alerts.py:23-27** — `send_alert(source, kind, ...)` — чистый проброс с той же
сигнатурой, что у `send_telegram_alert`. У ingest и backups обёртка хотя бы фиксирует `SOURCE`. Здесь её можно убрать или
разбить на `send_queue_alert`/`send_fantasy_alert`. Вкусовщина.

## Проверено и чисто (cross-stage)
- Три модуля `alerts.py` (ingest/backups/monitoring) — один канал `config/alerts.py`, второго канала доставки нет.
  Перечни поводов не пересекаются.
- Guards: `refuse_missing_media_storage`/`refuse_missing_backup_storage` → общий `refuse_incomplete_s3`.
  `S3BackupStorage.from_settings` переиспользует тот же гейт, дублей нет. `guards.py` не импортирует `apps.*`.
- Сигнал `before_task_publish` подключается во всех процессах: `config/__init__.py` импортирует `config.celery`.
- `queue.py`: `cache.add`/`cache.delete` атомарны, потому что CACHES — RedisCache, общий для всех процессов (`base.py:108`).
- prod-топология: `env_file: !override .env.prod`, свой том `pgdata_prod`, свои имена образов. Postgres берёт
  `POSTGRES_*` интерполяцией из `--env-file .env.prod`. В worker/beat-образе есть `postgresql-client-16`.
- nginx: `X-Forwarded-For $remote_addr` + realip только по диапазонам CF ↔ `QFL_NUM_PROXIES=1` ↔
  `SECURE_PROXY_SSL_HEADER`. Петли 301 нет, 80 → 443.
- Секреты: `.env.prod` и `deploy/certs/` — в `.gitignore`. В `.env.prod.example`/`.env.example` значения пустые.
- Конвенции: комментарии по-русски, без TODO/FIXME. Вьюх DRF ветка не трогает. Сериализаторы/OpenAPI не менялись,
  поэтому `gen-api` не нужен. `independent_scoring` не импортирует ни движок, ни Django.
- README ↔ Makefile: все `make deploy-*` из README существуют. Имя образа `qfl-web-prod` (`README:357`) совпадает с
  `docker-compose.prod.yml:49`. В рецепте AC-3 этапа 4 поля `round__status='provisional'`/`points` существуют.

Отброшено при перепроверке: 4.
1. Lag-алерт при `verify_backup` — при concurrency ≥ 2 второй процесс свободен, а прод по §7 — 4 vCPU.
2. httpx на WARNING гасит INFO-логи ingest — так задумано, ошибки и предупреждения остаются.
3. `.env.prod.example` без `QFL_QUEUE_LAG_*`/`QFL_BACKUP_KEEP_*` — по README они необязательны, есть умолчания.
4. Таймаут 1 ч против visibility_timeout — уже отклонено на этапе 3, на стенде недостижимо.

## Критерии приёмки
Этап 1 (без ID):
- E1 «guards без дыр, без DEBUG» — PASS: `prod.py:12` `DEBUG=False`, гейты `prod.py:24-34`; тесты старта
  `test_accounts_sms_provider.py:198-242` зелёные.
- E1 «файл в хранилище, а не в ФС» — PASS по коду: `prod.py:48-61` S3Boto3Storage (live — в журнале, user-review).
- E1 «миграции отдельным шагом» — PASS: `docker-compose.prod.yml:55` `command: gunicorn`, `Makefile:122` `deploy-migrate`.

Этап 2:
- AC-2.1 — PASS локально: `deploy/nginx/qfl.conf:13,50` + `cloudflare-realip.conf` (`real_ip_header CF-Connecting-IP`). Live вынесен.
- AC-2.2 — не проверено (только край Cloudflare). Рецепт: `deploy/README.md:205-210,264-268`.
- AC-2.3 — не проверено (только край Cloudflare). Рецепт: `deploy/README.md:211-219,270-274`.
- AC-2.4 — PASS локально: `qfl.conf:17-21` (80 → 301 https), `qfl.conf:53` + `prod.py:15`. Live вынесен.

Этап 3:
- AC-3.1 — PASS: `apps/backups/services.py:169-170` (дамп + манифест в `daily/`), `:156` (пустой дамп → ошибка).
- AC-3.2 — PASS: `services.py:175-181` (алерт `backup` + raise).
- AC-3.3 — PASS: `services.py:242-257`, `postgres.py:148-157` (DROP в finally).
- AC-3.4 — PASS: `services.py:298-307` (порог `QFL_BACKUP_STALE_HOURS=26`, `base.py:203`).
- AC-3.5 — PASS: `services.py:111-133` (`max(daily,1)` — последний не удаляется), пара удаляется в `:211-217`.
- AC-3.6 — не проверено мной (live). Рецепт `deploy/README.md:332-368`, журнал user-review — OK.

Этап 4:
- AC-4.1 — PASS: `apps/monitoring/queue.py:54-65`, `config/celery.py:20-29`, расписание 1 мин — `setup_monitoring_schedule.py:18`.
- AC-4.2 — PASS: `queue.py:56` (`cache.add` TTL 30 мин), `:67-75` (`recovered` один раз).
- AC-4.3 — PASS с оговоркой (minor про гонку): `fantasy_audit.py:116-171`, `:246-264`.
- AC-4.4 — PASS: тесты `tests/test_monitoring.py` зелёные (0 расхождений на фикстурном туре).
- AC-4.5 — PASS: `fantasy_audit.py:174-190`, `:225-243` (матч один раз за проход).
- AC-4.6 — PASS: `config/alerts.py:52-54` (без токена → False, без исключения).

## Вердикт
**Request changes** — из-за одного major: утечка токена бота в Sentry через крошку HttpxIntegration. Фикс в
`before_breadcrumb` — около 10 строк и тест. Остальное — minor/nit, можно отдельным коммитом или в бэклог.
Сделано хорошо: гейты собраны в один `refuse_incomplete_s3`; дамп и подсчёт строк идут под одним снапшотом;
у Redis-операций зонда очереди атомарность настоящая; README сверен с Makefile и compose.
Что проверено: весь диф ветки 86184c5..HEAD (47 файлов), изменённые файлы прочитаны целиком; ruff/mypy/pytest по HEAD;
API sentry-sdk 2.71.0 сверено по установленному пакету; согласованность README/Makefile/compose/nginx/settings.
