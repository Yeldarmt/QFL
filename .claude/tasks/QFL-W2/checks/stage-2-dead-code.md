# Dead code — QFL-W2, этап 2

База сравнения: `git diff 4d5a6b9` (коммит этапа 1) + untracked (`parsers.py`, `test_kff_parsers.py`,
`test_kff_provider.py`, `migrations/0002_...`).

## Итог: 0 удалить / 2 под вопросом

Ничего осиротевшего этот диф не оставил: `ScraperProvider` реализован через `parsers.py`,
все новые символы имеют потребителей (провайдер и/или тесты), а замена ручных
циклов записи полей на `_apply_updates` в `mappers.py` — чистая, без хвостов старого кода.

| # | Что | Где | Почему могло осиротеть | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | (пусто — удалять нечего) | | | | |

## Под вопросом

1. **`backend/scripts/build_mock_fixtures.py`** — собственная карта `EVENT_TYPE_MAP` и
   функции `team_payload`/`stadium_payload`/сборка `match_record` теперь дублируют логику
   `apps/providers/kff/parsers.py` (`EVENT_TYPES`, `team_from_center`, `stadium_from`,
   `match_from_center`). Скрипт не осиротел буквально: он не в этом дифе (последний раз
   правился в `4d5a6b9`, не в текущих изменениях), запускается вручную
   (`python -m scripts.build_mock_fixtures`), нигде программно не импортируется — как и
   раньше — и его выход (`apps/providers/fixtures/season_2026.json`) по-прежнему читает
   `fixtures/loader.py` и использует `seed_mock`/`MockProvider`/тесты (`test_seed_mock.py`,
   `test_providers.py`). Назначение («воспроизводимый инструмент», решение недели 1) не
   потеряно. То, что осталось непроверенным для «удалить»: не решение чекера, а вопрос
   архитектуры — стоит ли скрипту в будущем PR переиспользовать `parsers.py`, чтобы не
   держать вторую копию `EVENT_TYPE_MAP`. Это дублирование, а не мёртвый код; в отчёт как
   «удалить» не включаю, т.к. функции скрипта имеют вызовы внутри самого скрипта (`build()`
   вызывает `team_payload`, `stadium_payload`; `main()` — `build()`).
2. **`backend/scripts/audit_event_types.py`** — `match_payloads()` действительно дублирует
   по форме то, что теперь делает `ScraperProvider.get_match_details` (тот же `flight` +
   `json_after` по `matches:{id}:ru:detail`/`:events`). Файл не менялся в этом дифе (последняя
   правка — `9722898`, до базы сравнения). Независимость выглядит оправданной: аудит
   намеренно обходит диапазон id **без фильтра по `season_id`** и ловит `PageNotFoundError`
   как штатный «skip» (дыры в нумерации всех сезонов сразу), тогда как
   `ScraperProvider.get_match_details` требует известный `season_id` и падает
   `RscFormatError` на незнакомом сезоне — это разное поведение для разных целей
   (разовый аудит по всему сайту vs. рантайм одного сезона). Не факт, что дублирование
   стоит устранять сейчас, но и не факт, что не стоит — вне области этого чекера
   (это дизайн-вопрос, не осиротевший код); отмечаю как «под вопросом» на будущее ревью,
   не как находку.

## Осознанно оставлено

- **Все 17 символов `parsers.py`** (`teams_from_center`, `team_from_center`,
  `team_from_overview`, `match_from_center`, `matches_from_center`, `match_from_detail`,
  `match_details_from`, `stadium_from`, `lineup_slots`, `match_events`, `standings_from`,
  `players_from_team`, `match_ids_from_sitemap`, `kickoff_at`, `match_status`,
  `EVENT_TYPES`, `POSITIONS`) — живые: у каждого есть либо прямой вызов из
  `ScraperProvider` (`provider.py`: `matches_from_center`, `teams_from_center`,
  `match_details_from`, `standings_from`, `team_from_overview`, `players_from_team`,
  `match_ids_from_sitemap`), либо внутренний вызов из другой функции `parsers.py`
  (`match_from_center`/`match_from_detail` вызывают `stadium_from`, `kickoff_at`,
  `match_status`; `match_details_from` вызывает `lineup_slots`/`match_events`;
  `lineup_slots`/`players_from_team` используют `POSITIONS`; `match_events` использует
  `EVENT_TYPES`), плюс прямое покрытие тестами в `backend/tests/test_kff_parsers.py`.
  Проверено: `grep -rn` по `backend/apps` и `backend/tests` на каждое имя.
