# Этап 4 — чекеры, закрытые по проверенному признаку (2026-09-03)

Skip здесь означает «признака нет», а не «решили не гонять»: под каждым — проверяемое основание.

| Чекер | Признак | Проверено |
|---|---|---|
| `figma-spec` / `figma-compare` | дизайн-источника у задачи нет | `pipeline.config.md` → `design_source: none`; этап помечен `logic-only` в STAGES.md |
| `devtools-verify` | в дифе нет ни экрана, ни эндпоинта | `git diff b7c350f --stat` — тронуты только `apps/fantasy/`, `apps/devices/{delivery,push_events}.py` и тесты; ни одного `views.py`, `urls.py`, `serializers.py`, ни одного файла `mobile/`. Заменён живым смоуком оркестратора на дев-базе (`stage-4-smoke.md`), как на этапе 3 |
| `deps-audit` | манифесты не тронуты | ни `requirements/*.txt`, ни `pubspec.yaml`, ни `package.json` в дифе — этап не добавил ни одной зависимости |
| `ds-parity` | Dart не писался | в дифе нет ни одного файла `mobile/`; контракт не менялся (`make schema` оставил `docs/openapi.yaml` нетронутым), значит и `gen-api` не требуется |

## Что прогнано вместо них

- `pro-review` — обязателен на `logic-only`-этапе (`pipeline.config.md`, Checker overrides).
- `i18n-sweep` — этап добавил шесть событий с текстами на трёх языках.
- `dead-code` — этап переименовал коды событий и перенёс `RecordingSender` между файлами тестов.
- Живой смоук на дев-базе в откатываемой транзакции — `stage-4-smoke.md`.
- `lint` / `type_check` / `test` оркестратором: `ruff` 0, `mypy` 0 (196 файлов), `pytest` 769 passed.

## Преflight окружения

Контейнеры `web`/`worker`/`beat`/`postgres`/`redis` — `running`. Пункты преflight'а про
`node_modules`, собранный `dist` workspace-пакетов и кэш бандлера к этому этапу не относятся:
контекст этапа — Python-бэкенд в контейнере, JS-дерева в дифе нет.
