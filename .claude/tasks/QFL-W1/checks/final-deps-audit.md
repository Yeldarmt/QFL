# Финальный deps-audit — QFL-W1 (вся ветка, main..HEAD)

База: `git merge-base main HEAD` = `1d42926`; ветка = 4 коммита (`08d61eb`..`9419be4`).

## Дельта манифестов за всю ветку

- `backend/requirements/base.txt`: **-1** (`selectolax==0.3.*` удалён), `httpx` и `sentry-sdk` в base.txt уже были ДО ветки (добавлены блоком 0, см. `STAGES.md` строка 193) — новых зависимостей эта ветка не добавляет, только удаляет одну.
- `backend/requirements/dev.txt`: без изменений (diff пуст).
- `backend/pyproject.toml`: снят `mypy` override `selectolax.*` (парный к удалению пакета) + добавлен `ruff` per-file-ignore `RUF012` для `models.py` — не зависимость, тулинг-конфиг.
- `landing/package.json`, `landing/yarn.lock`: в дифф ветки НЕ входят — оба введены в коммите `4c21787` (блок 0, до ветки). Раз в диапазоне `main..HEAD` их нет — вне периметра этого аудита методологически, но ниже проверено как safety-check по требованию тикета.

Итог по «новым зависимостям»: **0 добавлено, 1 удалена** (`selectolax`, обоснованно — см. ниже). Дельта веса: минус вес `selectolax` (парсер на Cython/lxml-биндингах), без замены — HTML теперь разбирается регэкспами в `backend/scripts/_rsc.py` (`import re`, `import json`, без HTML-парсера), т.к. источник отдаёт `__NEXT_DATA__`/RSC-flight JSON, а не HTML для парсинга тегов. Удаление чистое: `grep -rn selectolax` по всему backend — 0 совпадений в коде/конфигах/доках.

## Три отложенных пункта (STAGES.md, «Финальные проверки»)

### 1. `httpx` в `base.txt` — НЕ оправдался рантайм-кодом

- Единственный импорт во всём backend: `backend/scripts/probe_source.py:27` (`import httpx`, `httpx.Client` на строке 71).
- `ScraperProvider` (`backend/apps/providers/scraper.py`) — заглушка: все методы `raise NotImplementedError("ScraperProvider реализуется на неделе 2 (ТЗ §10)")`, `httpx` там не импортирован и не используется.
- `factory.py` регистрирует `ScraperProvider` в `PROVIDERS`, но выбор идёт через `QFL_DATA_PROVIDER` (CI использует `mock`), так что даже при регистрации рантайм его не вызывает.
- Косвенных путей нет: не встречается в Celery-тасках, DRF-вьюхах, `settings/*.py`, Dockerfile ничего не показывает по `httpx` кроме обычного `pip install`.
- **Вывод**: как и было предсказано на этапе 1, потребитель за W1 не появился (по плану ТЗ появится на W2). Условие из STAGES.md «если нет — перенести в dev.txt» — выполняется.
- **Рекомендация**: перенести `httpx==0.28.*` из `base.txt` в `dev.txt` сейчас; вернуть обратно в `base.txt` тем же PR/коммитом, где `ScraperProvider` получит реальную реализацию на W2. Иначе прод-образ на протяжении минимум одной недели тащит неиспользуемый рантайм-пакет.

### 2. `sentry-sdk` — `init()` не вызывается нигде, включая `prod.py`

- `grep -rn "sentry_sdk" backend --include="*.py"` — 0 совпадений.
- `backend/config/settings/prod.py` (11 строк) — только `SECURE_*`/HSTS/cookie-флаги, импортов sentry нет.
- Соответствует плану: подключение Sentry — §7 ТЗ, неделя 8. Пакет установлен заранее (блок 0), это не новая зависимость этой ветки.
- **Вывод**: не находка для W1 — вызов ожидаемо отсутствует, подключать рано. Оставить как есть, ре-проверить на неделе 8.

### 3. `pytest-cov` — `--cov` нигде не подключён

