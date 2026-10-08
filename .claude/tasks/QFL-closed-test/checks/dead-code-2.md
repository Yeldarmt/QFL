# dead-code, QFL-closed-test, этап 2

База: HEAD 652e8fe + untracked. Тул `unused_code` недоступен (ruff/pyflakes не установлены в окружении), работа грепом.

## Находки: 0 удалить / 0 под вопросом

Ничего не осиротело.

## Что проверено
| Символ | Результат | Как проверено |
|---|---|---|
| `seed_mock._load_matches` (удалён) | ссылок не осталось | grep по backend/Makefile/docs: 0 упоминаний, замена `load_matches` вызвана в seed_mock.py:71 |
| импорты seed_mock: `apply_match_details`, `upsert_match`, `ProviderPageMissingError` | убраны корректно | в файле нет использований; оставшиеся импорты (timedelta, settings, Lineup, Match, MatchEvent, Player, Team, Standing, IngestError, shift_*, DEFAULT_LEAD, load_fixtures, MockProvider, Any) каждый имеет ≥1 call-site помимо импорта |
| `FixtureData.standings` | живое | делегирует в `standings_from_matches` (loader.py:86); та же функция в replay.py:180 и тесте |
| `Iterable` в loader.py | используется | loader.py:89 |
| `REPLAY_SERIES_NAMES`/`REPLAY_SERIES_BUDGET` | живые | replay_stand.py:143,145 (ensure_replay_series) |
| `other_active_series` | живой | setup_replay_stand.py:127 |
| `Round2Schedule` | живой | возвращаемый тип и конструктор в `schedule_round_2` (replay_stand.py:251); потребляется admin.py (`item.series`, `item.plan`) |
| `FAST_INTERVALS`, `apply_schedule`, `replay_series`, `refuse_started_series`, `ensure_replay_series`, `reset_replayed_rounds`, `lay_out_season`, `save_replay_settings`, `replay_stand_refusal`, `ReplayStandError` | живые | у каждого есть call-site в setup_replay_stand/setup_replay_schedule/admin/seed_fantasy_rivals (grep по backend) |
| параметр `round` у `load_matches` | живой | используется `schedule_round_2` (replay_stand.py:242) |
| `load_matches` | живой | seed_mock.py:71, replay_stand.py:210,242 |

## Паритет seed_mock
Поведение `load_matches` совпадает со старым `_load_matches`: тот же порядок (протокол у провайдера, при `ProviderPageMissingError` — `upsert_match`), тот же возврат (число матчей, число протоколов). `source` ранее = `provider.source_key` (seed_mock.py:64), теперь берётся внутри функции из того же атрибута. Потерь нет. `stand_calendar` в диф не входит и по-прежнему импортируется в seed_mock.

## Осознанно оставлено
- `seed_mock._load_teams/_load_squads` принимают `source` — не затронуты дифом.
- Параметр `fixtures: Any` в seed_mock — пре-существующее, не трогалось.

## Пре-существующий долг
Не искали (вне области).
