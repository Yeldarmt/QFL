# Deps audit — этап 3 (Бэкапы Postgres)

## Область

Изменения манифестов:
- `backend/Dockerfile` — системные пакеты (postgresql-client-16, ca-certificates, curl)
- `.github/workflows/backend.yml` — установка postgresql-client-16 на ubuntu-latest
- `backend/pyproject.toml` — mypy.overrides для boto3

Новые файлы: `backend/apps/backups/` (модуль с тестами), `backend/tests/test_backups.py`.

## Новые зависимости

| Пакет | Раздел | Использование | Находки |
|-------|--------|----------------|---------|
| `postgresql-client-16` | системная | `pg_dump`/`pg_restore` в `apps/backups/postgres.py`, тестах | Оправданно (версия совпадает с postgres:16-alpine); из PGDG репозитория с проверкой подписи (ACCC4CF8, signed-by) — верно |
| `ca-certificates` | системная | HTTPS в runtime (httpx, boto3) | Может быть уже в python:3.12-slim; явная установка не вредит |
| `curl` | системная | Скачивание GPG ключа PGDG (однократно при сборке) | **MEDIUM**: не используется в runtime — удалить после скачивания ключа (экономит ~3-5 МБ образа) |
| `boto3` (не новый) | python dependencies | S3BackupStorage в `apps/backups/storage.py` | Уже в requirements/base.txt (строка 27); mypy-override с `ignore_missing_imports` оправдано (boto3 без py.typed; избежать boto3-stubs для 3 вызовов) |

## Проверка mypy-override

Добавлен `[[tool.mypy.overrides]]` для `boto3.*`, `boto3`, `botocore.*` с `ignore_missing_imports = true`:
- **Обоснование**: boto3 не имеет маркера `py.typed`, поэтому mypy не может вывести типы. boto3-stubs — отдельная зависимость (не стоит тянуть для трёх вызовов в storage.py); сам клиент объявлен `Any` в коде (§11).
- **Код**: `apps/backups/storage.py:41` — `self._client: Any = boto3.client(...)`.

Также добавлен модуль `apps.backups.tasks` к существующему `celery` override для `disallow_untyped_decorators = false` — корректно.

## Проверка .github/workflows/backend.yml

```yaml
- run: sudo apt-get update && sudo apt-get install -y --no-install-recommends postgresql-client-16
```

**Вопрос**: postgresql-client-16 доступен в ubuntu-latest (Ubuntu 24.04) в PGDG репозитории?
- ubuntu-latest поставляет postgresql-client-17 в стандартном репо.
- postgresql-client-16 требует добавления PGDG репо на CI-агенте.
- **MEDIUM**: В Dockerfile это решено (добавляется PGDG репо), но в CI-workflow нет. Workflow установит версию из стандартного репо или упадёт, если 16 не найдена. Нужно добавить аналог PGDG для ubuntu-latest в workflow (или скачать портативный pg_dump/pg_restore).

## Размер образа

Текущий `qfl-web-prod:latest`: ~276 МБ (263 МБ сжато). Добавлены:
- `postgresql-client-16`: ~10-15 МБ (исполняемые файлы)
- `ca-certificates`: ~100 КБ (уже может быть в базовом образе)
- `curl`: ~3-5 МБ (может быть удалён)

**Рекомендация**: удалить curl после скачивания ключа — сэкономит ~3-5 МБ.

## Итого

| Метрика | Результат |
|---------|-----------|
| Добавлено системных пакетов | 3 (postgresql-client-16, ca-certificates, curl) |
| Из них оправданы | 2 (postgresql-client-16, ca-certificates) |
| Python-зависимостей добавлено | 0 (boto3 уже был; mypy-override на существующей) |
| Критические находки | 1 |

## Находки

| # | Пакет | Что не так | Чем заменить / куда перенести | Severity |
|---|-------|-----------|-------------------------------|----------|
| 1 | curl | Не используется в runtime приложения, нужна только для скачивания GPG ключа PGDG при сборке | Удалить из первого apt install (или поместить в отдельный слой с последующим удалением); оставляет ~3-5 МБ балласта в образе | MEDIUM |
| 2 | postgresql-client-16 (CI) | Workflow не добавляет PGDG репозиторий; версия из ubuntu-latest (17) не совпадает с postgres:16 | Добавить установку PGDG репо на CI-агенте перед apt install postgresql-client-16 (как в Dockerfile) или использовать портативный pg_dump/pg_restore | MEDIUM |

---

**Вывод**: Основные зависимости (postgresql-client-16, ca-certificates) оправданы. Две находки по оптимизации: удалить curl из runtime, добавить PGDG в CI-workflow.
