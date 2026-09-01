# QFL-W5 — финальный pro-review (whole-branch)

База: `git diff 81dd720..HEAD` (ветка `feature/QFL-W5-fantasy-api` → `main`), 131 файл, +14416/-101.
Режим: whole-branch (весь бранч, а не последний этап). Все 6 этапов уже прошли собственный
`pro-review` (плюс `security-review` на этапе 3, `i18n-sweep` на каждом, `dead-code` на этапе 5) —
здесь фокус на том, что per-stage ревью структурно не видит: дубли/почти-дубли МЕЖДУ этапами,
разъезд конвенций между модулями разных дней, и состояние закоммиченного HEAD целиком.

## Что проверено

- Прочитаны целиком все изменённые backend-модули: `config/{exceptions,pagination,query_params,schema,api_urls,settings/base}.py`,
  `apps/accounts/{admin,apple,apps,checks,codes,errors,models,phone,serializers,services,urls,views,sms/*}.py`,
  `apps/fantasy/{adjustments,admin,errors,leagues,lineup,models,recalculation,scoring,serializers,series,teams,transfers,urls,views}.py`,
  `apps/matches/views.py`, `apps/standings/views.py` (дифф), management-команда `setup_fantasy_leagues`.
  `mobile/lib/api/**` и `docs/openapi.yaml` — только на соответствие схеме (сгенерированы `make gen-api`, не ревьюились как рукописный код).
- Сверены и перепроверены оба Major, найденных на этапных ревью: `PlayerPrice.save` (гейт `self._state.adding`, этап 2) и
  дубль guard'а `active_series`/`SeriesCurrentView.get` (этап 4) — **оба подтверждённо исправлены** в текущем HEAD.
- Целенаправленный поиск дублей между этапами: `own_team`/`active_series`/`open_round` (views.py) vs `team_of`/`current_series`/`current_round`
  (teams.py/series.py) — не дублируют, а переиспользуют; `PlayerPrice` запросы (views.py прайс-лист, scoring.py `series_players`, admin.py) —
  не утроены, общая формула переиспользована через `series_players`; вычисление места (`recalculation._ranks`, `leagues.standings` через `Rank()`,
  `leagues._ahead`/`_place_among`) — три реализации одного правила задокументированы явно как осознанный компромисс (docstring `leagues.py`) и
  накрыты тестами, а не тихий дубль.
- Прогнаны на закоммиченном HEAD (чистое рабочее дерево, контейнер `web`): `ruff check . && ruff format --check .` — чисто (160 файлов);
  `mypy .` (strict) — `Success: no issues found in 160 source files`; `manage.py makemigrations --check --dry-run` — без изменений;
  `manage.py spectacular --file ...` — побайтово идентичен закоммиченному `docs/openapi.yaml` (контракт не разъехался с кодом);
  `pytest -q` — 519 passed (100%, отдельным чистым прогоном, без параллельных гонок за тестовой БД).
- Точечно проверен «радиус изменения» у тронутых общих модулей (`config/pagination.py`, `config/query_params.py`, `apps/matches/views.py`,
  `apps/standings/views.py`) — правки аддитивны (новый `responses=` в схеме, новый `decimal_param`), потребителей вне скоупа задачи не задевают.
- Переименование `mobile/lib/api/models/kind_enum.dart` → `tournament_kind_enum.dart` — ожидаемый побочный эффект генератора
  (коллизия с новым `league_kind_enum.dart`), не ручная правка.

## Находки

🔴 Critical: 0
🟠 Major: 0
🟡 Minor: 0
⚪ Nit: 0

Замечаний, не покрытых уже прошедшими этапными ревью и адверсариально подтверждённых, не найдено.
Оба реальных Major с этапных ревью (§ выше) закрыты и не воспроизводятся в HEAD.

## Вердикт

**Approve.** Контракт (OpenAPI) синхронен с кодом, `ruff`/`mypy --strict`/`makemigrations --check`/`pytest`
чисты на закоммиченном HEAD, жёсткие правила CLAUDE.md выдержаны сквозь все шесть этапов: очки нигде не
хардкодятся мимо `ScoringRules`/движка недели 4, логика начисления и ручная корректировка покрыты тестами
(`test_fantasy_adjustments.py`, `test_fantasy_recalculation.py`), валидация состава — только на бэкенде,
бизнес-логики во вьюхах DRF нет (везде `services`/доменные модули), секреты и ассеты в репозиторий не попали.
Стиль документирования решений (докстроки с обоснованием через сценарий и ссылкой на kickoff/§ТЗ) выдержан
одинаково от этапа 1 до этапа 6 — разъезда конвенций между модулями разных дней не обнаружено.
Главный риск задачи не в коде: `QFL_APPLE_CLIENT_IDS` пуст (ожидаемо, §12 — ждём Apple Developer), вход
через Apple в проде вернёт `ImproperlyConfigured`, что и задумано как громкий отказ, а не тихий баг.