- **`build_mock_fixtures.py` целиком** — не осиротел: остаётся «воспроизводимым
  инструментом» решения недели 1, выход по-прежнему потребляется `fixtures/loader.py` →
  `MockProvider` → `seed_mock`/тесты API. Дублирование с `parsers.py` зафиксировано выше
  как «под вопросом», не как мёртвый код.
- **`audit_event_types.py` целиком** — самостоятельный CLI-инструмент аудита за пределами
  рантайм-провайдера, использует общий `probe_source.fetch`/`client.py`/`rsc.py`, но
  логику выборки не делит с `ScraperProvider` по конструкции (весь диапазон id, без
  привязки к сезону). Не в этом дифе.
- **`MockProvider` и фикстуры недели 1** (`apps/providers/mock.py`,
  `apps/providers/fixtures/*`) — не осиротели с приходом `ScraperProvider`: оба провайдера
  зарегистрированы в `factory.PROVIDERS`, переключение — через `QFL_DATA_PROVIDER`,
  `MockProvider` нужен `seed_mock` и тестам API (этап 4). Проверено: `grep -rl
  MockProvider` — 6 живых потребителей (`factory.py`, `mock.py`, `seed_mock.py`,
  `fixtures/__init__.py`, `test_seed_mock.py`, `test_providers.py`).
- **`backend/tests/fixtures/rsc/match_slice.txt`** — не осиротел: используется
  `backend/tests/test_kff_rsc.py` (`FIXTURE = ... / "match_slice.txt"`), файл этим дифом
  не тронут. Новый хелпер `rsc_page()` в `test_kff_provider.py` — генератор RSC-страниц
  для тестов провайдера, независимая от файловой фикстуры вещь; замены друг друга не
  подразумевают.
- **`_apply_updates` в `mappers.py`** — используется всеми четырьмя upsert-функциями
  (`upsert_stadium`, `upsert_team`, `upsert_player`, `upsert_match`); старый цикл
  `for field, value in fields.items(): setattr(...)` в каждой из них заменён на
  `_apply_updates`, хвостов старого кода не осталось (проверено построчным диффом
  `git diff 4d5a6b9 -- backend/apps/ingest/mappers.py`). `upsert_standings` его не
  использует — вне области дедкода (другой паттерн записи, не тронут этим дифом).
- **`cache` импорт и `pytest` импорт в `test_kff_client.py`** — после удаления локальной
  фикстуры `clear_cache()` (перенесена в `conftest.py` как `isolated_cache`) импорт
  `cache` остаётся живым: используется в теле тестов (`cache.get`, `cache.delete`,
  `cache.add`). Не осиротел.
- **Untracked временные файлы** — только `backend/.probe-cache/` (в `.gitignore`,
  не коммитится) и `backend/.mypy_cache/*` (кеш инструмента). Мусора для отчёта нет.

## Что смотрел

- `git diff 4d5a6b9` по всем 5 изменённым файлам (`mappers.py`, `matches/models.py`,
  `providers/dto.py`, `kff/provider.py`, `tests/conftest.py`, `tests/test_kff_client.py`)
  + untracked (`kff/parsers.py`, `test_kff_parsers.py`, `test_kff_provider.py`,
  `migrations/0002_alter_matchevent_event_type.py`).
- Каждый символ `parsers.py` — `grep -rn '\bимя\b'` по `backend/apps` и `backend/tests`.
- `backend/scripts/build_mock_fixtures.py` и `audit_event_types.py` — не изменены этим
  дифом; проверил их текущих потребителей и выход через `Makefile`, `docs/data-audit.md`,
  `fixtures/loader.py`.
- `MockProvider`/фикстуры — `grep -rl MockProvider` по всему `backend/`.
- `match_slice.txt` — `grep -rn match_slice backend`.
- Untracked/временные файлы — `git status --porcelain --ignored`.
