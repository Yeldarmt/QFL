# Pipeline config — QFL
<!-- Читается пайплайн-скиллами и чекер-агентами. Правь руками при изменении проекта. -->

## Project
- slug: QPL
- stack: полиглот-монорепо — Django 5.2 / DRF / drf-spectacular / Celery / PostgreSQL 16 / Redis (backend) · Nuxt 3.21 / Vue 3 / TS (landing) · Flutter 3 / Dart 3 / Riverpod (mobile, появится на W3)
- package_manager: pip + requirements/*.txt (backend) · yarn 4.13 nodeLinker=node-modules (landing) · pub (mobile)
- main_branch: main   # PR-таргет; merge-base для дифа. Remote пока нет — пуш вручную.
- ТЗ: ~/Desktop/QFL_TZ_v3_final.md (v3.0). Ядро продукта — фэнтези (§4), справочная часть — обвязка.
- Маппинг работы: неделя ТЗ §10 = тикет `QFL-W<N>` (одна задача = один PR), пункт чеклиста недели = этап.

## Task state
- task_path: .claude/tasks/     # STAGES.md / specs/ / checks/ / DESIGN-QUESTIONS.md по тикетам
- memory_path: .claude/memory/  # решения и грабли этого репо (пайплайн читает явно в начале задачи)

## Commands
Основной контекст — backend; команды идут через контейнер `web` (локальный python 3.9.6 не подходит, нужен 3.12).

- dev: make up                 # web(8000) + worker + beat + postgres + redis; логи — make logs
- build: docker compose build   # для landing: cd landing && yarn build
- lint: docker compose exec -T web sh -c "ruff check . && ruff format --check ."   # baseline: 0
- type_check: docker compose exec -T web mypy .   # baseline: 0 (замерено 2026-09-01, strict, 162 файла)
- test: docker compose exec -T web pytest         # baseline: 549 passed (замерено 2026-09-01, ~2 мин)
- migrations_check: docker compose exec -T web python manage.py makemigrations --check --dry-run
- schema: make schema          # OpenAPI → docs/openapi.yaml, источник правды контракта
- gen_api: make gen-api        # Dart-клиент из OpenAPI; реализуется на W3

Per-context:
| Контекст | lint | type_check | test | build |
|---|---|---|---|---|
| backend | `ruff check . && ruff format --check .` | `mypy .` (strict, baseline 0) | `pytest` | `docker compose build` |
| landing | — (eslint в проекте нет) | `cd landing && yarn typecheck` (`vue-tsc`, baseline 0; заодно проверяет полноту трёх локалей) | — | `cd landing && yarn generate` |
| mobile | `flutter analyze` (very_good_analysis, baseline 0 issues) | входит в analyze | `flutter test` (baseline 175 passed, 1 skipped, замерено 2026-09-01) | `flutter build` |

⚠ Монорепо полиглотное: единого скрипта, покрывающего все контексты, НЕТ — прогоняй команды того контекста, который менял этап. Молчаливый пропуск здесь возможен не через топологический порядок, а через «проверил backend, а менял landing».

## Dev server
- url: http://localhost:8000          # Django: /api/docs/ (Swagger), /admin/, /api/v1/
- url_landing: http://localhost:3000  # cd landing && yarn dev — поднимать только на W7
- url_mobile_web: http://localhost:5001  # cd mobile && flutter run -d web-server --web-port=5001 — порт пиним, иначе devtools-verify не знает адрес. 5000 занят: на macOS его слушает AirPlay Receiver (ControlCenter), и старый процесс продолжает отвечать 200 после «перезапуска» — грабля этапа 6 недели 7
- Держит dev-сервер оркестратор, субагент devtools-verify только подключается.
- Flutter: Chrome DevTools MCP видит только web. Для рантайм-проверки экранов приложения — `flutter run -d chrome --web-port=5000` (web-таргет включён, `mobile/web/` на месте) либо ручная проверка на симуляторе/iPhone.

## Design sources of truth (figma-compare / figma-spec)
- design_source: **none** # TODO: подтвердить. Figma-файла у задачи нет — ТЗ описывает экраны текстом (§8).
- tokens: mobile/lib/core/theme/ (появится на W3; ТЗ §8: все цвета/отступы/типографика через ThemeData, хардкод в виджетах запрещён)
- palette: — (тёмная тема по умолчанию, §8)
- ui_lib: — (своих компонентов нет, Flutter Material + собственные виджеты)
- breakpoints: — (мобильное приложение; лендинг адаптивный без явных брейкпоинтов)
- icons: — (логотипы клубов и фото игроков в репо не кладутся, §11 — монограмма клуба и силуэт игрока)
- i18n: mobile ARB `mobile/lib/l10n/` (kk/ru/en, казахский по умолчанию, с W3) · backend — явные поля `name_kk / name_ru / name_en`, НЕ modeltranslation · landing — три языка на W7
- Проверка глифов: ә, ғ, қ, ң, ө, ұ, ү, һ, і на iOS и Android — обязательный пункт W3, шрифт подключается явно.

## Checker overrides
- figma-spec → **skip** (нет Figma-источника). figma-compare → **skip**.
- Пока design_source: none этапы с UI закрываются на user-review вместо дизайн-чекера.
- Если появятся HTML-прототипы (`docs/prototypes/` + SPEC.md) — переключить на `figma-spec → proto-spec`, `figma-compare → proto-compare` и заменить design_source на путь прототипов.
- Бэкенд-этапы (W1, W2, W4, W5) — `logic-only` по определению: дизайн-чекеры skip, обязателен pro-review.

## MCP (этот инстанс)
- Канонические имена тулов здесь с префиксом плагина: `mcp__plugin_stage-pipeline_figma__*`,
  `mcp__plugin_stage-pipeline_chrome-devtools__*` — не `mcp__figma__*` из текстов скиллов.
  Чекер-агенты находят их через ToolSearch по этим именам.

## Code layout (dedup audit / feature-checker)
- backend_apps: backend/apps/{accounts,catalog,matches,standings,devices,providers,ingest,fantasy}/
- services: backend/apps/<app>/services/ — бизнес-логика (во вьюхах DRF её быть не должно, §11)
- providers: backend/apps/providers/ — `DataProvider` (ABC) + `MockProvider`/`ScraperProvider`/`SotaProvider`, `ProviderCapabilities`; DTO — dataclass, не модели Django
- mappers: backend/apps/ingest/mappers.py — граница, за которую специфика внешнего источника не проникает
- tasks: backend/apps/<app>/tasks.py — Celery-задачи (расписание §6.4)
- settings: backend/config/settings/{base,dev,prod}.py
- api_root: backend/config/api_urls.py → /api/v1/ (ломающее изменение = /api/v2)
- tests: backend/tests/ + backend/apps/<app>/tests/
- mobile (с W3): mobile/lib/{core,features,l10n}/ — Riverpod-провайдеры, Drift-кеш, go_router
- landing: landing/{app.vue,pages,components}/
- reuse_baseline: — (greenfield; с W2 эталоном становится уже написанный backend)

## Platforms / related repos
- backend: this repo — backend/
- landing: this repo — landing/
- mobile: this repo — mobile/ (Flutter SDK не установлен; ставится на W3)
- Внешний источник данных: kffleague.kz (этап 0, парсинг) → SOTA/КФФ API (этап 1), переключение через `QFL_DATA_PROVIDER`

## Conventions
- Конвенции проекта — в `CLAUDE.md` (pro-review рубрика A читает его): §11 ТЗ дословно, конвенции Python/Dart, раскладка приложений, язык.
- Жёсткие правила, за которыми чекеры следят особо:
  - правила начисления очков только в `ScoringRules` (БД), не в коде;
  - любая логика начисления очков покрыта тестами — без исключений;
  - валидация состава на бэкенде, клиент не источник истины;
  - OpenAPI — источник правды контракта: изменил сериализатор → перегенерировал Dart-клиент в том же PR;
  - секреты и ассеты (`.env`, `google-services.json`, логотипы, фото игроков) в репозиторий не попадают.

## Гейты задачи (из ТЗ)
- W4 (движок очков) НЕ начинается, пока заказчик не подтвердил правила начисления по итогам `docs/data-audit.md` (§10, неделя 1).
- Открытые вопросы §12 — SMS-провайдер (W5), кто выставляет цены игроков (W5), название серии, число оставшихся туров → Wildcard (W4), юрист по РК (до публичного релиза).
