# Dead code — QFL-W4, этап 4 (дедлайны, заморозка состава, капитан, автозамены)

База сравнения: рабочее дерево (uncommitted) против HEAD `91f78d6`.

## Итог
0 удалить / 0 под вопросом.

Ничего осиротевшего не найдено. Все точки, названные в задании как потенциальные источники сирот, проверены и оказались чистыми: старый символ удалён и не оставил следов, либо новый публичный символ читается вызывающим кодом или тестами.

## Что смотрел (диф этапа)
- `git diff` по: `backend/apps/fantasy/{models,recalculation,scoring,tasks}.py`, `backend/apps/fantasy/management/commands/setup_fantasy_schedule.py`, `backend/tests/{conftest,test_fantasy_recalculation,test_fantasy_scoring}.py`.
- Новые файлы (не могут осиротеть сами по себе, но проверил, что их публичные символы кем-то читаются): `backend/apps/fantasy/lineup.py`, `backend/apps/fantasy/schedule.py`, `backend/apps/fantasy/management/commands/setup_fantasy_rounds.py`, `backend/apps/fantasy/migrations/0004_fantasyroundmatch_series.py`, `backend/tests/test_fantasy_{lineup,schedule}.py`.

## Проверенные пункты задания

| # | Что проверялось | Результат | Как проверено |
|---|---|---|---|
| 1 | `recalculation._starter_points` (удалена, заменена на `_team_scores`/`_player_points`) | чисто | `grep -rn "_starter_points"` по всему репо — 0 совпадений; новые функции `_team_scores`/`_player_points` вызываются из `_write_scores`, которая вызывается из `recalculate_round` (используется в `tasks.py`, тестах) |
| 2 | `scoring.round_awards` → `RoundAwards`, `award_round_points` → `AwardedRound` (было `list[Award]`/`int`) | чисто | вызывающий код обновлён: `award_round_points` в `scoring.py` читает `round_result.awards`; `recalculation.recalculate_round` читает `awarded.entries` и `awarded.appeared`; тесты обновлены на `.entries` (`test_fantasy_scoring.py`, 3 места); `ruff check` по `apps/fantasy/` и изменённым тестам — чисто, unused-import/name не всплыл |
| 3 | `lineup.appeared_player_ids` → переехала в `scoring.match_appearances` | чисто | `grep -rn "appeared_player_ids"` по всему репо (backend, любые расширения) — 0 совпадений; в `lineup.py` такой функции/следов импорта нет; `match_appearances` определена и используется в `scoring.round_awards`, `recalculation._team_scores` получает результат через `awarded.appeared` |
| 4 | `FantasyRoundMatch.series` + миграция 0004 (замена констрейнта `(round, match)` → `(series, match)`) | чисто | миграция 0004 явно снимает старый `UniqueConstraint(fields=["round","match"])` и добавляет новый под тем же именем `fantasyroundmatch_unique_match`; `models.py` содержит только новый вариант — дублирующего/старого определения нет |
| 5 | `lineup.set_squad` — неиспользуемые аргументы | чисто | все параметры (`team`, `fantasy_round`, `starters`, `bench`, `captain_id`, `vice_captain_id`) читаются в теле функции (валидация схемы, повязок, `bulk_create` с `bench_order`); вызывается в 5 местах `test_fantasy_lineup.py` |
| 6 | Публичные символы `lineup.py`: `RoundLockedError`, `FormationError`, `assert_round_open`, `set_squad`, `effective_squad`, `carry_over_squads` | все читаются | `assert_round_open` — вызывается в `set_squad` и напрямую в тестах, упомянута в докстринге `tasks.lock_fantasy_round`; `effective_squad` — импортируется и вызывается в `recalculation._team_scores`; `carry_over_squads` — импортируется и вызывается в `schedule._lock_round`; `RoundLockedError`/`FormationError` — `pytest.raises(...)` в `test_fantasy_lineup.py` |
| 7 | `EffectiveSquad`, `Substitution`, `formation_is_valid`, `STARTING_SIZE`/`GOALKEEPERS_ON_PITCH`/`MIN_DEFENDERS`/`MIN_FORWARDS` — внешних импортов нет | не мёртвые (внутреннее использование) | `grep` вне `lineup.py` даёт 0 — но это внутренние детали модуля: `formation_is_valid` вызывается из `set_squad` и `_autosubs`; константы — только из `formation_is_valid`; `EffectiveSquad`/`Substitution` — тип возврата `effective_squad`, которая сама используется внешне (см. п.6). Осиротевшими не считаются: они не потеряли call-site внутри модуля |
| 8 | `RoundLock.deadline_at`, `.round_id`, `.locked`, `.carried_over` | все читаются | `.locked`/`.carried_over` — `test_fantasy_schedule.py:240-241`; `.round_id`/`.deadline_at` — `tasks.lock_fantasy_round` (строка с логом `f"тур {lock.round_id} по {lock.deadline_at:...}"`) |
| 9 | `EffectiveSquad.substitutions`, `TeamScore.substitutions` | оба читаются | `EffectiveSquad.substitutions` — читается в `recalculation._team_scores` (`len(squad.substitutions)`); `TeamScore.substitutions` — суммируется в `_write_scores` (`sum(score.substitutions for score in scored.values())`) и попадает в `RoundRecalculation.substitutions` → `tasks.recalculate_round_points` (лог и возвращаемый dict) |
| 10 | `RoundPlan`/`SeriesSchedule` поля (`round`, `deadline_at`, `matches`, `created`, `skipped`, `.rounds`, `.plans`, `.foreign_matches`) | все читаются | `setup_fantasy_rounds.py` (management-команда) перебирает `schedule.rounds`, `schedule.plans`, `schedule.foreign_matches`, читает `plan.created/.deadline_at/.matches/.round/.skipped`; `test_fantasy_schedule.py` дополнительно проверяет `.rounds`, `.plans`, `.foreign_matches` |
| 11 | `django.db.models.F` — удалён из импорта `recalculation.py` | чисто | `grep -n "\bF("` по файлу — 0 совпадений; `ruff check` не сообщает про unused import (значит и не про висящий) |

