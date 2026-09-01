# Dead code — QFL-W5, финальный проход перед PR

База сравнения: `git diff 81dd720..HEAD` (ветка `feature/QFL-W5-fantasy-api`, все 6 этапов).

## Итог

**0 удалить / 0 под вопросом.** Осиротевшего кода на сумме этапов не найдено.

Методология: `git diff 81dd720..HEAD -- '*.py' | grep '^-[^-]'` вычленил ВСЕ удалённые
строки Python по всей ветке (78 строк, 16 файлов) — только они могут оставить сирот; файлы,
которые задача исключительно добавила, осиротеть не могут. Каждый файл с удалениями
проверен построчно: что убрано, чем заменено, живо ли то, на что оно опиралось. Плюс
адресно перепроверены зоны, названные в задаче (`config/exceptions.py`,
`config/query_params.py`, `config/pagination.py`, `fantasy/adjustments.py`,
`recalculation.py`, `scripts/verify_fantasy_round.py`, `tests/conftest.py`), плюс новые
сервисные модули `fantasy/teams.py`/`fantasy/series.py`, введённые за пределами узких
per-stage проходов.

## Что смотрел

1. **`config/exceptions.py`, `config/query_params.py`, `config/pagination.py`** (этап 1,
   переписал обработку ошибок). Удалённые строки — старый `import CursorPagination` без
   алиаса и два старых `raise ValidationError(...)`, замещённые `InvalidParameterError`.
   Текущее состояние файлов: каждый публичный символ (`int_param`, `choice_param`,
   `decimal_param`, `InvalidParameterError`, `qfl_exception_handler`, `DomainError`,
   `API_ERROR`, `FALLBACK_CODE`, `CreatedAtCursorPagination`, `KickoffCursorPagination`,
   `StandingsLimitOffsetPagination`, `NullAwareSchemaMixin`) прогреплен по `apps/` и
   `config/` — все с вызовами: `int_param`/`choice_param`/`decimal_param` — в
   `apps/standings/views.py`, `apps/matches/views.py`, `apps/fantasy/views.py`;
   `qfl_exception_handler`/`CreatedAtCursorPagination` — в `config/settings/base.py`
   (`EXCEPTION_HANDLER`, `DEFAULT_PAGINATION_CLASS`); `DomainError` — базовый класс
   `apps/accounts/errors.py::AccountError` и `apps/fantasy/errors.py::FantasyError`;
   `API_ERROR` — в `@extend_schema(responses=...)` четырёх вьюсетов.

2. **`fantasy/recalculation.py` + `fantasy/adjustments.py`** (этап 6). Диф `recalculation.py`
   аддитивен (10 удалённых строк — все докстрока/комментарии, переписанные на месте, не код).
   Новые `apply_adjustments`, `_groundless`, `_ranks` вызываются: `apply_adjustments` — из
   `apps/fantasy/admin.py` (`save_model`, `cancel_adjustments`) и трёх тестов
   (`test_fantasy_adjustments.py`, `test_fantasy_leagues_api.py`, `test_fantasy_points_api.py`);
   `_ranks`/`_groundless` — приватные, вызваны внутри модуля. `adjustments.py`:
   `active_adjustments` вызывается из `recalculation.py` и из тестов;
   `ADJUSTMENT_CODE` — из `apps/fantasy/serializers.py`.

3. **`fantasy/lineup.py`/`fantasy/transfers.py`** (этап 2, переписал набор пятнадцати и
   бюджет). Старый `FormationError(ValidationError)` заменён на
   `FormationError(FantasyError)` + новый `SquadError`; `series_positions` (позиции) уступил
   часть вызовов `series_players`/`SeriesPlayer` (позиции+клуб+цена), но сам остался и
   используется в `transfers.py:279` и `recalculation.py:104` — не сирота, второй потребитель
   у него свой. Приватная `_last_squad_before` переименована в публичную
   `last_squad_before` (её теперь зовут оба модуля — `lineup.py` и `transfers.py`); старое имя
   нигде не осталось (`grep -rn '_last_squad_before'` — 0 совпадений). `RoundLockedError`,
   `ForeignSeriesError` (были/стали `FantasyError`-наследниками) — используются в
   `views.py`, `transfers.py`, `lineup.py` и напрямую импортируются в тестах.

