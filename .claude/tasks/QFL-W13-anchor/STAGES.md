# QFL-W13-anchor: ручной якорь сверки очков на фикстуре чистого стенда
Figma: нет (logic-only, design_source: none)  Ветка: `feature/QFL-W13-anchor`  Контексты: backend
Обновлено: 2026-10-07

## Статус: этапы 1–3 закрыты (`9db0106`, `1f91d2c`, `7f49ee7`), PR.md готов, ждёт пуша и PR

Вход вместо FEATURE-MAP: исследование 2026-10-07 (журнал `.claude/tasks/QFL-W13/STAGES.md`) и решение
пользователя «1 + 2» от 2026-10-07. Фича — один скрипт и один модуль, отдельная карта не строилась.

Что есть:
- `backend/scripts/verify_fantasy_round.py` — сверка «руки → независимый счёт → движок»; ручные таблицы
  `HAND_POINTS_R1` («Актобе — Тобыл»), `HAND_POINTS_R2` («Улытау — Кызылжар»), `HAND_POINTS_22`
  («Атырау — Окжетпес»), реестр `HAND_ANCHORS`; `verify(season, round, report)` работает по БД.
- `backend/apps/monitoring/independent_scoring.py` — независимый счёт (вынесен в W13).
- `backend/apps/monitoring/fantasy_audit.py` — докстринг обещает «ручная таблица остаётся нижним
  якорем — в тестах», но теста нет: якорь проверяется только запуском скрипта руками.
- `backend/tests/test_fantasy_verification.py` — независимый счёт против движка на синтетике;
  ручных таблиц не касается.
- Фикстура `apps/providers/fixtures/season_2026.json`: туры 1, 2, 23–26. **Тура 22 в ней нет и не было
  ни в одной ревизии** (`git log -S`), а `--round` по умолчанию = 22.
- CI `.github/workflows/backend.yml`: шаг `pytest` — новый тест попадёт туда без правки воркфлоу.

## Этапы

### Этап 1: ручные таблицы туров 1–2 под позиции фикстуры  `logic-only`  [status: done]
Коммит: `9db0106`
Решения: эталонные числа меняются только решением пользователя — оно принято 2026-10-07.
Решения (kickoff 2026-10-07): позиции четырёх игроков сверены с фикстурой (Асранкулов MID, Жагоров DEF, Сиссе MID,
Анане MID); прогон — на отдельной базе `qfl_anchor`.
Полная запись: STAGES-ARCHIVE.md — «Этап 1: ручные таблицы туров 1–2 под позиции фикстуры  `logic-only`  [status: done]»

### Этап 2: тест якоря туров 1–2 в CI  `logic-only`  [status: done]
Коммит: `1f91d2c`
Решения (kickoff 2026-10-07): полный `verify()` в тесте и в контр-тесте (≈5 с на тур); туры — явный `(1, 2)`,
переход на `sorted(HAND_ANCHORS)` — в этапе 3; AC-2.5 — разовым прогоном против `9db0106^`.
Полная запись: STAGES-ARCHIVE.md — «Этап 2: тест якоря туров 1–2 в CI  `logic-only`  [status: done]»

### Этап 3: убрать якорь тура 22, умолчание — тур 1  `logic-only`  [status: done]
Коммит: `7f49ee7`
Решения: 2026-10-07 — пользователь выбрал «убрать, по умолчанию тур 1».
Решения (kickoff 2026-10-07): `docs/fantasy-verification.md` не переписан — строка в «Как повторить»; тур 22 ingest-сверки вне этапа.
- [x] commit: `7f49ee7`
Полная запись: STAGES-ARCHIVE.md — «Этап 3: убрать якорь тура 22, умолчание — тур 1  `logic-only`  [status: done]»

