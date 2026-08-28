# Dead code — QFL-W2, этап 3 (ingest tasks + агрегация)

База сравнения: `git diff a27b938` (треканые файлы) + untracked (`apps/ingest/tasks.py`,
`apps/ingest/aggregation.py`, `apps/ingest/alerts.py`, `apps/ingest/management/*`,
миграция `standings/0002`, новые тесты).

## Удалить

Ничего. Все проверенные символы этого этапа имеют подтверждённого потребителя.

## Под вопросом

Ничего не осталось неподтверждённым за разумное время — по каждому пункту чек-листа
удалось дойти до конкретного call-site или строкового связывания (имя Celery-задачи ↔
запись в `SCHEDULE`).

## Осознанно оставлено

| Что | Где | Почему выглядит подозрительно | Почему живое |
|---|---|---|---|
| `MockProvider` + `apps/providers/fixtures/` | `apps/providers/mock.py`, `apps/providers/fixtures/loader.py` | Появился настоящий `ScraperProvider` и реальные Celery-задачи ingest | `QFL_DATA_PROVIDER=mock` — дефолт в `settings/base.py`; используется `seed_mock` (management-команда), `test_seed_mock.py`, `test_providers.py`, `scripts/build_mock_fixtures.py`. Провайдер дев/тестового контура, не дублирует ingest-путь |
| `Device` (`apps/devices/models.py`) | модель без единого writer'а | Этап добавил слой ingest — можно было ожидать заполнения | Это заготовка недели 5 (пуш-уведомления), появилась в W1 (`75f3ec7`), этим дифом не тронута — вне области проверки (пре-существующая, не осиротела из-за этой задачи) |
| `MatchEvent.voided_reason` | `apps/matches/models.py:170` | Рядом `is_voided` активно читается в `aggregation.py` (`events.filter(is_voided=False)`) | Поле существует с W1, писателя нет и в этом дифе не появилось — пре-существующий недописанный кусок, не в скоупе этапа |
| Management-команды `backfill_season`, `setup_ingest_schedule` | `apps/ingest/management/commands/` | Не вызываются из Makefile/docker-compose | Ops-команды по докстрингу («разовый обход», «идемпотентно») — запускаются вручную, это ожидаемый способ вызова management-команд, не автоматика |

## Проверка по пунктам задания

1. **`apps/ingest/tasks.py`** — все перечисленные символы и константы имеют потребителя
   внутри модуля: `is_matchday` → `_idle_throttled`/`_mark_idle_run`; `_idle_throttled`/
   `_mark_idle_run` → `sync_matches`/`sync_standings`; `_alert_for` и
   `_watch_response_times` → все 4 sync-задачи; `_tournament` → `rebuild_player_stats`;
   `_ingest_match_details` → `sync_matches`; `_matches_near_kickoff` → `sync_matches`;
   `_live_matches` → `sync_live_matches`. `KICKOFF_WINDOW` → `_matches_near_kickoff`;
   `MATCHES_IDLE_INTERVAL_SEC`/`STANDINGS_IDLE_INTERVAL_SEC` → соответствующие
   `_mark_idle_run(...)`; `SEASON`/`TOURNAMENT_SLUG` — во всех задачах. Дополнительно
   имена задач (`name="ingest.sync_*"`) совпадают строка-в-строку с `SCHEDULE` в
   `management/commands/setup_ingest_schedule.py` — подтверждено grep.
   Проверено: чтение файла целиком + `grep -rn` по `backend` на каждое имя.

2. **`apps/ingest/aggregation.py`** — `PlayerTotals.teams` пишется в
   `collect_season_totals` (`entry.teams.add(slot.team_id)`) и читается в
   `rebuild_player_season_stats` (`next(iter(entry.teams), None)`). `OnPitch.minutes`
   читается в `collect_season_totals` (`entry.minutes_played += interval.minutes`,
   сравнение с `CLEAN_SHEET_MINUTES`). `collect_season_totals` вызывается из
   `rebuild_player_season_stats`, та — из `tasks.rebuild_player_stats`, задача
   зарегистрирована в `SCHEDULE`. `_conceded_while_on_pitch`/`_team_conceded` вызываются
   внутри `collect_season_totals`. Все константы (`FULL_TIME_MINUTE`,
   `CLEAN_SHEET_MINUTES`, `DEFENSIVE_POSITIONS`, `GOAL_TYPES`, `DISMISSAL_TYPES`)
   используются в теле файла. Проверено: чтение файла целиком.

