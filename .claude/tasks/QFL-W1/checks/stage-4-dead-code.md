# Dead code — QFL-W1, этап 4 (фикстуры и seed_mock)

База: `git diff b9ef768` (tracked, commit этапа 3) + untracked.

Tracked-диф — 4 файла: `backend/apps/providers/mock.py` (заготовка `__init__`/`get_team`/`get_squad`
заменена реализацией на фикстурах), `backend/apps/providers/capabilities.py` (2 флага
`has_own_goals`/`has_missed_penalties` `False → True`), `backend/tests/test_providers.py` (тест под
новые значения флагов), `docs/data-audit.md` (уточнение аудита на расширенной выборке).
Untracked — только новые файлы: `providers/fixtures/{__init__,loader,season_2026.json}`,
`providers/management/commands/seed_mock.py`, `scripts/build_mock_fixtures.py`,
`tests/test_seed_mock.py`. По методологии скилла новый файл осиротеть не может — реальный
разбор ниже идёт по `mock.py`/`capabilities.py`, единственным местам, где диф что-то заменил.

## Итог

**0 удалить / 1 под вопросом**

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `self._teams`, заполненный из `fixtures.teams`, когда фикстуры доступны | `backend/apps/providers/mock.py:41-49` (присвоение), `:66-69` (`get_team`) | Этот диф добавил в `get_team()` ранний `return self._fixtures.team_with_stadium(...)`, который срабатывает ровно в том же условии (`self._fixtures is not None`), в котором `self._teams` заполняется из `fixtures.teams`. В режиме по умолчанию (без явных аргументов, т.е. в проде и в `seed_mock`) `self._teams` вычисляется, но `get_team()` никогда до него не доходит | Трассировка ветвлений: `custom` (mock.py:35-38) → `fixtures = None if custom else load_fixtures()` → `self._teams = ... (fixtures.teams if fixtures else {})` → `get_team`: `if self._fixtures is not None: return ...; return self._teams[external_id]` — оба условия идентичны (`fixtures`/`self._fixtures` truthy одновременно), поэтому read-путь к `self._teams` в этом режиме недостижим. Не «удалить»: та же строка нужна для custom/test-режима (когда `self._fixtures is None`), поэтому это не полноценный сирота, а мёртвая ветвь одного присвоения — рефакторинг, а не строка на удаление | средняя |

## Под вопросом

- П.1 из таблицы выше — реальная лишняя работа (копирование `dict` фикстур на каждый инстанс `MockProvider`), но не самостоятельный «сирота»: удалить нельзя без переписывания ветвления `__init__` (custom-режим по-прежнему читает `self._teams`). Оставляю как наблюдение для code-review/simplify, не для этого отчёта.

## Осознанно оставлено

- **Аргументы `MockProvider.__init__`, не используемые тестами кроме `matches=`** (`teams=`, `details=`,
  `standings=`, `squads=`, `player_stats=`) — проверено `grep -rn "MockProvider("` по `backend/`: только
  `test_mock_filters_matches_by_round` передаёт `matches=`, остальные kwargs нигде не переданы явно.
  НЕ орфан этого диффа: на коммите `b9ef768` (этап 3, `git show b9ef768:.../mock.py`) сигнатура и та же
  картина использования уже были идентичны (`matches or []`, `teams or {}` и т.д. — тот же набор
  параметров, тот же единственный тестовый вызов). Диф этапа 4 добавил лишь ветвление
  `custom`/`fixtures` вокруг тех же параметров, не убрал у них потребителей. Дизайн намеренный —
  докстринг прямо говорит «явные аргументы позволяют тестам подставить свои данные».
- **`self._squads`, флаг `custom`** — оба используются по обеим веткам `get_squad`/`__init__`,
  реальных сирот нет: `custom` — локальная переменная, читается сразу же (mock.py:39, 41-46),
  `self._squads` читается в `get_squad` в обоих режимах (fixture/custom).