## Финальные проверки (после всех этапов)
- [x] full-checks: ruff + format 0, mypy 0 (266 файлов), pytest 1137 passed (baseline 1075) — на `7f49ee7`, `run-check.mjs`, 287 с
- [x] floor-guard: чисто, +559/−83 от merge-base `16cde8c`
- [x] pro-review whole-branch (opus): Approve with comments — 🟡1 починен, ⚪1 (`.bak`) снят; `checks/pro-review-branch.md`
- [x] security-review: находок нет — новых входов, SQL, файлового/сетевого I/O и секретов в дифе нет
- [x] metrics-guard      (skip — `bundle_size` в конфиге нет)
- [x] ds-parity          (skip — нет UI)
- [x] dead-code: 0 удалить; `HAND_POINTS` в `docs/fantasy-verification.md:41` — текст отчёта W4, оставлен (решение kickoff этапа 3); `checks/dead-code-branch.md`
- [x] i18n-sweep         (skip — пользовательского текста нет)
- [x] deps-audit         (skip — манифесты не тронуты)
- [x] coverage: три пункта тикета — этапы 1–3, все 11 `AC-*` закрыты
- [x] task-converge: сошлось, 0 находок; `checks/task-converge-branch.md`
- [x] test-plan: `TEST-PLAN.md`
- [x] confirmations: блок «Ожидают подтверждения» пуст
- [x] wrapup: `PR.md`; пуш и PR — вручную пользователем

## Покрытие дизайн-источника
Дизайн-источника нет; покрытие — по пунктам тикета.
| Пункт тикета | Стейты | Этап |
|---|---|---|
| 1. Таблицы туров 1–2 и комментарии под позиции фикстуры | тур 1, тур 2 | 1 |
| 2. Тест якоря в CI на сиде из фикстуры | зелёный, искажённое число | 2 |
| Проверить, жив ли якорь тура 22 → снять | — | 3 |

## Общие элементы (пересечения этапов)
Сверены пары 1–2, 1–3, 2–3.
| Элемент | Этапы | Владелец (строит) | Где лежит |
|---|---|---|---|
| Ручные таблицы `HAND_POINTS_R1/R2` | 1, 2 | 1 (правит), 2 потребляет | `backend/scripts/verify_fantasy_round.py` |
| Реестр `HAND_ANCHORS` | 2, 3 | существующий; 3 меняет состав, 2 параметризуется по нему или по явному списку туров | там же |
| Сид из фикстуры в тесте | 2 | существующий `call_command("seed_mock")` | `tests/test_seed_mock.py`, `tests/conftest.py` |
| Докстринги про якорь (скрипт, `fantasy_audit.py`) | 2, 3 | 2 (место теста), 3 (список туров) | `scripts/`, `apps/monitoring/` |

## ⚠ Ожидают подтверждения пользователя

## Не включено в план
- Пересчёт ручных таблиц на позициях боевого справочника kffleague — решение 2026-10-07: якорь стоит на фикстуре.
- Правки движка и `independent_scoring.py` — они согласованы, сломан только ручной якорь.

## Журнал

Старые записи (6): STAGES-ARCHIVE.md — «Журнал».

- 2026-10-07 — kickoff этапа 2. Замер на тестовой базе pytest-django (в репо не писалось): сид 2,05/2,19 с, полный
  `verify()` 3,48/3,15 с, только `check_hand_table` 0,03/0,04 с; все прогоны дали 0 расхождений. Решено: полный `verify()`
  в зелёном тесте, чтобы CI ловил и дрейф движка, а не только ручные таблицы. AC-2.3 переформулирован: отдельных
  test-настроек нет, весь pytest на dev. AC-2.5 — разовым прогоном, чтобы устаревшие числа не жили в тестах.
