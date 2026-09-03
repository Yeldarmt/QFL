# Dead code — QFL-W7, этап 5 «Пуши матчей»

База: `git diff 190bb9d` (uncommitted) + untracked `apps/matches/notifications.py`,
`apps/devices/migrations/0003_device_favorite_team_and_more.py`, `tests/test_matches_notifications.py`.

## Найдено: 1 удалить / 0 под вопросом

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `notify_match_changes()` (singular, не `_many`) | `backend/apps/matches/notifications.py:120-127` | Продакшн-путь (`apps/ingest/tasks.py`, `sync_matches`/`sync_live_matches`) всегда собирает `list[MatchChanges]` и зовёт только `notify_match_changes_many`; `notify_match_changes_many` не делегирует в `notify_match_changes` — логика (`_plan`/`_announce`) продублирована в обеих функциях независимо. Ни admin, ни views, ни management-команды, ни другой таск её не вызывают. | `grep -rn "notify_match_changes\b" **/*.py` по всему монорепо (backend+landing+mobile) → 3 файла: сама функция, `apps/matches/notifications.py` (объявление), и `tests/test_matches_notifications.py` (36 вызовов, все в тестах). В `apps/ingest/tasks.py` — только `notify_match_changes_many` (интеграционный тест `test_live_sync_hands_the_goal_to_the_push_sender` в `test_ingest_tasks.py` это подтверждает: гоняет `tasks.sync_live_matches()` и проверяет, что пуш дошёл именно через batch-путь). Прецедент — этап 3, `quiet_hours.describe()`: символ, который зовут только тесты, — находка. | высокая |

## Проверено и подтверждено живым (в отчёт не идёт)

- **`Audience.all_devices()` и поле `everyone`** — удалены полностью. `grep -rn "all_devices"` по backend/mobile/landing/docs → 0 в коде, 1 упоминание в `.claude/tasks/QFL-W7/STAGES.md` (журнал этапа, не код — ожидаемо). Все 6 использований в `tests/test_devices_delivery.py` заменены на `Audience.fans_of(...)` / `Audience.watchers_of(...)` / новый локальный хелпер теста `all_owners()`; `grep -rn "\.everyone\b"` → 0 хитов. Единственное совпадение по `favorite_team_id=` вне миграций — `apps/fantasy/leagues.py:179`, это фильтр по чужому полю (`User.favorite_team_id` в лиге фэнтези), с этапом 5 не связано.
- **`upsert_match()`** — тонкая обёртка над `upsert_match_with_changes`, живой продакшн-потребитель есть: `apps/providers/management/commands/seed_mock.py:105`. Помимо этого — 6 вызовов в тестах. Не мёртв.
- **Поля/свойства `MatchChanges`** (`status_before`, `lineup_teams_before/after`, `details_applied`, `kicked_off`, `finished`, `lineups_published`) — все читаются продакшн-кодом: `status_before`/`kicked_off`/`finished` — внутри `apps/ingest/mappers.py` (сама реализация свойств) и в `apps/matches/notifications.py:191,193,238,240`; `details_applied` — `notifications.py:191`; `lineups_published` — `notifications.py:155`; `lineup_teams_before/after` пишутся в `mappers.py:453-454` и читаются через свойство `lineups_published`. Все — подтверждено grep.
- **`MatchNotice`** — конструируется и логируется внутри `_announce` (`notifications.py:159-178`), возврат используется в тестах для ассертов; то, что `apps/ingest/tasks.py` отбрасывает возвращаемое значение `notify_match_changes_many(...)`, не делает тип мёртвым — он несёт логирование внутри функции независимо от вызывающей стороны.
- **`Goal.score_key`** — используется в `_goal_key()` (`notifications.py:306`), продакшн-путь дедупликации гола (решение kickoff 2). Живой.
- **`_Plan`** — используется в обеих функциях рассылки (`_plan`, `_announce`), в том числе в живом `notify_match_changes_many`. Живой независимо от судьбы `notify_match_changes`.
- **`PushRequest.localized_params` / `params_for`** — `localized_params` заполняется тремя вызовами `_localized(...)` в `apps/matches/notifications.py:259,275,289`; `params_for` читается в `apps/devices/delivery.py:189` внутри `deliver()`. Продакшн-путь целиком.
- **`docs/openapi.yaml` и Dart-модели** — `favorite_team` присутствует в схеме (4 вхождения) и в `mobile/lib/api/models/device.dart` / `device_registration.dart` — контракт перегенерирован в том же диффе (`make gen-api`), соответствует правилу CLAUDE.md.

## Осознанно оставлено

- `upsert_match()` — публичная обёртка ради простоты вызова там, где отчёт об изменениях не нужен (`seed_mock`, тесты); задокументировано прямо в докстроке функции.
- `MatchChanges.details_applied=False` по умолчанию — путь `sync_matches` (только календарь) целенаправленно не помечает детали применёнными; читается в `_pending_goals` как отсекающее условие, а не мёртвая ветка.
