# QFL-W13 — task-converge (код на HEAD 0a5aaf2 против намерения задачи)

Вердикт: **сошлось**. Находок типов missing / partial / contradicts / unrequested — 0.
STAGES.md не менялся (догон не нужен).

Метрики: критериев проверено 19 (этап 1 — 3, этап 2 — 4, этап 3 — 6, этап 4 — 6; 2 критерия этапа 5 не проверялись — blocked осознанно), решений 17, находок 0
(missing 0 / partial 0 / contradicts 0 / unrequested 0), «проверяет человек» — 9.

## Что проверено и чем

| Намерение | Что в коде (HEAD) |
|---|---|
| Этап 1: прод-профиль поверх dev, nginx, SeaweedFS, отдельные имена образов/томов, `!override` | `docker-compose.prod.yml`: `qfl-*-prod`, `pgdata_prod`, `env_file: !override`, `restart: unless-stopped`, образы nginx/seaweedfs закреплены тегом+дайджестом (решение финальных проверок) |
| Этап 1: STORAGES на S3, гейты старта | `config/settings/prod.py` (`S3Boto3Storage`, path-style), `guards.py` (`refuse_missing_media_storage`, `refuse_missing_backup_storage`, общий `refuse_incomplete_s3`), тест-фикстура `production_storage` |
| Этап 1: миграции отдельным шагом | `Makefile` `deploy-migrate`/`deploy-collectstatic`; `CMD` Dockerfile — gunicorn; `deploy-schedule` добавлен (решение 2026-10-07) |
| Этап 1: `.env.prod.example`, `.env.prod` в gitignore | `.env.prod.example` есть; `.gitignore`: `.env.prod`, `.env.prod.*`, `!.env.prod.example`, `deploy/certs/`, `deploy/secrets/` |
| Решение 2026-10-07: ключи вне образа | `backend/.dockerignore` (service-account, `.env*`, `media/`); монтирование `./deploy/secrets:/run/secrets:ro` в web и worker; `QFL_FCM_CREDENTIALS_FILE=/run/secrets/...` |
| Решение 2026-10-07: токен бота в Sentry | `config/sentry.py`: `SECRET_VALUE_PATTERNS`, `access_key`/`dsn` в корнях, `drop_secret_logs`; `tests/test_sentry_scrub.py::test_bot_token_never_reaches_sentry` и др.; `config/settings/base.py` логгер `httpx` = WARNING |
| Этап 2: Full (strict) + Origin CA, 80 только редирект | `deploy/nginx/qfl.conf` (443 ssl, `origin.pem/key` из `deploy/certs/`, 80 → 301) |
| Этап 2: realip только от CF, один `$remote_addr` в XFF, `NUM_PROXIES=1` | `cloudflare-realip.conf` (22 `set_real_ip_from`, `real_ip_header CF-Connecting-IP`), `proxy_set_header X-Forwarded-For $remote_addr`, `.env.prod.example` `QFL_NUM_PROXIES=1` |
| Этап 2: кеш `/static/`, bypass `/api/`, один rate-limit, без Under Attack/Bot Fight, firewall — рецептом | `deploy/README.md` «Cloudflare (этап 2)» шаги 5–7, `Cache-Control: public, immutable` в nginx; `make deploy-cf-ips` + `update-cloudflare-ips.sh` |
| Этап 3: `pg_dump -Fc` под снапшотом + манифест, `qfl-backups/daily/`, алерты, ротация 7+4, свежесть 26 ч, проверка восстановления в `qfl_restore_check` | `apps/backups/{postgres,services,storage,tasks,alerts}.py`, настройки `QFL_BACKUP_*` (7/4/26/`qfl_restore_check`), `setup_backup_schedule` (04:00 Алматы, вс 05:00, каждые 6 ч), команды `create_backup`/`verify_backup` с `requires_system_checks = ()`, `postgresql-client-16` в Dockerfile и CI, 26 тестов в `tests/test_backups.py` (AC-1…AC-5 + расписание) |
| Этап 4: зонд очереди (заголовок через `before_task_publish`), порог 2 мин, повтор 30 мин, «восстановилась», атомарный SET NX | `config/celery.py::stamp_sent_at`, `apps/monitoring/queue.py` (`cache.add`/`cache.delete`), настройки `QFL_QUEUE_LAG_*`, тесты (flap, несколько процессов, без заголовка) |
| Этап 4: независимый счёт перенесён без изменения логики, движок не импортируется | `apps/monitoring/independent_scoring.py` импортирует только `dataclasses`/`typing`; `scripts/verify_fantasy_round.py` и `tests/test_fantasy_verification.py` импортируют оттуда |
| Этап 4: AC-3/AC-5 алерт на втором одинаковом проходе, тот же набор не повторяется, сброс при исчезновении | `fantasy_audit._confirmed`, `audit_round_points` (пропуск туров `final` и с идущим матчем), `match_problems` (только `finished`, составы + голы ≠ счёт, автоголы, отменённые), расписание 15 мин с `expire_seconds=14*60` |
| Этап 4: AC-4/AC-6 | тест «движок = независимый счёт на сыгранном туре», `test_match_audit_runs_without_telegram`; `send_telegram_alert` без токена не падает |
| Граница: SMS-провайдер и этап 5 вне недели | боевого адаптера SMS нет (`QFL_SMS_PROVIDER=console` + гейт), `QFL_DATA_PROVIDER=mock` в `.env.prod.example`; кода этапа 5 нет, как и ожидалось |
| Граница: нет алерта «воркер мёртв», нагрузочного тестирования, Terraform | не найдено ни в `apps/`, ни в `deploy/` |

