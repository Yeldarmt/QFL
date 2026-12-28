# pro-review (whole-branch) — QFL-closed-test, 2026-10-13

База: merge-base с origin/main `3d7e9ea`..HEAD `0f1ed20`, 225 файлов, +10724/−973, 28 коммитов.

## Прогоны на HEAD (чистое дерево, кроме неотслеживаемого отчёта task-converge)

| Проверка | Результат | Baseline |
|---|---|---|
| `ruff check . && ruff format --check .` | All checks passed, 280 файлов | 0 / 241 файл |
| `mypy .` (strict) | no issues, 280 файлов | 0 |
| `makemigrations --check --dry-run` | No changes detected | — |
| `pytest` с env `QFL_DATA_PROVIDER=mock QFL_REPLAY_STAND=0` | 1259 passed, 0 failed | 1075 |
| `pytest` как есть (локальный `.env`: replay + стенд) | падает на первой же фикстуре серии — см. F2 | — |
| `make schema` → `docs/openapi.yaml` | диффа нет | — |
| `make gen-api-only` (normalize + swagger_parser + build_runner) | диффа нет, клиент актуален | — |
| `flutter analyze` | No issues found | 0 |
| `flutter test` | 778 passed, 1 skipped | 705 / 1 |

## Findings

### F1 [major] docker-compose.prod.yml:55-61, 77-82 — размеры стенда e2-micro зашиты в единственный боевой compose
`gunicorn --workers 1 --threads 4 --timeout 60` и `celery --concurrency 1 --prefetch-multiplier 1` подобраны под 1 ГБ RAM
закрытого теста (комментарии это прямо говорят). Другого prod-compose нет, он же уйдёт в main и станет боевым стеком
недели 13: на боевом VPS один процесс gunicorn и один процесс celery вместо 3 и по числу CPU.
Сценарий: PR вмержен, боевой деплой по `make deploy-up` без правки compose — недогруженный прод, `sync_live_matches`
и рассылка пушей идут в одном процессе.
Фикс: вынести в переменные с боевыми умолчаниями (`--workers ${GUNICORN_WORKERS:-3} --threads ${GUNICORN_THREADS:-1}`,
`--concurrency ${CELERY_CONCURRENCY:-...}`), а значения стенда (1/4/1) держать в `.env.prod` стенда и в deploy/README.

### F2 [minor] backend/tests/conftest.py — тесты не герметичны к env стенда
Локальный `.env` содержит `QFL_DATA_PROVIDER=replay` и `QFL_REPLAY_STAND=1`; `get_provider()` в `required_rules()` →
`starting_rules()` (фикстура `series`) поднимает `ReplayProvider`, который требует строку `ReplaySettings` в БД:
`ImproperlyConfigured` на setup, воспроизведено (`test_fantasy_adjustments.py::test_empty_comment_is_not_saved`).
Пустой `.env` или CI это не ловит, но у разработчика, поднявшего стенд локально, `make test` красный целиком.
Фикс: autouse-фикстура в conftest, пинящая `settings.QFL_DATA_PROVIDER = "mock"` и `settings.QFL_REPLAY_STAND = False`
(тесты replay задают конфиг явно и от env не зависят).

### F3 [minor] backend/apps/providers/admin.py:12-30 — пульт стенда доступен и создаваем в боевой админке
`ReplaySettings` зарегистрирован безусловно, `has_add_permission` разрешает создание, пока строки нет, а миграция едет в прод.
Сценарий: сотрудник на бою открывает «Настройки проигрывателя туров», жмёт «Сохранить» → строка есть → при следующем
рестарте web/worker/beat `stand_config_conflict()` (ветка «база — стенд, а провайдер mock») роняет процесс на старте
(`wsgi.py:13`, `celery.py:refuse_conflicting_stand_config`). Гард работает как задумано — но сам же подставляет мину.
Фикс: показывать и разрешать add/change только когда `replay_stand_refusal() is None` (`has_module_permission`/`has_add_permission`).

