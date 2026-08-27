# Feature map: фундамент бэкенда и аудит данных kffleague.kz (QFL-W1)
Дата: 2026-08-27  Репо: QPL (монорепо: `backend/`, `landing/`, `mobile/`, `docs/`)

## Как работает сейчас

Проект greenfield: до этой задачи кода не было, весь репозиторий — два коммита (`4c21787`,
`1d42926`), заложенных как подготовка к пайплайну. Существует **работающий скелет без
предметной логики**: Django поднимается, отдаёт админку и Swagger, Celery worker и beat
живут, Postgres и Redis подключены, CI гоняет четыре проверки. Ни одной модели, ни одного
эндпоинта, ни одного провайдера данных пока нет — все восемь Django-приложений созданы
пустыми заготовками (`models.py` нулевого размера).

Значит для W1 «переиспользовать» нечего в предметном смысле, но есть готовая **обвязка**,
которую задача обязана взять как есть и не переписывать: раскладка приложений, разделение
настроек, env-контракт, окружение и качество-гейты.

## Точки входа

| Контекст | Роут/экран | Файлы |
|---|---|---|
| backend | `/admin/` | `backend/config/urls.py:6` |
| backend | `/api/v1/` — пустой роутер, точка роста всех эндпоинтов | `backend/config/api_urls.py:5`, подключение `backend/config/urls.py:7` |
| backend | `/api/schema/` — OpenAPI 3.1, источник правды контракта | `backend/config/urls.py:8`, настройки `backend/config/settings/base.py:148` |
| backend | `/api/docs/` — Swagger UI (проверено: 200) | `backend/config/urls.py:9` |
| landing | `/` — дефолтная страница Nuxt-шаблона, контента нет | `landing/app.vue`, `landing/nuxt.config.ts` |
| mobile | нет | `mobile/README.md` — только инструкция создания на W3 |

## Архитектура данных

**Модели:** нет. Все восемь `models.py` пустые — `backend/apps/{accounts,catalog,matches,standings,devices,providers,ingest,fantasy}/models.py`.
Ни одной миграции приложений (в `migrations/` только `__init__.py`); применены 37 системных миграций Django + `django_celery_beat`.

**Провайдеры данных:** абстракции `DataProvider` (§5.1 ТЗ) **не существует**. `backend/apps/providers/`
содержит только `apps.py:1-6`. Точка выбора провайдера уже проброшена в настройки:
`QFL_DATA_PROVIDER` (`backend/config/settings/base.py:152`, дефолт `mock`), env-контракт — `.env.example`.
Значение читается, но никем не используется — потребителя нужно написать в W1.

**Ingest / Celery:** `config/celery.py:1-9` — приложение `qfl` с `autodiscover_tasks()`, брокер и
backend из env (`base.py:101`). Ни одной задачи (`tasks.py` нет ни в одном приложении), расписания
из §6.4 нет; `beat` работает на `DatabaseScheduler` (`docker-compose.yml:59`), то есть расписание
будет жить в БД и правиться из админки.

**API-слой:** DRF настроен (`base.py:130-141`): схема `drf-spectacular`, аутентификация
`simplejwt`, дефолтные права `AllowAny`, **cursor-пагинация** (`base.py:135`), заготовка троттла
`sms_code: 5/hour` (`base.py:139`) — правило объявлено, вьюхи, которая его использует, ещё нет.
Сериализаторов, вьюсетов и роутеров нет.

**Кеш:** Redis подключён как дефолтный кеш (`base.py:96`). TTL-обёрток и кеширования
`/matches/live/` (§6.3, 10 сек) нет — писать в W2.

**Локализация:** `LANGUAGE_CODE = "kk"` и три языка (`base.py:115-118`), `LocaleMiddleware`
включён, `TIME_ZONE = Asia/Almaty`. Полей `name_kk/ru/en` пока нет — они появятся вместе с моделями.

**Feature flags:** механизма флагов в проекте нет и ТЗ его не требует.

## Матрица контекстов