- **`PlayerStatsDTO` / `MockProvider.get_player_stats`** — фикстуры (`fixtures/loader.py`) сезонную
  статистику не парсят, `self._player_stats` в дефолтном режиме всегда `[]`, метод всегда вернёт
  пусто. Проверено: `grep -rn "get_player_stats\|PlayerStatsDTO"` по `backend/` — потребители сейчас
  только сигнатура ABC (`base.py`), сама реализация в `mock.py`/`scraper.py` и тесты; продового
  вызывающего кода (например, ценообразования игроков фэнтези) ещё нет. Это поведение НЕ изменилось
  этим диффом: на этапе 3 `self._player_stats = player_stats or []` давало тот же пустой результат по
  умолчанию. `docs/data-audit.md` §5.1 и `pipeline.config.md` фиксируют, что цены игроков — открытый
  вопрос W5, а агрегация `PlayerSeasonStats` — работа недели 2 (см. также
  `.claude/tasks/QFL-W1/checks/stage-3-dead-code.md`, тот же вывод). Ждёт недели 2, не сирота.
- **Поля DTO, не заполняемые генератором фикстур** (`MatchDTO.protocol_url`, `live_phase`,
  `home_penalty_score`/`away_penalty_score`; `TeamDTO.founded_year`, `website`, `secondary_color`,
  `accent_color`; `StadiumDTO.field_type` и т.п.) — все они реально читаются
  `backend/apps/ingest/mappers.py` (`upsert_match`, `upsert_team`, `upsert_stadium`) и пишутся в
  соответствующие поля моделей Django (`backend/apps/matches/models.py`,
  `backend/apps/catalog/models.py` — проверено `grep -n` по обоим файлам моделей, поля существуют).
  `mappers.py` этим диффом не тронут (не входит в `git diff b9ef768 --stat`). Это не мёртвые поля —
  живой контракт DTO→модель этапа 3, который просто не наполняется до конца фикстурами реального
  сезона (данные `kffleague.kz` их не отдают либо генератор `build_mock_fixtures.py` их не собирает,
  например `field_type` стадиона — собирает, `founded_year`/`website`/`secondary_color`/
  `accent_color` клуба — источник их не даёт вовсе, см. `team_payload()` в
  `build_mock_fixtures.py:98-106`). Заготовка под реальный источник недели 2, не орфан этапа 4.
- **`backend/scripts/probe_source.py` целиком** (`extract_next_data`, `extract_flight`, `cache_keys`,
  `extract_json_after`, `fetch`, `assert_allowed`) — файл НЕ входит в диф этапа 4 вообще
  (`git diff b9ef768 -- backend/scripts/probe_source.py` — 0 строк). Функция `describe`, упомянутая в
  задании, в файле не существует и никогда не существовала (`git log --all -p` по файлу — совпадений
  нет), проверять нечего. `build_mock_fixtures.py` (новый файл этого этапа) не импортирует
  `probe_source.py` и не заменяет его — он определяет собственные копии `flight()`/`json_after()`
  (дублирование логики разбора RSC, а не миграция кода). Все функции `probe_source.py` по-прежнему
  вызываются из его же `main()` при ручном запуске (`python backend/scripts/probe_source.py <url>`) —
  это тот же вывод, что уже был зафиксирован на этапе 3
  (`.claude/tasks/QFL-W1/checks/stage-3-dead-code.md`, раздел 1): инструмент повторного аудита,
  сознательно не рантайм-код, дублирование логики между ним и `build_mock_fixtures.py` — вопрос
  code-review/simplify, а не dead-code (обе копии живые и вызываются).
- **`backend/.probe-cache/`** — проверено: `git ls-files | grep probe-cache` пусто, `.gitignore`
  содержит `.probe-cache/`, `git status --ignored` подтверждает каталог как ignored, не tracked. Внутри
  лежат рабочие файлы `need_ids.txt`, `probe_ids.txt`, `flight_match_*.txt`, `flight_matches.txt`
  (~19 МБ) — это локальный кеш инструмента этапа 1, полностью gitignored, в индекс не попал и в диф
  не входит. Не dead code репозитория (эти файлы не в git вообще), но гигиенический риск за пределами
  этого чекера — не блокер отчёта.

## Что не подтвердилось / не проверялось

- Не гонял реальный `pytest`/`seed_mock` в контейнере (агент без доступа к `docker compose exec`) —
  выводы о поведении `MockProvider`/`get_team`/`get_squad` основаны на статической трассировке кода,
  не на рантайм-проверке. Присвоение `self._teams` из фикстур помечено «средняя» уверенность именно
  поэтому, а не «высокая».