- `grep -rn "\-\-cov"` по `backend/`, `Makefile`, `.github/` — 0 совпадений.
- `Makefile` (`test: pytest`) и `.github/workflows/backend.yml` (`run: pytest`) запускают pytest без coverage-флагов.
- `backend/pyproject.toml` — секций `[tool.coverage]`/`[tool.pytest.ini_options]` с `--cov` нет.
- **Вывод**: пакет установлен, но не подключён — как и зафиксировано на этапе 1. Не блокирует PR (не заявлено требованием W1), но раз пакет в dev.txt простаивает — стоит либо подключить `--cov` в CI отдельным тикетом, либо явно отложить с пометкой в ТЗ/бэклоге. Информационная находка, не критично.

## Новый ассет: `backend/apps/providers/fixtures/season_2026.json` (348 КБ)

- Формат: чистый JSON (`file` → `JSON data`), не бинарник.
- Ссылается код: `backend/apps/providers/fixtures/loader.py:24` (`FIXTURE_PATH`), генерируется `backend/scripts/build_mock_fixtures.py:23` (`OUTPUT`), описан в `backend/apps/providers/mock.py:4` и `fixtures/__init__.py:3`. Есть и потребитель — `backend/apps/providers/management/commands/seed_mock.py` (команда `seed_mock`), плюс тест `backend/tests/test_seed_mock.py`.
- Содержимое проверено на запрещённые по §5.2/§11 данные: ключи верхнего уровня `meta/teams/stadiums/players/matches/match_details`; `grep` по `http(s)://`, `logo/photo/image/avatar/storage/url`-ключам и `data:image`/`base64` — 0 совпадений. `meta.note` в самом файле явно фиксирует: «Логотипы клубов и фото игроков намеренно не переносятся (ТЗ §5.2, §11)». Судьи/тренеры по решению этапа 3 (см. STAGES.md строка 64) из фикстур убраны — подтверждено отсутствием таких полей в `match_details`.
- Вес (348 КБ) оправдан назначением: реальный сезон 2026, 2 завершённых тура, составы+события всех матчей — это справочные данные для mock-провайдера, не картинка/шрифт, разумно для объёма. Формат JSON согласован с остальными фикстурами репозитория (loader читает JSON, не бинарный дамп).
- Находок нет.

## `backend/.probe-cache/` (~19 МБ)

- `git ls-files | grep -i probe-cache` — пусто, в индексе нет.
- `git check-ignore -v backend/.probe-cache/` → `.gitignore:56:.probe-cache/` — igno­рируется корректно (добавлено этой веткой, `.gitignore` diff: `+.probe-cache/`).
- Находок нет.

## landing/: yarn.lock + Nuxt-скелет (вне дифа ветки, safety-check)

- `git log --follow -- landing/yarn.lock` → введён в `4c21787` (блок 0, до ветки QFL-W1) — формально вне периметра `main..HEAD`, но проверено по требованию тикета.
- `git ls-files landing | grep node_modules` — 0 совпадений; `.nuxt/`/`.output/` в индексе нет.
- `.gitignore` содержит `node_modules/`, `.nuxt/`, `.output/`, `.data/`, `dist/`, `**/.yarn/cache|install-state.gz|unplugged/` — покрывает стандартные артефакты Nuxt/Yarn Berry.
- Находок нет.

## Итог

Добавлено зависимостей за ветку: **0** (только удаление `selectolax`, обоснованное и чистое). Из трёх отложенных пунктов этапа 1 подтверждён один активный: `httpx` остаётся без рантайм-потребителя на конец W1.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---|---|---|---|
| 1 | `httpx` (`backend/requirements/base.txt`) | Единственный потребитель — `backend/scripts/probe_source.py` (нерантайм-скрипт); `ScraperProvider` — заглушка без импорта httpx | Перенести в `dev.txt`; вернуть в `base.txt` в PR, где `ScraperProvider` реализуется (W2) | Medium |
| 2 | `sentry-sdk` (`base.txt`) | `sentry_sdk.init()` не вызывается нигде, включая `prod.py` | Не трогать — подключение по §7 запланировано на W8, это ожидаемое состояние | Info |
| 3 | `pytest-cov` (`dev.txt`) | `--cov` не подключён ни в Makefile, ни в CI, ни в pyproject | Не блокирует PR; завести отдельный тикет на подключение coverage-гейта в CI или явно отложить | Info |

Всё остальное по методологии (новые ассеты, `.probe-cache`, landing-скелет) — чисто, находок нет.