| Аспект | backend | landing | mobile |
|---|---|---|---|
| Скелет существует | да, поднимается | да, шаблон Nuxt 3.21, `yarn build` зелёный | нет, только README |
| Предметный код | нет | нет | нет |
| Тесты | `backend/tests/test_smoke.py:1-16` (2 passed) | нет | нет |
| Линт/типы | ruff + mypy strict, baseline 0/0 | eslint и vue-tsc не установлены | — |
| CI | `.github/workflows/backend.yml:48-52` — ruff, format, mypy, `makemigrations --check`, pytest | `landing.yml` — только `yarn build` | нет |
| Дублирование между контекстами | нет — общего кода пока не существует | | |

Единого скрипта на все контексты нет: проверки прогоняются по контексту, который менял этап
(зафиксировано в `.claude/pipeline.config.md`).

## Внешние источники

Кода обращения к `kffleague.kz` в репозитории **нет** — ни HTTP-клиента, ни фикстур, ни
`docs/data-audit.md`. В образ уже поставлены инструменты под это (`backend/requirements/base.txt`):
`httpx` (запросы) и `selectolax` (парсинг HTML) — если аудит покажет, что данные лежат в
`__NEXT_DATA__` или внутренних API-роутах, `selectolax` окажется лишним и его надо будет
удалить, а не оставлять «на всякий случай» (§11: не добавлять зависимость без нужды).

`docs/openapi.yaml` существует, но пустой (`paths: {}`) — выгружается `make schema`.

## Зоны риска

- **Reverts в истории:** нет, история — два коммита.
- **`selectolax` и `httpx` добавлены до аудита** — deps-audit на закрытии W1 обязан проверить,
  что оба реально используются; неиспользуемый парсер HTML надо снять.
- **`env()` падает на старте при отсутствии переменной** (`base.py:11-17`) — это осознанно
  (лучше громкий отказ, чем тихий дефолт), но означает: любая новая обязательная переменная
  ломает `docker compose up` до тех пор, пока не попадёт в `.env.example` И в CI-env
  (`.github/workflows/backend.yml:25-38`). Обновлять надо три места одновременно.
- **`makemigrations --check` в CI** (`backend.yml:51`): любая модель без миграции валит сборку —
  это желаемое поведение, но про него легко забыть, добавляя поля в W4.
- **`beat` уже один раз падал** на отсутствии `django_celery_beat` в `INSTALLED_APPS`
  (починено в `4c21787`). Урок: пакет в requirements ≠ приложение в настройках; после добавления
  любого Django-пакета проверять `docker compose logs beat` и `logs worker`, а не только `web`.
- **Пустые `models.py` нулевого размера** — `ruff format --check` их пропускает, но первая же
  строка кода в них должна проходить strict-mypy: baseline 0 означает, что послаблений нет.
- **SSR-ловушек и легаси-слоёв нет** — их просто негде взяться.

## Кандидаты на переиспользование (взять как есть, не переписывать)

1. `backend/config/settings/base.py:11-27` — хелперы `env` / `env_bool` / `env_list`. Любая новая
   настройка W1 читается только через них.
2. `backend/config/settings/base.py:152` — `QFL_DATA_PROVIDER`. Фабрика провайдера в W1 обязана
   читать эту настройку, а не свою новую переменную.
3. Раскладка приложений `backend/apps/*` + `label` в `apps.py` — новые модули кладутся внутрь
   существующих восьми приложений, новых Django-приложений W1 не создаёт.
4. `backend/tests/test_smoke.py` + `pytest`-конфиг (`backend/pyproject.toml:41-45`) — тесты W1
   идут туда же, `DJANGO_SETTINGS_MODULE` переопределять не нужно.
5. `Makefile:8-47` — цели `up/migrate/lint/type/test/schema` уже есть; `seed-mock` (`Makefile:26`)
   объявлена и ждёт реализации команды `seed_mock` — именно её пишет W1, менять цель не нужно.
6. `docker-compose.yml:31-65` — сервисы `web/worker/beat`; Celery-задачи W1 подхватятся
   `autodiscover_tasks()` без правки compose.
7. `.env.example` — единственное место для новых переменных; секреты в репо не идут (§11).

## Чего нет и придётся писать с нуля в W1

`providers/base.py` (ABC `DataProvider` + DTO-dataclass'ы + `ProviderCapabilities`),
`MockProvider` с фикстурами сезона-2026, фабрика выбора провайдера по `QFL_DATA_PROVIDER`,
management-команда `seed_mock`, модели справочной части (минимум те, без которых `seed_mock`
не имеет смысла), `docs/data-audit.md` по итогам живой проверки `kffleague.kz`.
