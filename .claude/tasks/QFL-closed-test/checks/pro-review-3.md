# pro-review этапа 3 (QFL-closed-test) — stage mode, база HEAD 98ffc0b + рабочее дерево

Вердикт: Approve with comments. pytest в контейнере: полный прогон зелёный.

## Находки
- 🟠 major — backend/apps/monitoring/fantasy_audit.py:218-224 (`_goals_in_events` пропускает отменённые события) × `match_problems` (:204-206): после VAR-отмены гола табло остаётся прежним (решение kickoff), и у FINISHED-матча «голов в событиях 0:0, а счёт 1:0» -> алерт MATCH_INCOMPLETE в Telegram на каждую отмену (через два прохода аудита). Ложная тревога после штатного действия админа. Фикс: в `match_problems` сравнивать табло с голами по ВСЕМ событиям (включая отменённые) либо не проверять расхождение, если у матча есть `is_voided` событие; тест рядом с аудитом.
- ⚪ nit — backend/apps/fantasy/recalculation.py: `final`-туры, посчитанные до этапа, нулевых строк не имеют; apply_adjustments их не создаёт (теперь и не удаляет). На стенде не проявится, в проде — расхождение «старые final без нулей / новые с нулями».

## Отброшено при перепроверке: 6
(deadlock event->round lock, on_commit внутри ATOMIC admin, цикл импортов matches->fantasy, расхождение среднего/битвы из-за нулевых строк — намеренно, команда сыграла; consumers monitoring/verify_fantasy_round не затронуты — аудит не читает FantasyRoundScore, verify проверяет только плановые команды.)

## AC
- AC-3.1 — PASS — test_matches_var.py::TestVar::test_void_lowers_the_total_by_exactly_the_goal_and_assist (changed == {team: -price}), test_correction_push_goes_only_after_the_summary, test_live_round_changes_points_without_a_push; код var.py:75-92 (push в on_commit после коммита, вне блокировки)
- AC-3.2 — PASS — test_matches_var.py::test_restore_returns_the_totals_and_tells_the_owner; var.py:72-73
- AC-3.3 — PASS — test_ingest_mappers.py::test_repeated_pass_keeps_the_var_void; mappers.py:593 `update_or_create` без is_voided в defaults
- AC-3.5 — PASS — test_matches_var.py::test_team_without_a_single_appearance_stays_in_the_tables_last (total 0, rank 2, таблица лиги 0/2); recalculation.py:428 (`not played`), :235-240 (_groundless)
- AC-3.6 — PASS — test_matches_var.py::test_final_round_keeps_points_and_names_itself, TestAdmin::test_final_round_warns_in_the_form; var.py:86-87, admin.py:99-106
