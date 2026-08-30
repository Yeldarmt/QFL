# Dead-code — QFL-W4, этап 3 «Идемпотентный пересчёт и отмены после VAR»

База сравнения: `git diff c1e5225 -- backend/ docs/ .env.example` (рабочее дерево, не закоммичено) +
untracked-файлы этапа (`git status --porcelain`): `apps/fantasy/recalculation.py`, `apps/fantasy/tasks.py`,
`apps/fantasy/management/commands/setup_fantasy_schedule.py`, `apps/fantasy/migrations/0003_fantasypointsentry_is_voided.py`,
`tests/test_fantasy_recalculation.py`.

## Итог

**0 удалить / 1 под вопросом.** Осиротевшего кода из-за этого дифа не найдено: `ruff check .`
по всему backend (включая F401/F841) — `All checks passed!`, все проверяемые оркестратором
символы имеют вызывающую сторону.

## Проверено пунктами из задания

| # | Что | Где | Почему могло осиротеть | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | Фикстуры `series`, `fantasy_round`, `match`, класс `Squad`, фикстура `squad` | перенесены из `tests/test_fantasy_scoring.py` в `tests/conftest.py` | могли остаться дублями или неиспользуемым импортом в исходном файле | `git diff` по обоим файлам построчно: в `test_fantasy_scoring.py` определения удалены целиком, добавлен `from tests.conftest import Squad`; импорты `Tournament`, `PlayerPrice`, `ScoringRules`, `Decimal`, `datetime/UTC`, `starting_rules` убраны вместе с телами фикстур. `ruff check tests/test_fantasy_scoring.py tests/conftest.py` — чисто (unused-import поймал бы) | высокая |
| — | `fantasy_team_factory` (новая фикстура в conftest.py) | `tests/conftest.py:156` | добавлена этим этапом — могла остаться неиспользуемой | `grep -rn fantasy_team_factory tests/` — 8 тестов в `test_fantasy_recalculation.py` вызывают её | высокая |
| — | `live_events` как источник событийных наград в `scoring.py` | `apps/fantasy/scoring.py` | `_event_awards` теперь читает `match.events.all()`, а не `live_events(match)` — можно было ожидать, что `live_events` осиротел | `live_events` по-прежнему единственный источник для `_time_awards` (участие/сухой матч/пропущенные, которые обязаны игнорировать отменённые события) — вызов на `scoring.py:105`; в `apps/ingest/aggregation.py` `live_events` остаётся публичной, второй вызывающий — сезонная статистика (вне дифа). Ветка не недостижима: оба пути (voided-aware цикл по `match.events.all()` и live-only `live_events`) используются разными видами наград | высокая |
| — | `apps/fantasy/recalculation.py`: `recalculate_round`, `recalculate_active_rounds`, `RoundRecalculation` (+ `.skipped`, `.changed`), `postponed_gap`, `TERMINAL_MATCH_STATUSES`, `derive_status` | новый модуль | новый модуль целиком не может осиротеть сам по себе, но экспортируемое могло остаться без вызывающей стороны | `grep -rn` по каждому символу: `recalculate_round` — вызывается из `tasks.py:30` и 10+ раз из `test_fantasy_recalculation.py`; `recalculate_active_rounds` — из `tasks.py:57`; `RoundRecalculation`/`.skipped` — читаются в `tasks.py:37,44` и в тесте `test_fantasy_recalculation.py:199`; `postponed_gap`/`TERMINAL_MATCH_STATUSES` — используются внутри `derive_status` в том же файле; `derive_status` — вызывается из `_apply_status` и напрямую из 6 тестов | высокая |
| — | `apps/fantasy/tasks.py`: `recalculate_round_points`, `recalculate_active_rounds_task` | новый модуль | Celery-задачи могли остаться без триггера | `recalculate_active_rounds_task` зарегистрирована в расписании (`setup_fantasy_schedule.py:24`, имя `fantasy.recalculate_active_rounds`) — не мертва. `recalculate_round_points` (задача на один тур) вызывающей стороны в коде НЕ имеет: `grep -rn "recalculate_round_points\|\.delay("` по всему backend — ни одного вызова, ни admin-action, ни сигнала, ни записи в расписании | см. «под вопросом» |
| — | `test_voided_event_brings_no_points` | переименован в `test_voided_event_is_awarded_but_marked` | старое имя могло остаться в другом месте (докстрока, STAGES.md, grep-фильтр CI) | `grep -rn "test_voided_event_brings_no_points"` по всему репозиторию (включая `.claude/`) — 0 совпадений | высокая |

