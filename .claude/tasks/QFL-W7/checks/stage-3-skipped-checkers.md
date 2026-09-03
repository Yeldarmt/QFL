# Этап 3 — чекеры, пропущенные по проверенному признаку

Дата: 2026-09-03. Признак проверялся по дифу (`git diff ab5e981` + список untracked), а не по типу этапа.

| Чекер | Решение | Проверенный признак |
|---|---|---|
| figma-spec / figma-compare | skip | `pipeline.config.md` → `design_source: none`, макетов нет вовсе; плюс этап помечен `logic-only`. Так же закрывались этапы 1 и 2. |
| devtools-verify | skip | Этап не добавил ни одного экрана и ни одного HTTP-эндпоинта: диф — сервисный слой, реестр текстов, миграции и команда. Смотреть в браузере нечего. Заменён живым смоуком оркестратора на дев-базе через `manage.py shell` — `checks/stage-3-smoke.md` (пять сценариев, включая тихие часы, дедуп и склонение). |
| deps-audit | skip | Ни один манифест не тронут: `git status` не показывает `requirements/*.txt`, `pubspec.yaml`, `package.json`, `Dockerfile`. Решение kickoff 5 (свой access-токен вместо `firebase-admin`) как раз и означало ноль новых зависимостей — `PyJWT` и `cryptography` лежат в `requirements/base.txt:10-11` с недели 5. Новых бинарных файлов и ассетов тоже нет. |
| ds-parity | skip | Дизайн-система живёт во Flutter; ни одного файла `mobile/` в дифе, Dart руками не писался. |
| responsiveness / a11y | skip | Нет UI. |

## Что вместо них прогнал оркестратор

- `ruff check` + `ruff format --check` — 0 (194 файла), базлайн 0.
- `mypy .` (strict) — 0, базлайн 0.
- `pytest` — **732 passed** одним чистым прогоном (было 621 до этапа; +111 тестов этапа).
  Первый прогон дал 24 ошибки — это артефакт двух одновременных pytest на одной тестовой БД,
  запущенных оркестратором по невнимательности; чистый повторный прогон зелёный.
- `manage.py makemigrations --check --dry-run` — «No changes detected» (миграции в дифе полны).
- `manage.py migrate --check` и `manage.py check` — без ошибок.
- `make schema` — `docs/openapi.yaml` не изменился, то есть контракт не тронут и `make gen-api`
  этому этапу не нужен (сериализаторы `TeamSerializer` перечисляют поля явно, и новое поле
  `name_kk_genitive` в схему не попало).
