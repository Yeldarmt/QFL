# dead-code, QFL-W13 этап 4

База: HEAD (этап не закоммичен) + неотслеживаемые apps/monitoring/, tests/test_monitoring.py.
Тул `unused_code` недоступен (ruff/vulture не установлены на хосте) — AST-проход по импортам и грепы.

**0 удалить / 0 под вопросом.** Сирот этапом не оставлено.

## Что смотрел
- scripts/verify_fantasy_round.py: каждый импорт и каждая модульная константа/функция/класс (AST, счёт упоминаний). Все импортированные из independent_scoring имена (RULE_*, STATUS_FINISHED, TYPES_SCORING, Event, MatchData, Points, appeared_in, coefficient, live_points_by_player, load_match, match_points, round_points) используются в скрипте. argparse, os, Counter, dataclass, field, Any — используются. Из удалённого блока в скрипте не осталось ни одной ссылки (FULL_TIME, STATUS_TECHNICAL_DEFEAT, STATUSES_LIVE, TYPE_*, RULE_OF_EVENT, Slot, played_to и др. не упоминаются).
- apps/monitoring/independent_scoring.py: все 33 верхнеуровневых символа. Внутренние константы используются в самом модуле: FULL_TIME (played_to, _was_on_pitch), CLEAN_SHEET_FROM, CONCEDED_STEP (match_points), STATUSES_LIVE (played_to), STATUS_TECHNICAL_DEFEAT (match_points, appeared_in), TYPE_GOAL/TYPE_PENALTY_GOAL (TYPES_SCORING), TYPE_OWN_GOAL (RULE_OF_EVENT, conceded_by; плюс fantasy_audit), TYPE_SUBSTITUTION, TYPES_SENT_OFF (time_on_pitch), RULE_OF_EVENT (match_points), Slot (MatchData, conceded_by, load_match), played_to/time_on_pitch/_was_on_pitch/conceded_by (match_points, appeared_in).
- Внешние потребители: fantasy_audit.py использует load_match, round_points, live_points_by_player, appeared_in, MatchData, TYPES_SCORING, TYPE_OWN_GOAL; tests/test_fantasy_verification.py — load_match, match_points.
- Настройки QFL_QUEUE_LAG_THRESHOLD_SEC / _REPEAT_MINUTES: читаются в apps/monitoring/queue.py:49,50,56; заданы в .env.example:74-75, config/settings/base.py:224-225, описаны в deploy/README.md:40,374. Сирот нет.
- config/celery.py SENT_AT_HEADER: читается в apps/monitoring/tasks.py:14,26,28 и тестах.
- apps/monitoring/alerts.py: SOURCE_QUEUE, SOURCE_FANTASY, все 4 AlertKind (QUEUE_LAG, QUEUE_RECOVERED, POINTS_MISMATCH, MATCH_INCOMPLETE) используются в queue.py / fantasy_audit.py / тестах.
- Makefile deploy-monitoring-schedule (Makefile:146): команда `setup_monitoring_schedule` существует (apps/monitoring/management/commands/), цель в .PHONY (Makefile:152) и в deploy/README.md:141.

## Осознанно оставлено
- Публичные функции independent_scoring, у которых внешних вызовов нет (played_to, time_on_pitch, conceded_by) — используются внутри модуля, не мёртвые.
- scripts/verify_fantasy_round.py: комментарий «Своя копия справочников. Намеренный дубль констант рантайма» (строка ~62) теперь описывает меньший набор (CAPTAIN_*, POSITION_*), а константы правил переехали — косметика, не код; на усмотрение.

Пре-существующий долг вне области не разбирался.
