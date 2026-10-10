# pro-review — этап 6, хвост (4db6d8f..HEAD)

Диф: `fcm.py` (`aps.sound`), `test_devices_fcm.py`, `docker-compose.prod.yml` (web `--workers 1 --threads 4`, worker `--concurrency 1`), `deploy/README.md`.
Вердикт: **Approve with comments** — 🔴0 🟠0 🟡2 ⚪2, отброшено при перепроверке 4.

## Находки
- 🟡 `docker-compose.prod.yml` worker `--concurrency 1` — долгая задача (бэкап/verify, пересчёт) блокирует `sync_live_matches` целиком; порог алерта очереди 120 с (`config/settings/base.py:230`). **Оркестратор:** реальна, по замеру не опасна — `create_backup` ~10 с, `verify_backup` ~20 с (VPS 2026-10-10), расписание 04:00/05:00 вне матчей. Кода нет, ограничение — в `deploy/README.md`.
- 🟡 то же — дефолтный `prefetch_multiplier=4` прячет до 4 задач в резерве единственного процесса. **Починено:** `--prefetch-multiplier 1`.
- ⚪ `command` worker повторяет базовый `docker-compose.yml:49` — неизбежно (override заменяет), комментарий есть. Без правки.
- ⚪ `test_devices_fcm.py` — лишняя пустая строка в классе. **Починено:** `ruff format`.

## Отброшено
Потокобезопасность под gthread (соединения thread-local, `CONN_MAX_AGE=60`, токен FCM в Redis, `lru_cache` фикстур только чтение); форма `apns.payload.aps.sound` HTTP v1 корректна, FCM мержит с `aps.alert`; ручной `verify_backup` через `docker exec` слот celery не занимает; `--timeout` при gthread — heartbeat, не длительность запроса.

## PASS
Конвенции CLAUDE.md (`fcm.py:148-156`, комментарии по-русски, контракт не тронут, зависимостей нет); тест звука проверяет оба пуша (`test_devices_fcm.py:216-230`); `docker-compose.prod.yml:61` — синтаксис gunicorn.