## Под вопросом

- `apps/fantasy/tasks.py::recalculate_round_points(round_id)` — Celery-задача на пересчёт одного тура объявлена (`@shared_task(name="fantasy.recalculate_round_points")`), но в коде её никто не вызывает (`.delay()`/`.apply_async()` нет нигде, admin-экшена или сигнала на конкретный тур в этом этапе не добавлено) и она не покрыта тестом напрямую (тестируется только через `recalculate_round`, который дублирует её тело без Celery). Не отнёс в «удалить»: это не осиротевший символ (файл `tasks.py` только добавлен этим этапом, а не является остатком удалённого), а заранее заведённый по спеке task-объект — `recalculate_round_points` явно назван в `.claude/tasks/QFL-W4/FEATURE-MAP.md:164,315,399` и `STAGES.md:46` как часть §6.4/§4.3, наряду с `lock_fantasy_round`, `finalize_round`, `send_deadline_reminders`, которые появятся на следующих этапах. Не хватило: подтверждения, что триггер (webhook на VAR-правку конкретного матча / admin-action «пересчитать этот тур») запланирован на этап 3 или сдвинут дальше — стоит свериться с STAGES.md/автором перед PR, не пропущен ли пункт этапа.

## Осознанно оставлено

- `apps/fantasy/tasks.py::recalculate_round_points` — публичная точка входа Celery по имени задачи (`fantasy.recalculate_round_points`), заявленная в FEATURE-MAP.md §6.4 как часть плана недели 4; вызывающая сторона (триггер на конкретный тур) — работа последующего этапа, не мёртвый код этого.
- `apps/ingest/aggregation.py::live_events` — остаётся публичной и единственной формулой «событий без отменённых» для расчётов по времени на поле; для событийных наград теперь параллельно используется `match.events.all()`, потому что voided-события обязаны попасть в расшифровку помеченными, а не исчезнуть. Обе точки входа нужны разным видам наград, не дублируют друг друга.
- Локальные фикстуры `series`/`fantasy_round` в `tests/test_fantasy_models.py` и `match` в `tests/test_ingest_aggregation.py`/`tests/test_matches_models.py`, совпадающие по имени с новыми фикстурами `conftest.py`, — файлы не входят в диф этапа 3 (не изменены), это стандартное затенение pytest-фикстур на уровне файла, а не дубль, возникший из-за этой задачи.

## Что смотрел, но не нашёл проблем

- Полный `ruff check .` по backend (ловит F401 unused import, F841 unused variable) — чисто.
- `apps/fantasy/admin.py`, `apps/fantasy/models.py`, `apps/ingest/mappers.py`, `apps/ingest/alerts.py`, `config/settings/base.py`, `.env.example`, `pyproject.toml`, `docs/fantasy-rules.md` — все изменения аддитивны (новое поле `is_voided`, новый `AlertKind.DUPLICATE_EVENT`, новая настройка `QFL_FANTASY_POSTPONED_GAP_DAYS`, новая админка `FantasyRoundAdmin`), ничего не заменяет прежний код так, чтобы что-то осиротело.
- Ассетов/локалей/barrel-файлов в области этого этапа нет (чистый Python-бэкенд).