## Под вопросом
Нет пунктов.

## Осознанно оставлено
- `lineup.set_squad` — единственная точка изменения состава; вызывается только тестами `test_fantasy_lineup.py`, эндпоинт подключит неделя 5 (§10). Явный шов этапа, не мёртвый код.
- `schedule.setup_series_rounds`, `schedule.round_deadline`, `schedule.lock_due_rounds` — публичный слой модуля, используются management-командой `setup_fantasy_rounds`, задачей `tasks.lock_fantasy_round` и тестами; `round_deadline` не имеет внешних вызовов за пределами `schedule.py`, но это намеренно внутренняя функция модуля (вызывается из `_plan_round` и `lock_due_rounds`), а не осиротевший экспорт.
- `lineup.formation_is_valid`, `EffectiveSquad`, `Substitution`, `STARTING_SIZE`/`GOALKEEPERS_ON_PITCH`/`MIN_DEFENDERS`/`MIN_FORWARDS` — не импортируются извне модуля, но активно используются внутри него другими экспортируемыми функциями (`set_squad`, `effective_squad`) — не сироты.
- Старая команда `setup_fantasy_schedule.py` (регистрация Celery periodic tasks, в этом этапе только дополнена записью `fantasy.lock_fantasy_round`) и новая `setup_fantasy_rounds.py` (раскладка серии по турам) — разные по назначению, не дублируют друг друга.

## Дополнительная проверка
`docker compose exec -T web ruff check apps/fantasy/ tests/test_fantasy_lineup.py tests/test_fantasy_schedule.py tests/test_fantasy_recalculation.py tests/test_fantasy_scoring.py` — All checks passed (в т.ч. ловит unused imports/names, которые обычно и являются первым признаком сироты).