4. **`scripts/verify_fantasy_round.py`** (проверка на осиротевшие ветки). Диф всей ветки
   правит только докстроку `PlannedTeam.expected_total` (поясняет, почему корректировки не
   входят в сверку) — ни одной удалённой ветки исполнения. Все определения верхнего уровня
   (`check_hand_table`, `engine_points`, `compare_points`, `snapshot`, `check_scores`,
   `plan_teams`, `create_series`, `create_round`, `pick_voided_event`, `with_voided`,
   `load_match`, `compose` и др.) встречаются ≥2 раз (определение + вызов из `verify()`/
   `main()`) — недостижимых веток не найдено.

5. **`tests/conftest.py`** (тестовые хелперы без пользователей). Все новые фикстуры и методы
   использованы: `seeded_api` — в `test_accounts_auth_api.py`, `test_api_errors.py`,
   `test_api_reference.py` (тот же фикстур, ранее задублированный в
   `test_api_reference.py`, теперь удалён оттуда и переиспользуется отсюда — не сирота, а
   устранённый дубль); `series_roster` — в `test_fantasy_players_api.py`,
   `test_fantasy_points_api.py`, `test_fantasy_my_team_api.py`; `Squad.own_club`/параметр
   `club=` — в `test_fantasy_squad_rules.py` и внутри самого `conftest.py`
   (`series_roster` зовёт `Squad.own_club`).

6. **Новые сервисные модули `fantasy/teams.py`, `fantasy/series.py`** (этап 4/5, не покрыты
   узким per-stage дифом, т.к. добавлены целиком). Каждый публичный символ проверен:
   `current_series`/`current_round` — вызываются из `apps/fantasy/serializers.py`,
   `apps/fantasy/views.py` и тестов; `team_of`/`create_team`/`my_team`/`round_points` —
   вызываются через алиас `team_services.*` в `apps/fantasy/views.py`; `TeamExistsError` не
   импортируется во view напрямую, но ловится общим `DomainError`-обработчиком — код
   `team_exists` подтверждён в `tests/test_fantasy_my_team_api.py:120`; `squad_of` —
   приватная по факту (вызывается только `round_points`/`my_team` внутри того же модуля,
   оба из которых внешне используются) — не сирота.

7. **Остальные файлы с удалёнными строками** (`admin.py`, `models.py` фэнтези и аккаунтов,
   `scoring.py`, `matches/views.py`, `standings/views.py`, тесты
   `test_fantasy_recalculation.py`, `test_fantasy_transfers.py`) — во всех случаях удалённые
   строки оказались либо докстрокой/комментарием, переписанными на месте, либо прямой
   заменой одного символа на его новую версию с сохранением вызывающего кода
   (`FormationError` → `ForeignSeriesError` в ожидаемом исключении теста, `KindEnum` →
   `TournamentKindEnum` в mobile — уже подтверждено `stage-5-dead-code.md`).

8. **Ruff по контейнеру** (`docker compose exec web ruff check apps config tests`) —
   `All checks passed!`: `F401` (неиспользуемый импорт) и смежные правила линтера не нашли
   ничего сверх того, что проверено вручную.

9. **Стейдж-отчёты `stage-N-dead-code.md`** — единственный узкий проход существует для
   этапа 5 (`stage-5-dead-code.md`, лиги): 0/0, ничего не расходится с находками этого
   финального прохода. Отдельных `stage-2-dead-code.md`/`stage-6-dead-code.md` в репозитории
   нет — их область (валидация состава этапа 2, корректировки этапа 6) перепроверена здесь
   заново (см. пп. 2–3).

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `apps/fantasy/scoring.py::series_positions` — не единственный поставщик позиций
  (`series_players` появился этапом 2 для набора пятнадцати), но остаётся вызываемым из
  `transfers.py` и `recalculation.py` — два независимых потребителя, не сирота.
- `apps/fantasy/teams.py::squad_of` — не имеет вызовов снаружи модуля, но используется
  внутри него (`round_points`, `my_team`), которые сами вызываются извне через
  `team_services.*` — приватная часть публичного сервисного модуля, тот же паттерн, что уже
  задокументирован в `stage-5-dead-code.md` для `leagues.py::member_teams` и др.
- `apps/fantasy/teams.py::TeamExistsError`, `apps/fantasy/models.py::RoundLockedError`,
  `ForeignSeriesError`, `apps/fantasy/leagues.py::LeagueForeignSeriesError`,
  `LeagueFullError` — не импортируются во вьюхи явно, ловятся общим
  `DomainError`/`qfl_exception_handler` механизмом (`config/exceptions.py`); коды отказов
  подтверждены тестами по значению `code` в ответе API.
- `mobile/lib/api/**` (сгенерированный Dart-клиент) — вне области по прямому указанию
  задачи: неиспользуемые модели там являются частью контракта OpenAPI, а не мёртвым кодом.
