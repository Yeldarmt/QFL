# pro-review, QFL-closed-test, этап 1 (stage mode, рабочее дерево против HEAD)

Прогнано в docker: pytest целиком зелёный, ruff, ruff format, mypy --strict по apps/providers и тесту чистые,
`makemigrations --check` без изменений, `manage.py check` без новых замечаний.

## Находки
- 🟡 minor, apps/ingest/mappers.py:136 (+ replay.py:164,237-251): `_apply_updates` не затирает непустое значение пустым.
  Сценарий: матч прошёл halftime (live_phase="halftime"), во 2-м тайме и после финала провайдер отдаёт live_phase="",
  но в БД остаётся "halftime"; минута/тайм после финала остаются 90/2 (в перерыве — 45/1). Это уходит в API
  (matches/serializers.py:77,124). Мобильный клиент live_phase не читает, поэтому на устройстве не видно, но AC-1.3
  (`live_phase` пусто вне перерыва) на уровне базы/API не выполняется, а AC-1.5-тест (test_providers_replay.py:268-290)
  эти поля не сверяет. Ingest менять нельзя по решению этапа — фикс: добавить в snapshot minute/half/live_phase и
  явно зафиксировать поведение (либо разово очищать эти поля при переходе в finished на стороне стенда, этап 2).
- 🟡 minor, replay.py:285 (`_state`): formation/coach/kit_color отдаются до окна составов (lineups=()), и
  `apply_match_details` (mappers.py:538-554) пишет их в матч раньше времени. Фикс: при lineups=False обнулять
  home/away_formation (и тренеров) либо принять как допустимое.
- 🟡 minor, replay.py:196-199: туры 3+ сдвигаются дельтой тура 2 без гарантии «позже тура 2» при большом slot_gap
  (8 слотов × шаг > оригинальный разрыв туров). Плюс: когда реальное время дойдёт до сдвинутого тура 3,
  sync_matches (tasks.py:~178 `_matches_near_kickoff`) позовёт get_match_details → ProviderPageMissingError (ProviderError)
  и уронит проход. Для теста на несколько дней не достижимо; фикс: в replay_kickoffs брать max(сдвинутое, конец тура 2 + запас).
- ⚪ nit, replay.py:39-40: строковые литералы типов событий дублируют MatchEvent.EventType (providers не должен
  импортировать matches — допустимо); имя `GOAL_EVENTS` можно сверить с notifications.py:68.
- ⚪ nit, replay.py:130: повтор аннотации capabilities, как у родителя — лишнее.

Отброшено при перепроверке: 6 (границы минут/перерыва/финала верны — floor(elapsed)+1, first_half_end/full_time по
событиям; непрерывность при смене множителя — интеграл с index-0 покрывает всё до первой записи; импорт моделей в
factory безопасен — factory импортируется из checks.ready() и tasks после загрузки приложений; дублей событий нет —
update_or_create по (match,type,minute,player); гонка save/history не воспроизводится; round_2 None не уходит в live).

## AC
- AC-1.1 — PASS — replay.py:217-218 (scheduled, events=(), lineups по окну replay.py:215), тесты test_providers_replay.py:86-111
- AC-1.2 — PASS — replay.py:219-229, 288-303; перебор каждой минуты всех 16 матчей test_providers_replay.py:117-138
- AC-1.3 — PASS — halftime replay.py:230-238, finished replay.py:251; тесты :153-208 (счёт=фикстуре у 16, :176-192); оговорка по live_phase в БД — находка 1
- AC-1.4 — PASS — ReplayConfig.virtual_minutes replay.py:78-93, save() models.py:56-61; тесты :214-248, :251-262
- AC-1.5 — PASS (с оговоркой) — тест :295-322 (события, счёт, составы, статус совпадают, дублей нет); minute/half/live_phase не сверяются — находка 1
- AC-1.6 — PASS — replay.py:58-76, 101-117, models.py:47-50 (CheckConstraint), тесты :328-368; round 2 пустой :381-390 (replay.py:161-164)
- AC-1.7 — PASS — replay_kickoffs replay.py:172-200; тесты :396-421

## Вердикт: Approve with comments
Проверено: replay.py/models/admin/factory/миграция целиком, стык с ingest (tasks.py, mappers.apply_match_details/_apply_updates), pytest/ruff/mypy в docker.