`unrequested`: живой код без требования не найден — всё новое прослеживается к этапам 1–4 или к зафиксированным
решениям журнала (гейт хранилища бэкапов, `refuse_incomplete_s3`, `deploy-schedule`, `.dockerignore`, лимиты томов
SeaweedFS, swap-раздел README — все с причиной в журнале). Медиа-хранилище S3 без потребителя — требование этапа 1
(AC-2), а не расширение скоупа.

## Под вопросом (не находки)

- Этап 2, «Firewall VPS: 80/443 только с диапазонов Cloudflare» против рецепта README: правило GCP открывает только
  `tcp:443` и только IPv4-диапазоны CF, тег `http-server` снимается (80 закрыт совсем). Сознательно строже по 80
  (Full strict на 80 не ходит), но IPv6-диапазоны из `cloudflare-realip.conf` в рецепте firewall не учтены. Подтвердить,
  что IPv6 на стенде/бое не публикуется. Не оформляю как partial: формулировка критерия AC-1…AC-4 этого не требует.
- Этап 1: «ресурсные лимиты контейнеров» — явно «не заведены» в самом этапе; не расхождение, но на 1 ГБ RAM риск
  уже наблюдался (swap задокументирован).

## Проверяет человек (`[live: user-side]`, `⏳`, вынесено решением)

- Этап 2 AC-1…AC-4 живьём через домен (`qflkz.eu.org`) — вынесено в тикет закрытого теста (решение 2026-10-07);
  AC-2 (`cf-cache-status`) и AC-3 (429 от CF) проверяемы только на краю Cloudflare.
- Этап 1 AC-1…AC-3 на боевом VPS в Казахстане (на тестовом GCP подтверждены).
- Этап 5: AC «пересчёт тура сходится с независимой сверкой на боевом ingest» и «алерты и бэкапы на реальных данных» —
  blocked осознанно, переносится в W14 (гейты: 403 kffleague.kz, права на медиа).
- metrics-guard: базлайн времени деплоя/отклика не снят (`[~]` в финальных проверках).
- Этап 4 AC-3/AC-5 на VPS не гонялись (стенд пуст) — локальная проверка засчитана пользователем.

## Не проверялось (вне роли)

`ruff`/`mypy`/`pytest` не запускались (это зона чекеров этапа); известное падение
`test_fantasy_phases` на границе месяца описано в журнале и TEST-PLAN.
Незавершён только пункт «wrapup → PR.md» финальных проверок (PR.md есть как неотслеживаемый файл) — процессный, не кодовый.