### F4 [nit] backend/apps/providers/replay_stand.py:30-38 — рантайм-гард импортирует модули management-команд
`wsgi.py` на каждом старте боевого web тянет `replay_stand`, а он импортирует `SCHEDULE` из
`setup_fantasy_schedule` и `setup_ingest_schedule` (командные модули) и `ingest.loading`/`mappers`/`aggregation`.
Тяжёлый граф импортов и связка «правка команды → поведение web на старте».
Фикс: вынести `SCHEDULE` в `fantasy/schedule_tasks.py`/`ingest/schedule.py`, а `assert_stand_config` держать в лёгком модуле
(`stand_guard.py`), который знает только `settings` и `ReplaySettings`.

### F5 [nit] backend/apps/providers/management/commands/setup_replay_schedule.py:26-30 — `--normal` без гарда переписывает расписание везде
`apply_schedule(fast=False)` делает `update_or_create(... enabled=True ...)` для всех ingest и fantasy задач: на бою
включит намеренно выключенную задачу и сбросит интервалы, подкрученные в админке. Для стенда это ровно нужное, для боя —
побочка, а докстрока утверждает «безопасно где угодно».
Фикс: либо тот же гард, что у `--fast`, либо не трогать `enabled` у существующих задач; поправить докстроку.

## Отброшено при перепроверке (6)
- Утечка `FAST_INTERVALS` в бой: интервалы применяет только `setup_replay_schedule --fast` под гардом `replay_stand_refusal`; сами константы ничего не включают.
- Раскладка стенда по `QFL_DATA_PROVIDER=replay` на бою: два флага + `stand_config_conflict` на старте web/worker/beat, гард раскладки, `refuse_started_series` — защита многослойная, дыр не найдено.
- `played` в `_team_scores` (нулевая строка итога в live-туре у команд с составом) меняет боевое поведение, но намеренно (AC-3.5), покрыто тестами, пуши о поправке рассылаются только тем, кому итог уже уходил. Для PR-описания, не дефект.
- `verify_fantasy_round.py` `.update(season+10000)` на чужой серии: внутри `transaction.atomic()` с обязательным откатом и проверкой следа — не утечка.
- `seed_fantasy_rivals` гард `not DEBUG and replay_stand_refusal()`: на бою без обоих флагов по-прежнему отказывает.
- Секреты/ассеты: `.env`, service-account, `GoogleService-Info*.plist`, `Beta.local.xcconfig`, `deploy/media/` не отслеживаются (`git ls-files` пуст); `.env.prod.example` содержит только шаблоны.

## Конвенции (рубрика A)
- ScoringRules в БД, в коде порогов начисления нет; логика очков (AC-3.5, VAR-пересчёт) покрыта тестами.
- Бизнес-логика вне вьюх: VAR в `matches/var.py`, админка только вызывает; `/config/` отдаёт флаг от настроек.
- Дарт: хардкода цветов/отступов/строк вне ARB в дифе не найдено (`Colors.white/black` — только в `readableOn` рядом с темой).
- OpenAPI и Dart-клиент синхронны (проверено регенерацией).
- Стенд в боевой конфигурации: прод-зависимые остатки — F1 (compose), F3 (админка); nginx `/media/` отдаёт `deploy/media/` (на бою пусто, вне git) — допустимо, документировано.

## Вердикт: Approve with comments
Блокирующих дефектов нет; F1 стоит поправить до PR (иначе боевой compose наследует размеры тестового VPS), F2/F3 — дёшево и убирают мины.

Проверено: весь стендовый контур (replay, replay_stand, команды, celery/wsgi-гарды, миграция, админки), VAR и пересчёт, ingest `_upsert_lineups`, push-каналы, iOS-конфигурация (xcconfig/pbxproj/entitlements/скрипт плиста), Android-канал, StartupGate/Apple/Telegram вход, nginx/compose/.env.*, Makefile; прогоны lint/type/test/schema/gen-api/analyze.
AC-*: в промпте не передавались.