- 2026-10-07 — sign-off, этап 2 реализован: `tests/test_fantasy_hand_anchor.py` (3 теста), по строке-ссылке в докстрингах
  скрипта и `fantasy_audit.py`. Прогон: 3 passed за 17,1 с (тур 1 — 5,2 с, тур 2 — 4,9 с, контр-тест — 5,2 с). ruff, format, mypy
  по трём файлам чисты. Отступление от kickoff: контр-тест гоняет тоже `verify()`, а не `check_hand_table` — иначе тест
  повторял бы подготовку данных из `verify()` (+5 с за отказ от дубля). AC-2.5: на скрипте `9db0106^` красный ровно на
  четырёх — Асранкулов, Жагоров, Сиссе (тур 1), Анане (тур 2); прогон на копии в контейнере, рабочее дерево не тронуто.
- 2026-10-07 — stage-check этапа 2: pro-review Approve with comments (⚪2 починены: «пару секунд» → «несколько», устаревшее
  имя `HAND_POINTS` → `HAND_ANCHORS` в докстринге скрипта и, заодно, в `test_fantasy_verification.py`). Отброшено 3. floor-guard
  чист; ruff/format/mypy по файлам чисты; повторный прогон с `test_fantasy_verification.py` — 10 passed. Отчёт `checks/pro-review-2.md`.
metrics: stage=2 checkers=pro-review skipped=figma-compare,devtools-verify,dead-code,i18n-sweep,deps-audit findings=5 dropped=3 iterations=1 fresh=no escalations=0 floor=0 diff=+120/-39
- 2026-10-07 — этап 2 принят пользователем и закоммичен: `1f91d2c`.
- 2026-10-07 — kickoff этапа 3: AC-3.1 переформулирован в разовый прогон (было «проверяется только чтением»); по
  `docs/fantasy-verification.md` пользователь выбрал вариант 1 — отчёт W4 не переписывать, чтобы запись о прошлой сверке
  осталась как есть, а в «Как повторить» добавить строку. Sign-off.
- 2026-10-07 — этап 3 реализован (диф +14/−66, 4 файла). ruff, format, mypy по трём .py чисты; `test_fantasy_hand_anchor.py`
  — 3 passed. AC-3.1: на отдельной базе `qfl_anchor` после `migrate` + `seed_mock` скрипт без `--round` сверил тур 1 —
  «расхождений: 0», код выхода 0; база удалена. AC-3.2: `grep 22` по скрипту, `fantasy_audit.py` и тесту пуст.
- 2026-10-07 — stage-check этапа 3: pro-review Approve (⚪1 починен: общий комментарий раздела «Ручной расчёт» снова связан
  с блоком тура 1 строкой `#`; отброшено 2). dead-code: удалять нечего, его «под вопросом» (F401 не гонялся) закрыт полным
  `ruff check .`. floor-guard чист; ruff/format/mypy по всему бэкенду — 0 (266 файлов); после правки — 10 passed
  (`test_fantasy_hand_anchor.py` + `test_fantasy_verification.py`). Отчёты `checks/pro-review-3.md`, `checks/dead-code-3.md`.
metrics: stage=3 checkers=pro-review,dead-code skipped=figma-compare,devtools-verify,i18n-sweep,deps-audit findings=3 dropped=2 iterations=1 fresh=no escalations=0 floor=0 diff=+74/-102
- 2026-10-07 — этап 3 принят пользователем и закоммичен: `7f49ee7`.
- 2026-10-07 — финальные проверки: full-checks зелёные (pytest 1137 passed), floor-guard чист, security-review без находок,
  dead-code 0, task-converge сошлось. pro-review ветки — Approve with comments: 🟡 докстринг `test_fantasy_verification.py` и
  `docs/fantasy-verification.md` обосновывали синтетический тест тем, что «сверку запускают редко», — после этапа 2 она идёт
  на каждом pytest; обоснование заменено покрытием сочетаний правил (7 passed, ruff чист). Бэкап `STAGES.md.bak` удалён.
- 2026-10-07 — task-wrapup: `PR.md` собран из журнала и отчётов; дерево на `d631fb4` чистое.