3. **`apps/ingest/alerts.py`** — все 5 значений `AlertKind` используются:
   `EMPTY_DATA` в `tasks.sync_catalog`/`sync_matches`; `SLOW_RESPONSE` в
   `_watch_response_times`; `STRUCTURE_CHANGED`/`SOURCE_UNAVAILABLE`/`INGEST_FAILED` — в
   `_alert_for` по типу исключения. `context` передаётся `send_alert` из всех
   call-site'ов `_alert_for`/`_watch_response_times`/`EMPTY_DATA` в tasks.py и
   форматируется в `send_alert` (`" ".join(f"{key}={value}"...)`). Проверено: grep по
   `AlertKind\.` в `tasks.py`, чтение `alerts.py` целиком.

4. **W1-заготовки:**
   - `PlayerSeasonStats` — теперь наполняется: `aggregation.rebuild_player_season_stats`
     → `PlayerSeasonStats.objects.update_or_create(...)`, вызывается задачей
     `rebuild_player_stats`, задача в `SCHEDULE`. Подтверждено.
   - `Device` — по-прежнему пуст, ни одного writer'а в `apps/devices` или `apps/ingest`.
     Пре-существующее (W1), не в скоупе.
   - `Match.protocol_url`/`live_phase`/`home_kit_color` — пишутся в
     `apps/ingest/mappers.py` (`upsert_match`/`apply_match_details`) из
     `MatchDTO`/`MatchDetailsDTO`, которые парсер (`apps/providers/kff/parsers.py`)
     заполняет из `live_phase`/`protocol_url`/`kit_color`. Путь вызова: `tasks.sync_matches`
     → `upsert_match`/`_ingest_match_details`; `tasks.sync_live_matches` →
     `apply_match_details`. Подтверждено.
   - `MatchEvent.voided_reason` — писателя нет и в этом дифе не появился. Пре-существующее
     (W1), не в скоупе.
   - `Standing.zone`/`form` — пишутся в `mappers.upsert_standings` (`"zone": row.zone`,
     `"form": row.form`), вызывается `tasks.sync_standings`, задача в `SCHEDULE`.
     Подтверждено.

5. **Перенос измерения времени:**
   - `_watch_duration` — 0 упоминаний по всему репо (`grep -rn` — пусто). Осиротевший код
     полностью удалён вместе со своим единственным call-site — подтверждено отсутствием
     следов, а не «забыли удалить».
   - `_note_response_time` — новый метод `KffClient`, вызывается из `_request_once`
     (`self._note_response_time(current, time.monotonic() - started_at)`). Живой.
   - `import time` в `tasks.py` — отсутствует (в файле нет `import time`, только
     `datetime.timedelta`). Хвостового неиспользуемого импорта нет.
   - `THROTTLE_CACHE_KEY` — 0 упоминаний по репо. Подтверждено, что не осталось ссылок
     после удаления (текущие константы называются `MATCHES_THROTTLE_KEY`/
     `STANDINGS_THROTTLE_KEY` — это отдельные, живые константы, не путать).
   - `QFL_SLOW_RESPONSE_SEC` — читается в `KffClient._note_response_time`
     (`if seconds <= settings.QFL_SLOW_RESPONSE_SEC`), задаётся в `settings/base.py`,
     покрыт тестом `test_kff_client.py::test_slow_response_is_counted`. Живая.
   Проверено: `grep -rn --include="*.py"` по всему `backend` на каждое имя.

6. **`MockProvider`/фикстуры** — см. раздел «Осознанно оставлено»: остаются дефолтным
   провайдером разработки/тестов (`QFL_DATA_PROVIDER=mock` по умолчанию), используются
   `seed_mock`, тестами и `scripts/build_mock_fixtures.py`. Настоящие ingest-задачи их не
   заменяют, а работают поверх любого `DataProvider` через `get_provider()`.

7. **Файлы** — `management/commands/backfill_season.py` и
   `management/commands/setup_ingest_schedule.py` новые, оба содержательны и не дублируют
   существующее. Миграция `standings/0002_remove_standing_standing_unique_position_and_more.py`
   соответствует правке `Standing.Meta.constraints` (добавление `deferrable=DEFERRED`) —
   не мусорная. Временных/сгенерированных файлов не найдено.
