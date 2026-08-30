# Deps audit — QFL-W4, этап 3

База сравнения: `git diff c1e5225 -- backend/ docs/ .env.example` (рабочее дерево, не закоммичено).

## Область изменений манифестов и ассетов

- `backend/pyproject.toml` — единственный тронутый манифест. Диф:
  ```
  -module = ["apps.ingest.tasks"]
  +module = ["apps.ingest.tasks", "apps.fantasy.tasks"]
  ```
  (в блоке `[[tool.mypy.overrides]]` с `disallow_untyped_decorators = false`).
- `backend/requirements/base.txt`, `backend/requirements/dev.txt` — **не менялись** (`git diff` пустой).
- Новых бинарных файлов/ассетов во всём дифе (`backend/`, `docs/`, `.env.example`) нет; новые файлы этапа — только `.py` (management-команда, миграция, `recalculation.py`, `tasks.py`, тесты).

## Проверка заявки автора

Заявка: pyproject правится только ради расширения существующего mypy-override на `apps.fantasy.tasks`, новых зависимостей нет.

- **Подтверждено эмпирически, не по памяти.** Временно откатил `module` до `["apps.ingest.tasks"]` и прогнал `docker compose exec -T web mypy apps/fantasy/tasks.py`: 2 ошибки `Untyped decorator makes function "..." untyped [misc]` на обоих `@shared_task` в новом файле. Вернул конфиг — `diff` с рабочим деревом снова пустой, `mypy .` полным прогоном — `Success: no issues found in 111 source files`. Override реально нужен, не декоративен.
- **Прецедент в репо, не новое решение.** Такой же override уже стоял для `apps.ingest.tasks` (тот же комментарий про отсутствие стабов у celery, тот же `disallow_untyped_decorators = false`). Расширение списка модулей — применение уже принятого паттерна к структурно идентичному случаю (Celery `shared_task` без стабов), а не новое исключение.
- **Косвенные зависимости уже закрыты.** Новый `backend/apps/fantasy/management/commands/setup_fantasy_schedule.py` импортирует `django_celery_beat.models` — пакет уже в `base.txt` (`django-celery-beat==2.8.*`) и уже в `ignore_missing_imports` (`module = ["celery.*", "django_celery_beat.*"]`), новых стабов/пакетов не требует. Файл — копия по духу существующего `apps/ingest/management/commands/setup_ingest_schedule.py`.
- **Новых зависимостей нет вообще** — ни в `requirements/*.txt`, ни транзитивно (импорты новых файлов — только `django`, `celery`, свои модули `apps.fantasy.*` / `apps.matches.models`).

## Оценка альтернативы (типизированная обёртка вместо расширения исключения)

Не следовало. Типизированная обёртка вокруг `shared_task` (свой `Callable`-wrapper с явной аннотацией) решила бы задачу локально для `apps.fantasy.tasks`, но в репозитории уже есть одна и та же проблема, решённая через module-override для `apps.ingest.tasks`. Если бы `apps.fantasy.tasks` получил другое решение (обёртку), в кодовой базе появились бы два разных способа обходить одну и ту же дыру в стабах celery — это расхождение конвенций дороже одной лишней строки в `[[tool.mypy.overrides]]`. Расширение существующего override — более дешёвый и консистентный путь, полностью в духе комментария в pyproject («ровно одно правило и ровно здесь»).

Единственная находка — комментарий над override устарел текстуально: «чтобы не тянуть celery-types ради **одного** модуля» — теперь список содержит два модуля. Смысл не искажён (per-module исключение осталось узким, не глобальным), но формулировка расходится с фактом.

## Итог

Зависимостей добавлено: **0** (пакетных манифестов, кроме `pyproject.toml` mypy-конфига, диф не трогает). Оправдано: не применимо — новых зависимостей нет. Дельта веса бандла/образа: 0.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| 1 | `backend/pyproject.toml`, комментарий над `[[tool.mypy.overrides]]` (строка near `disallow_untyped_decorators`) | Текст «ради одного модуля» больше не соответствует факту — модулей в списке два (`apps.ingest.tasks`, `apps.fantasy.tasks`) | Поправить формулировку на «ради модулей без стабов celery» или перечислить оба явно | low |

Всё остальное чисто: новых зависимостей нет, requirements не тронуты, новых бинарных файлов/ассетов нет, mypy-override эмпирически необходим и является правильным (не альтернативным) решением.
