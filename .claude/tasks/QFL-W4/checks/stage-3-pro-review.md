# QFL-W4 — этап 3 «Идемпотентный пересчёт и отмены после VAR» — pro-review

Режим: `--stage`, база сравнения `git diff c1e5225` (конец этапа 2, коммит) + untracked-файлы
этапа (рабочее дерево, не закоммичено).

## Проверено

- Файлы этапа целиком: `apps/fantasy/recalculation.py` (новый), `apps/fantasy/tasks.py`
  (новый), `apps/fantasy/management/commands/setup_fantasy_schedule.py` (новый),
  `apps/fantasy/migrations/0003_fantasypointsentry_is_voided.py` (новый),
  `tests/test_fantasy_recalculation.py` (новый), диф `apps/fantasy/scoring.py`,
  `apps/fantasy/models.py`, `apps/fantasy/admin.py`, `apps/ingest/mappers.py`,
  `apps/ingest/alerts.py`, `config/settings/base.py`, `tests/conftest.py`,
  `tests/test_fantasy_scoring.py`, `tests/test_ingest_mappers.py`, `docs/fantasy-rules.md`,
  `.env.example`, `backend/pyproject.toml`.
- Все пять критериев приёмки этапа покрыты тестами один-в-один
  (`test_three_runs_change_nothing`,
  `test_voided_goal_lowers_points_of_scorer_and_assistant_and_keeps_the_line`,
  `test_voiding_the_only_goal_restores_the_clean_sheet`,
  `test_all_matches_played_makes_the_round_provisional_not_final`,
  `test_finalized_round_is_left_alone`), плюс отдельный набор на вывод статуса
  (`derive_status`) и техническое поражение.
- Архитектурное решение kickoff «отменённые начисления вычисляются, а не сохраняются»
  реализовано ровно так, как описано: `match_awards` идёт по `match.events.all()` (включая
  отменённые) для событийных наград и по `live_events()` (без отменённых) для наград по
  времени на поле — `_event_awards` помечает `is_voided=event.is_voided`, `award_round_points`
  удаляет и пересоздаёт все начисления тура при каждом вызове. Проверено тестом
  `test_voided_goal_...`: очки автора и ассистента списаны, а обе строки остались с флагом
  и прежними очками (4 и 3), тестом `test_voiding_the_only_goal_restores_the_clean_sheet` —
  сухой матч вратаря вернулся (6 очков) после отмены единственного гола.
- Риск «`_starter_points` считает чужие очки» (соединение команды с составом) —
  **не подтвердился**: все условия стоят в одном `.filter()`, поэтому Django строит один
  JOIN, а не цепочку, и `fantasysquad_unique_player` (team, round, player) гарантирует не
  более одной совпавшей строки состава на начисление. Отдельный тест
  `test_totals_of_one_team_do_not_leak_into_another` целенаправленно создаёт две команды с
  одним и тем же игроком в разных ролях (старт/скамейка) — очки не перепутаны.
- `derive_status`: все пять веток (`live` по идущему матчу, «рано, дедлайн не наш»,
  «перенос дальше порога — `provisional`», «перенос ближе порога — держит `live`»,
  «порог — настройка `QFL_FANTASY_POSTPONED_GAP_DAYS`, не число в коде») покрыты тестами и
  соответствуют решениям kickoff. `final` нигде не выводится из данных — только через
  `FantasyRoundAdmin.finalize_rounds`, и `recalculate_round` проверяет статус `FINAL` в
  самом начале и выходит, не трогая начисления/итоги (`test_finalized_round_is_left_alone`).
- Технический дедуп-алерт в `ingest/mappers.py`: ключ `(event_type, minute, player.pk)`
  совпадает с `matchevent_dedup`, `_alert_indistinguishable_event` вызывается до
  `update_or_create`, тест `test_two_indistinguishable_events_raise_an_alert`
  монки-патчит `mappers.send_alert` и проверяет и факт алерта, и что событие всё равно
  одно (дедуп-констрейнт продолжает работать как раньше, просто громко).
- Хардкод очков: в дифе этапа нет ни одного числа очков вне `ScoringRules` —
  `GOALS_CONCEDED_STEP = 2` (было и раньше) описывает формулу правила, не коэффициент.
  Порог переноса — `QFL_FANTASY_POSTPONED_GAP_DAYS` (settings + `.env.example`), не число в
  коде, как и требовало решение kickoff.
- Дедуп против инвентаря этапа 1/2: новые имена (`RoundRecalculation`,
  `recalculate_round`, `recalculate_active_rounds`, `derive_status`, `postponed_gap`,
  `TERMINAL_MATCH_STATUSES`, `_totals`, `_write_scores`, `_starter_points`, `_apply_status`)
  не пересекаются со списком; `setup_fantasy_schedule.py` намеренно копирует форму
  `setup_ingest_schedule.py` — это желаемое единообразие, а не запрещённый дубль.
