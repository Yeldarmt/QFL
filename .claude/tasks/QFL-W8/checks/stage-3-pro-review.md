# pro-review — QFL-W8, этап 3 «Очки игрока за тур, независимые от команд»

Режим: `--stage`. База сравнения: `git diff 919fd4c` (working tree) + untracked из `git status --short`.
Изменённые/новые файлы: `backend/apps/fantasy/models.py`, `backend/apps/fantasy/scoring.py`,
`backend/apps/fantasy/players.py` (new), `backend/apps/fantasy/migrations/0012_*.py` (new),
`backend/tests/test_fantasy_player_points.py` (new), `backend/tests/test_fantasy_adjustments.py`,
`backend/tests/test_fantasy_recalculation.py`, `.claude/tasks/QFL-W8/STAGES.md` (журнал, не код).

## Severity summary
- 🔴 Critical: 0
- 🟠 Major: 0
- 🟡 Minor: 1
- ⚪ Nit: 1

## Findings

[🟡 Minor] backend/apps/fantasy/players.py:13 (vs backend/apps/fantasy/teams.py:124) — коллизия имени `round_points`
  Проблема: в `apps.fantasy` теперь два `round_points` с разными сигнатурами и назначением: `teams.round_points(team, fantasy_round) -> RoundPoints` (расшифровка своей команды по строкам) и новый `players.round_points(fantasy_round) -> dict[int, int]` (итог по всем игрокам тура). Не баг (модули разные, импорт не конфликтует), но любой файл, которому нужны оба (а витрины этапа 6 — прайс-лист/карточка игрока — реалистично будут дёргать и то, и другое), вынужден алиасить импорт, и это на слуху при code review путается с одноимённым методом `FantasyTeam`-слоя.
  Фикс: переименовать новую функцию во что-то однозначное, например `players_round_points` или `points_by_player`, оставив `players.py` без коллизии с `teams.py`.

[⚪ Nit] backend/apps/fantasy/models.py:57 (`form_rounds`) — нет нижней границы
  Проблема: `PositiveSmallIntegerField(default=5)` пропускает `0`; при `form_rounds=0` `form_rounds()` в `players.py` всегда вернёт пустой список туров и форма исчезнет для всех игроков серии без явной ошибки/предупреждения администратору.
  Фикс: `MinValueValidator(1)` на поле (сама БД-константа по-прежнему не хардкодится — это только защита от опечатки в админке).

## Что проверено и опровергнуто (адверсариально)

- **Разрыв очков игрок/команда через `is_voided`.** Командный итог фильтрует `is_voided=False`
  (`recalculation.py:221,469`), новый `_write_player_points` (`scoring.py:421-444`) делает то же
  самое (`if award.is_voided: continue`) на тех же объектах `Award` из того же `round_result`
  — источник общий, фильтр общий, разойтись негде. Подтверждено тестом
  `test_goal_voided_by_var_lowers_player_points`.
- **Поднятие потолка запросов 24→26.** Прочитан `award_round_points`/`recalculate_round`:
  `_write_player_points` вызывается один раз на тур (внутри уже существующего единственного
  вызова `award_round_points` в `recalculate_round`, `recalculation.py:105`) и делает ровно
  2 запроса (`delete` + `bulk_create`) независимо от числа команд. Тест
  `test_writing_totals_does_not_grow_with_the_number_of_teams` явно держит потолок 26 и на
  12, и на 24 командах — утверждение «на тур, а не на команду» подтверждено, а не просто
  продекларировано в докстроке. Поднятие потолка оправдано.
- **Дедуп с этапами 1–2.** Сверил с инвентарём: `audit_assists.py`, `audit_assist_names.py`,
  `audit_minutes.py`, ассист-хелперы в `apps/ingest/mappers.py`, `match_payloads` в
  `probe_source.py` — этот этап их не касается и не пересекается (другой слой: fantasy vs
  ingest/scripts). Дублей нет.
- **`ScoringRules` vs `form_rounds`.** `form_rounds` — поле `FantasySeries`, не ключ в
  `ScoringRules.rules`; в начислении очков (`scoring.py`) не участвует, используется только
  на чтении (`players.py:form_rounds`). §11 (правила начисления только в `ScoringRules`) не
  нарушено — совпадает с решением kickoff №4.
- **Появление игрока вне прайс-листа.** `PlayerRoundPoints` пишется по `round_result.appeared`,
  который не фильтруется по `series_players`/`PlayerPrice` (в отличие от `match_awards`,
  которая наградам без позиции в серии отказывает). Это осознанно по докстроке модели
  («очки за тур есть у каждого, кто выходил на поле») — не дефект, а осознанно более широкий
  набор строк, чем прайс-лист; потребитель этапа 6 фильтрует по своим `player_ids`.
- **Тесты.** `pytest tests/test_fantasy_player_points.py tests/test_fantasy_adjustments.py
  tests/test_fantasy_recalculation.py` — 50 passed. Полный прогон `pytest -q` по всему backend —
  зелёный (exit 0), регрессий нет.
- **Lint/type/migrations.** `ruff check . && ruff format --check .` — чисто (миграция входит в
  `extend-exclude`, отдельный прогон ruff по явному пути миграции даёт ложные E501 — не в счёт).
  `mypy .` — `Success: no issues found in 203 source files`. `makemigrations --check --dry-run` —
  `No changes detected`, миграция `0012` соответствует состоянию моделей.
- **PROTECT на `player`, `SmallIntegerField` на `points`** — согласованы с `FantasyPointsEntry`
  (та же пара решений в существующей модели), не расхождение конвенции.
- **`players.py` без потребителя** — ожидаемо по брифу этапа (витрины на этапе 6), сам модуль
  укладывается в «сервисы вне DRF-вьюх» (§11) и не завязан ни на один view/serializer.

## Вердикт

**Approve.** Ядро этапа (новая модель, запись в `award_round_points`, чтение в `players.py`,
рост потолка запросов) реализовано корректно и симметрично командному подсчёту, включая
самый рискованный момент — синхронность `is_voided` между игроком и командой. Единственный
риск — не в этом дифе, а в будущем: коллизия имени `round_points` между `teams.py` и
`players.py` аукнется на этапе 6, когда оба модуля понадобятся в одном месте; исправить
недорого до, а не после того как импорт разрастётся по вьюхам.

**Проверено:** полный диф этапа (models.py, scoring.py, players.py, migration 0012, 3 тест-файла)
прочитан целиком; adversarial-перепроверка is_voided-симметрии и бюджета запросов с реальным
кодом `recalculation.py`; сверка дублей с инвентарём этапов 1–2; `pytest` (точечно + весь backend),
`ruff`, `mypy --strict`, `makemigrations --check` — все зелёные.
