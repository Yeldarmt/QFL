# pro-review этап 4 (QFL-W13) — stage mode, база HEAD + неотслеживаемые файлы

Прогон в контейнере: ruff check / ruff format --check / mypy (apps/monitoring, config, scripts) — чисто; pytest test_monitoring + test_fantasy_verification — зелёные.

Вердикт: **Approve with comments**. Critical/major нет.

## Находки
- 🟡 minor — apps/monitoring/queue.py:49-70: возврат под порог удаляет ALERTED_AT_KEY, и пауза 30 мин обнуляется. Задержка, колеблющаяся около порога (119 с / 121 с), даёт пару «отстаёт/восстановилась» каждую минуту в обход AC-2. Фикс: не удалять ключ сразу, а закрывать инцидент после N подряд проб ниже порога (или хранить `last_alert_at` отдельно от «открыт ли инцидент» и применять паузу и к повторному алерту после восстановления).
- 🟡 minor — apps/monitoring/fantasy_audit.py:224-239 + :241: ключ подтверждения `monitoring:match:{pk}` не зависит от тура. Матч, привязанный к двум незафиксированным турам (разные серии), в одном проходе дважды проходит `_confirmed`: второе обращение видит `pending` от первого и шлёт алерт на ПЕРВОМ проходе — нарушение «только на втором проходе». Фикс: дедуплицировать матчи по pk за проход (`seen: set[int]` в audit_fantasy_data) либо включить round.pk в ключ.
- ⚪ nit — apps/monitoring/queue.py:26: `logger` объявлен и не используется.
- ⚪ nit — apps/monitoring/tasks.py:19: у зонда нет `ignore_result=True`: раз в минуту копится результат в Redis-backend (TTL по умолчанию 1 сут.) без пользы.
- ⚪ nit — нет теста на `setup_monitoring_schedule` (идемпотентность, значения интервалов 1/15 мин из AC-1/AC-3); у `setup_backup_schedule` и аналогов он тоже не обязателен, но здесь интервалы входят в критерии.
- Дубли с инвентарём: `apps/monitoring/alerts.py` — третья тонкая обёртка `AlertKind`+`send_alert` над `config.alerts.send_telegram_alert` (как backups/ingest); это принятый проектом паттерн «свой AlertKind на приложение», а не второй канал — не фиксируем как major. `setup_monitoring_schedule` повторяет каркас `setup_backup_schedule` (update_or_create + IntervalSchedule) — почти-дубль на ~10 строк, общий хелпер пока не оправдан (четвёртое копирование — повод вынести).

Отброшено при перепроверке: 5 (гонка двух воркеров на ключе очереди — зонд раз в минуту, окно ничтожно; расхождение позиций PlayerPrice vs series_players — тот же запрос; расхождение `appeared` у движка и независимого счёта — оба без фильтра по позиции; ручные корректировки (`apply_adjustments`) — не трогают PlayerRoundPoints/FantasyPointsEntry, ложных расхождений не даёт; зависимость модуля от Django — только в `load_match` через Any, без импортов).

## Перенос независимого счёта
Сверено построчно по `git diff HEAD -- scripts/verify_fantasy_round.py`: удалённые константы, dataclass'ы (Slot/Event/MatchData), coefficient, played_to, time_on_pitch, _was_on_pitch, conceded_by, match_points, round_points, live_points_by_player, appeared_in, load_match — идентичны `apps/monitoring/independent_scoring.py` (расхождений в логике нет, только шапка модуля). Скрипт импортирует перенесённое; тест test_fantasy_verification меняет только путь импорта. Импорты нового модуля: `dataclasses`, `typing` — из `apps.fantasy` и `apps.ingest.aggregation` не импортируется ничего (independent_scoring.py:16-17).

## Критерии
- AC-1 — PASS: порог `QFL_QUEUE_LAG_THRESHOLD_SEC`=120 (base.py:225, queue.py:49), алерт `source=celery` с `lag_sec` (queue.py:54-59; test_lag_over_the_threshold_alerts… 150 с); зонд раз в минуту через PeriodicTask (setup_monitoring_schedule.py:20); заголовок ставит before_task_publish (config/celery.py:19-29), читает tasks.py:27. Живая часть — по заявлению автора (Celery 5.5.3), мной не перепроверялась.
- AC-2 — PASS (с замечанием minor выше): повтор не чаще 30 мин (queue.py:50-53; test_lasting_lag_repeats… = 2 алерта за 31 проб), одно «восстановилась» (queue.py:63-71; test_recovery_is_reported_once).
- AC-3 — PASS: независимый счёт vs PlayerRoundPoints и FantasyPointsEntry (fantasy_audit.py:123-163), подтверждение двумя проходами (:241-258), сообщение «движок / расчёт» с туром и игроком (:279-291), расписание 15 мин (setup_monitoring_schedule.py:21); тесты test_lasting_points_mismatch_alerts_once, test_mismatch_that_went_away…, test_team_entries_are_checked…. Живой прогон — рецепт в deploy/README.md; не выполнялся.
- AC-4 — PASS: test_engine_and_independent_count_agree_on_a_played_round — реальный recalculate_round, 0 расхождений, alerts == [].
- AC-5 — PASS (замечание minor про матч в двух турах): fantasy_audit.py:166-185 (нет состава, счёт/события с автоголами и без отменённых), :224-239 алерт на втором проходе; тесты test_finished_match_without_one_lineup…, test_goals_short_of_the_score…, test_own_goal_counts_for_the_opponent….
- AC-6 — PASS: test_match_audit_runs_without_telegram (пустые токены → проверка не падает, состояние `alerted` записано); поведение гарантирует config/alerts.py:55-58.

Проверено: весь дифф и все новые файлы целиком, перенос счёта построчно, lint/type/tests в контейнере, согласованность с движком (recalculation.py, scoring.py: позиции, appeared, owners).
