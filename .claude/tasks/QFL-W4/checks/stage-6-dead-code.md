# Dead code — QFL-W4, этап 6

**Область.** Этап 6 ничего не удалял и не переименовывал — он только добавил три новых,
не отслеженных git'ом файла: `backend/scripts/verify_fantasy_round.py` (1115 строк),
`backend/tests/test_fantasy_verification.py`, `docs/fantasy-verification.md`. Осиротевшего
пре-существующего кода искать негде (диф этапа — сплошные добавления), поэтому проход шёл по
методологии «мёртвое внутри добавленного»: неиспользуемые константы/поля/функции в новом
скрипте, недостижимые ветки, битые ссылки в новой документации.

## Найдено — удалить (1)

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | Константа `BENCH_SIZE = 4` | `backend/scripts/verify_fantasy_round.py:84` | Объявлена и ни разу не использована. Скамейка сверки собирается в `compose()` (строки 489–492) явным литералом — один вратарь плюс цикл по трём позициям (`DEF`, `MID`, `FWD`) без обращения к константе; результат численно совпадает (4 игрока), но код к `BENCH_SIZE` не привязан. | `grep -n "BENCH_SIZE\b" backend/scripts/verify_fantasy_round.py` — 1 совпадение (только объявление); `grep -rn "BENCH_SIZE" backend/ docs/` — та же единственная строка нигде в остальном репо не встречается; `ruff check scripts/verify_fantasy_round.py` в контейнере `web` проходит чисто, но это ожидаемо: ruff по умолчанию не помечает неиспользуемые module-level константы (F841 ловит только локальные переменные) — находка подтверждена вручную, не инструментом. | Высокая |

## Под вопросом

Ничего не осталось непроверенным на разумном уровне усилий — по каждому пункту ниже проверка
доведена до конца (см. раздел «Осознанно оставлено»), список пуст.

## Осознанно оставлено

- **Весь блок «своя копия справочников» (`FULL_TIME`, `CLEAN_SHEET_FROM`, `CONCEDED_STEP`, `CAPTAIN_DOUBLE`, `CAPTAIN_TRIPLE`, `STATUS_FINISHED`, `STATUS_TECHNICAL_DEFEAT`, `STATUSES_LIVE`, `TYPE_*`, `TYPES_SCORING`, `TYPES_SENT_OFF`, `RULE_OF_EVENT`, `RULE_*`, `POSITION_*`, `STARTING_SIZE`, `MIN_DEFENDERS`, `MIN_FORWARDS`, `VAR_TEAM_LABEL`)** — намеренный дубль констант рантайма (`apps/fantasy/scoring.py`), задокументированный в докстринге модуля как условие независимости сверки; каждая из них использована минимум один раз в теле скрипта (проверено построчным grep по каждому имени) — это не мёртвый код, а конструкция задачи.
- **`TYPE_GOAL` и `TYPE_PENALTY_GOAL`** — на первый взгляд используются только для сборки `TYPES_SCORING`, но это и есть их единственное назначение по конструкции (тип события всегда проверяется через принадлежность к `TYPES_SCORING`/`RULE_OF_EVENT`, а не напрямую); `TYPES_SCORING` используется дальше в `conceded_by` и `match_points` — цепочка живая.
- **`HAND_POINTS` / `HAND_MATCH`** — нижний якорь цепочки «руки → независимый счёт → движок», используется в `check_hand_table`; не мёртвый код, хотя данные жёстко зашиты — так и задумано докстрингом.
- **Публичные функции скрипта, не вызываемые внутри самого файла напрямую из `main()`/`verify()` (`load_match`, `match_points`)** — используются извне: `backend/tests/test_fantasy_verification.py:21` импортирует именно их (`from scripts.verify_fantasy_round import load_match, match_points`). Публичный интерфейс модуля для теста, не мёртвый код. Проверено импортом в тесте и наличием обеих функций в `verify_fantasy_round.py`.
- **Ссылки в `docs/fantasy-verification.md`** — все проверены и существуют: `backend/scripts/verify_fantasy_round.py` (сам скрипт), `docs/ingest-verification.md` (упомянут дважды, файл на месте), `backend/tests/test_fantasy_verification.py`, команда `docker compose exec -T web python -m scripts.verify_fantasy_round --round 22` (сигнатура CLI совпадает с `argparse` в `main()`: `--round`, `--season`). Битых путей и команд не найдено.
- **Импортированные внутри функций модели/утилиты Django** (`FantasySeries`, `PlayerPrice`, `ScoringRules`, `FantasyRound`, `FantasyRoundMatch`, `FantasySquad`, `FantasyTeam`, `FantasyTransfer`, `FantasyPointsEntry`, `FantasyRoundScore`, `Match`, `MatchEvent`, `Player`, `recalculate_round`, `starting_rules`, `CaptureQueriesContext`) — каждая проверена на существование в соответствующем модуле (`backend/apps/fantasy/models.py`, `backend/apps/fantasy/recalculation.py`, `backend/apps/fantasy/management/commands/setup_scoring_rules.py`, `backend/apps/matches/models.py`, `backend/apps/catalog/models.py`) и на использование в теле функции, куда она локально импортирована — ни одного мёртвого локального импорта.
- **`RoundRecalculation.changed`**, прочитанный в `verify()` (`result.changed`) — поле существует в дата-классе `backend/apps/fantasy/recalculation.py:69`, не мёртвая ссылка.
- **Датаклассы `Slot`, `Event`, `MatchData`, `Diff`, `Report`, `PlannedTeam`** — все поля каждого датакласса грепнуты по имени (`.player_id`, `.team_id`, `.is_starter`, `.pk`, `.minute`, `.event_type`, `.related_player_id`, `.assist_player_id`, `.is_voided`, `.status`, `.slots`, `.events`, `.label`, `.starters`, `.bench`, `.captain`, `.vice_captain`, `.counted`, `.captain_multiplier`, `.transfer_cost`, `.chip`, и все поля `Report`) — у каждого есть хотя бы одна точка чтения помимо объявления.

## Что смотрел

- Полное построчное чтение всех трёх новых файлов.
- Grep по каждой module-level константе и по каждому полю каждого dataclass в `verify_fantasy_round.py` — на предмет использования внутри файла.
- Grep по всему репозиторию (`backend/`, `docs/`) на предмет использования `BENCH_SIZE` и упоминания путей/команд/скриптов, на которые ссылается `docs/fantasy-verification.md`.
- `docker compose exec -T web ruff check scripts/verify_fantasy_round.py tests/test_fantasy_verification.py` — чисто (ruff не ловит неиспользуемые module-level константы по умолчанию, что и объясняет, почему `BENCH_SIZE` прошёл линт).
- Сверка импортов теста (`test_fantasy_verification.py`) с реальными символами в `apps/fantasy/scoring.py`, `apps/fantasy/models.py`, `tests/conftest.py`.
- Трассировка ветвлений в ключевых функциях (`played_to`, `time_on_pitch`, `_was_on_pitch`, `match_points`, `plan_teams`, `verify`, `main`) — недостижимых веток не найдено.

## Итого

**1 удалить / 0 под вопросом.**