- Прогон команд репозитория по рабочему дереву (контейнер `web`):
  - `ruff check . && ruff format --check .` → чисто (111 файлов).
  - `mypy .` → `Success: no issues found in 111 source files` (baseline 0 держится).
  - `python manage.py makemigrations --check --dry-run` → `No changes detected`.
  - `pytest` → `282 passed` (совпадает с журналом этапа).
- Радиус изменения `apps/fantasy/scoring.py` (изменённый, не новый файл): `grep -rn
  "match_awards\|award_round_points\|round_awards"` — импортёры только
  `apps/fantasy/recalculation.py` (новый, этап 3) и тесты; сторонних потребителей нет.

## Находки

**🟠 Major — N+1 запросов в `_write_scores` (`apps/fantasy/recalculation.py:115-138`)**
Проблема: цикл `for team_id, value in points.items(): FantasyRoundScore.objects.update_or_create(...)`
делает отдельный SELECT+UPDATE/INSERT на каждую команду тура вместо одного массового
запроса. Подтверждено измерением (`CaptureQueriesContext` на тестовой БД, 50 команд с одним
игроком на тур): **316 запросов на первый пересчёт, 215 — на второй** (при том, что весь
остальной пересчёт — начисления, статус — укладывается в единицы запросов независимо от
размера тура, как и заявлено в докстроках). Это ровно то место, за которым просил
проверить оркестратор («число запросов на большом туре»): `recalculate_active_rounds`
гоняет это по расписанию раз в 5 минут по всем незафиксированным турам сразу
(`setup_fantasy_schedule.py`), и при реальной базе пользователей (сотни-тысячи команд на
тур) это тысячи запросов на каждый тик, а не десятки, как в смоук-тесте на туре 22 (там
команд фэнтези пока нет вовсе — сравнение видно только на данных с реальными участниками).
Фикс: заменить цикл на один массовый апсерт —
```python
FantasyRoundScore.objects.bulk_create(
    [FantasyRoundScore(team_id=tid, round=fantasy_round, points=v, total=v)
     for tid, v in points.items()],
    update_conflicts=True,
    unique_fields=["team", "round"],
    update_fields=["points", "total"],
)
```
(Django 5.2 поддерживает `update_conflicts`; уникальность `fantasyroundscore_unique_round`
уже задаёт нужный `unique_fields`). Строку удаления недостающих команд менять не нужно.

**🟡 Minor — статус тура читается один раз без блокировки строки, гонка с ручной
фиксацией (`apps/fantasy/recalculation.py:66-91`)**
Проблема: `recalculate_round` проверяет `fantasy_round.status == FINAL` один раз в начале
транзакции и дальше не перепроверяет. Если администратор нажимает «Зафиксировать очки
тура» (`FantasyRoundAdmin.finalize_rounds`) в момент, когда для этого же тура уже
выполняется пересчёт (ручной запуск наложился на расписание, либо просто долгий пересчёт
большого тура — см. находку выше про N+1, которая как раз увеличивает окно гонки), commit
администратора может произойти уже после проверки статуса внутри `recalculate_round`, и
пересчёт допишет начисления/итоги поверх только что зафиксированного тура — прямое
нарушение критерия «администратор зафиксировал тур → пересчёт его не трогает» под
конкурентным выполнением. Вероятность невелика (окно — доли секунды при текущем размере
турнира), но она растёт вместе с N+1 выше. Фикс: `FantasyRound.objects.select_for_update().get(pk=...)`
в начале `recalculate_round` (или явный `select_for_update(skip_locked=True)` в
`recalculate_active_rounds`, чтобы параллельные тики не блокировали друг друга на разных
турах).

## Вердикт

**Approve with comments.** Идемпотентность и обработка VAR-отмен реализованы корректно и
именно так, как решено на kickoff — архитектура «начисления вычисляются заново» снимает
целый класс багов пересчёта, и это видно по тестам, которые проверяют не только суммы, но
и сами строки расшифровки. Риск, которого больше всего боялись (перепутанные очки чужой
команды в `_starter_points`), не подтвердился — там ровно один JOIN, как и задумано.
Главный риск к устранению до мержа — N+1 в `_write_scores`: он не ломает корректность
сейчас, но при реальном числе команд на тур превратит 5-минутное расписание в источник
нагрузки на БД, и заодно расширяет окно гонки со статусом `final`. Оба замечания
локализованы в `recalculation.py` и чинятся без изменения контракта или тестов.

Проверено: диф этапа построчно (все изменённые и новые файлы целиком), пять критериев
приёмки по тестам, идемпотентность и VAR-сценарии, вывод статуса тура во всех ветках,
дедуп-алерт в ingest, отсутствие хардкода коэффициентов, дедуп имён против инвентаря
этапов 1-2, `ruff`/`mypy`/`makemigrations --check`/`pytest` в контейнере `web` (полностью
зелено), число запросов `_write_scores` — измерено адверсариально на тестовой БД (50 команд
→ 316 запросов).
