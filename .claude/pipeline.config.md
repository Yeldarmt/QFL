# Pipeline config — QFL
<!-- Читается пайплайн-скиллами и чекер-агентами. Правь руками при изменении проекта. -->

## Project
- slug: QPL
- stack: полиглот-монорепо — Django 5.2 / DRF / drf-spectacular / Celery / PostgreSQL 16 / Redis (backend) · Nuxt 3.21 / Vue 3 / TS (landing) · Flutter 3 / Dart 3 / Riverpod (mobile, появится на W3)
- package_manager: pip + requirements/*.txt (backend) · yarn 4.13 nodeLinker=node-modules (landing) · pub (mobile)
- main_branch: main   # PR-таргет; merge-base для дифа. Remote — `origin` (github.com:Yeldarmt/QFL), PR через `gh`.
- ТЗ: ~/Desktop/QFL_TZ_v3_final.md (v3.0). Ядро продукта — фэнтези (§4), справочная часть — обвязка.
- Маппинг работы: неделя ТЗ §10 = тикет `QFL-W<N>` (одна задача = один PR), пункт чеклиста недели = этап.

## Task state
- task_path: .claude/tasks/     # STAGES.md / specs/ / checks/ / DESIGN-QUESTIONS.md по тикетам
- memory_path: .claude/memory/  # решения и грабли этого репо (пайплайн читает явно в начале задачи)

## Commands
Основной контекст — backend; команды идут через контейнер `web` (локальный python 3.9.6 не подходит, нужен 3.12).

- dev: make up                 # web(8000) + worker + beat + postgres + redis; логи — make logs
- build: docker compose build   # для landing: cd landing && yarn build
- lint: docker compose exec -T web sh -c "ruff check . && ruff format --check ."   # baseline: 0, 241 файл
- type_check: docker compose exec -T web mypy .   # baseline: 0 (замерено 2026-09-28 на main после недели 12, strict, 241 файл)
- test: docker compose exec -T web pytest         # baseline: 1075 passed (замерено 2026-09-28 на main после недели 12, ~5 мин)
- migrations_check: docker compose exec -T web python manage.py makemigrations --check --dry-run
- schema: make schema          # OpenAPI → docs/openapi.yaml, источник правды контракта
- gen_api: make gen-api        # Dart-клиент из OpenAPI; менял сериализатор — перегенерируй в том же PR (§11)

Per-context:
| Контекст | lint | type_check | test | build |
|---|---|---|---|---|
| backend | `ruff check . && ruff format --check .` | `mypy .` (strict, baseline 0, 241 файл) | `pytest` (baseline 1075) | `docker compose build` |
| landing | — (eslint в проекте нет) | `cd landing && yarn typecheck` (`vue-tsc`, baseline 0; заодно проверяет полноту трёх локалей) | — | `cd landing && yarn generate` |
| mobile | `flutter analyze` (very_good_analysis, baseline 0 issues) | входит в analyze | `flutter test` (baseline 684 passed, 1 skipped, замерено 2026-09-28 на main после недели 12) | `flutter build` |

Размер сборки — тоже базлайн, и он меряется руками:
`cd mobile && flutter build apk --target-platform android-arm64 --analyze-size` →
**28 045 396 байта (26,75 МБ)** на ветке `feature/QFL-W12b-fdr-price-list` после недели 12b
(+196 948 Б к 27 848 448 после недели 12; прирост в `package:qfl` — два новых справочных экрана
(сетка FDR, прайс-лист) и их провайдеры/виджеты; медиа неделя не добавила,
`assets/flutter_assets` те же 572 КБ, что и после недели 12 — совпадает с §11, экраны
справочные и без картинок/логотипов). Сравнивать после недель, добавляющих картинки или
шрифты, имеет смысл разделы `assets` и `res`: медиа приезжает ссылками и в APK попадать не должно
(§11).

⚠ Монорепо полиглотное: единого скрипта, покрывающего все контексты, НЕТ — прогоняй команды того контекста, который менял этап. Молчаливый пропуск здесь возможен не через топологический порядок, а через «проверил backend, а менял landing».

## Dev server
- url: http://localhost:8000          # Django: /api/docs/ (Swagger), /admin/, /api/v1/
- url_landing: http://localhost:3000  # cd landing && yarn dev
- url_mobile_web: http://localhost:5001  # cd mobile && flutter run -d web-server --web-port=5001 — порт пиним, иначе devtools-verify не знает адрес. 5000 занят: на macOS его слушает AirPlay Receiver (ControlCenter), и старый процесс продолжает отвечать 200 после «перезапуска» — грабля этапа 6 недели 7
- Держит dev-сервер оркестратор, субагент devtools-verify только подключается.
- Flutter: Chrome DevTools MCP видит только web, и браузерный MCP занят другим проектом — экраны приложения проверяются на эмуляторе/симуляторе, не через devtools-verify.
- Рантайм-прогон мобильного сценария автоматизирован с W8: `mobile/test_driver/integration_test.dart` + сценарий в `mobile/integration_test/`, запуск `flutter drive` на `qfl_pixel` (Android) и iPhone 17 (iOS). Готовый рецепт со стендом, входом без SMS и сбросом лимитов — `.claude/tasks/QFL-W8/TEST-PLAN.md`; пара «номер — код» берётся из переменных окружения, в файлы репозитория не выписывается.
- Известное ограничение: `takeScreenshot` пакета `integration_test` на iOS отдаёт белый лист (Impeller), и симулятор перекрывает прогон системным запросом push-разрешения — визуальная проверка iOS остаётся ручной.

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
- services: backend/apps/<app>/<предмет>.py — бизнес-логика модулем рядом с моделями
  (`fantasy/{lineup,scoring,ownership,price_list,...}.py`). Директории `services/` в репозитории
  НЕТ ни у одного приложения — не заводи её под новую задачу, следуй соседям. Правило §11
  остаётся: во вьюхах DRF бизнес-логики быть не должно.
- providers: backend/apps/providers/ — `DataProvider` (ABC) + `MockProvider`/`ScraperProvider`/`SotaProvider`, `ProviderCapabilities`; DTO — dataclass, не модели Django
- mappers: backend/apps/ingest/mappers.py — граница, за которую специфика внешнего источника не проникает
- tasks: backend/apps/<app>/tasks.py — Celery-задачи (расписание §6.4)
- settings: backend/config/settings/{base,dev,prod}.py
- api_root: backend/config/api_urls.py → /api/v1/ (ломающее изменение = /api/v2)
- tests: backend/tests/ + backend/apps/<app>/tests/
- mobile: mobile/lib/{core,features,l10n}/ — Riverpod-провайдеры, Drift-кеш, go_router
- landing: landing/{app.vue,pages,components}/
- reuse_baseline: уже написанные backend/apps/ и mobile/lib/ — восемь недель кода, эталон для дедуп-пасса

## Platforms / related repos
- backend: this repo — backend/
- landing: this repo — landing/
- mobile: this repo — mobile/ (Flutter SDK стоит; Android-эмулятор `qfl_pixel`, iOS Simulator iPhone 17)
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
Снятые гейты не перечисляются — только то, что ещё может остановить работу.
- 🔴 **Внешний источник отвечает 403 на `QFL-bot/0.1`** (появилось между 2026-08-28 и 2026-09-15; тот же путь обычным `curl` отдаёт 200 — фильтр по User-Agent). Замер недели 9 добавил: `/storage/` с картинками отвечает 403 ВСЕМ — и парсеру, и приложению. Подмену идентификатора не делаем: это обход защиты чужого ресурса, а продукт идёт на показ его владельцу. Разблокировка — письмо в КФФ, текст в `.claude/tasks/QFL-W8/checks/stage-1-feed-audit.md` §5, отправляет заказчик. **Боевой ingest недели 13 без этого встанет.**
- 🔴 **Медиа стенда собрано локально и к публикации не готово.** Логотипы 16 клубов и фото 345 игроков из 382 лежат в `backend/media/mock/` (git их игнорирует), цвета формы сняты с рендеров, переданных заказчиком. Права на публикацию не получены: до релиза всё это заменяется материалами КФФ. Подробности и рецепт повторной раскладки — `.claude/tasks/QFL-W9/TEST-PLAN.md` и память проекта.
- **Фэнтези без сети не работает by design:** у «Моей команды» нет кеша (решение W6), поэтому до витрины выбора игрока без сети не добраться. Кеш справочной части при этом есть. Развилка «дать кеш или переформулировать критерий» вынесена заказчику — `.claude/tasks/QFL-W8/checks/stage-7-dod.md` §4.
- Открытые вопросы §12 — юрист по РК (до публичного релиза), носитель казахского для двух терминов-заимствований («Форма», «Дисквалификация»).
