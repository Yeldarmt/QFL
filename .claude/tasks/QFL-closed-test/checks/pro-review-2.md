# pro-review этап 2 (stage mode, база HEAD 652e8fe + рабочее дерево)

Вердикт: Request changes (1 major).

## Находки
- MAJOR backend/apps/providers/replay_stand.py:save_replay_settings (~:88-102) + management/commands/setup_replay_stand.py:_lay_out — `round_2_start` из прошлого прогона не сбрасывается. Сценарий (документированный в Makefile «разложить заново после сухого прогона» — `--restart`): сухой прогон, в админке назначен старт тура 2; `setup_replay_stand --restart --round-1-start <новый>` -> матчи тура 2 получают kickoff_at по старому round_2_start, setup_series_rounds сам заводит тур серии 2 (проверено временным тестом: rounds [1, 2], kickoffs тура 2 непусты) — нарушает AC-2.1 (kickoff тура 2 пуст, тура серии 2 нет). Если новый старт тура 1 позже старого round_2_start — ReplayConfig.__post_init__ бросает ImproperlyConfigured (replay.py:~85) прямо из команды, трейсбэк вместо CommandError, откат; выход только через админку. Фикс: при `--restart` писать `round_2_start=None` в save_replay_settings (параметр/флаг), плюс тест «restart после назначенного тура 2».
- MINOR Makefile:replay-stand — `START` обязателен, но без него команда получает `--round-1-start --speed 6` и падает невнятной ошибкой argparse. Фикс: `$(if $(START),--round-1-start $(START))` либо `$(or $(START),$(error ...))`.
- NIT backend/apps/providers/replay_stand.py:reset_replayed_rounds — не сбрасывает referee/protocol_url (предматчевые данные, на поведение не влияют; намеренно или нет — оставить как есть).
- NIT seed_fantasy_rivals.py:~390 — команда фэнтези импортирует apps.providers.replay_stand (тянет ingest-команды и celery beat); связь допустима, но однонаправленная фэнтези->провайдеры нова.

Отброшено при перепроверке: 4 (дубль standings_from_matches — вынесен из FixtureData, не дубль; load_matches vs seed_mock._load_matches — перенос, source_key == source; повторное включение enabled=True в apply_schedule — идентично штатным setup_*; гонка save_model/on_commit — запись внутри atomic админки, ReplayProvider видит новую строку).

Дедуп с этапом 1: новых дублей нет (REPLAYED_ROUNDS, ReplayProvider, SCHEDULE штатных команд переиспользованы; standings_from_matches вынесен, а не скопирован).

## AC
- AC-2.1 — FAIL (в базовом сценарии PASS: tests/test_replay_stand.py:test_layout_resets_rounds_and_opens_round_1_only; replay_stand.py:reset_replayed_rounds/lay_out_season) — но FAIL при `--restart` после назначенного round_2_start (см. major).
- AC-2.2 — PASS: test_second_run_gives_the_same_stand (snapshot до/после), test_second_run_with_new_start_moves_round_1_and_its_deadline; setup_replay_stand.py:_lay_out, replay_stand.py:ensure_replay_series (get_or_create). Оговорка: идемпотентность без `--restart` при уже назначенном туре 2 сохраняет тур 2 (осознанно).
- AC-2.3 — PASS: replay_stand.py:replay_stand_refusal, вызов в setup_replay_stand.py:handle до любых записей и в setup_replay_schedule.py:handle для --fast; tests: test_command_refuses_outside_replay_stand (3 параметра, БД пуста), test_refusal_leaves_a_played_season_untouched, test_fast_schedule_is_refused_outside_stand; seed_fantasy_rivals.py:_refuse_outside_debug.
- AC-2.4 — PASS: replay_stand.py:apply_schedule + FAST_INTERVALS (значения совпадают с «Решениями»; заморозка 1 мин и напоминания 1 ч берутся из штатного SCHEDULE); test_fast_schedule_and_back (stored == {**normal, **FAST}, возврат == normal, без дублей). Оговорка: `--normal` без гарда и принудительно enabled=True (как у штатных setup_*).
- AC-2.6 — PASS: admin.py:ReplaySettingsAdmin.save_model (сравнение с form.initial, ранний выход), replay_stand.py:schedule_round_2; test_round_2_start_saved_in_admin_opens_round_2_of_series, test_saving_again_without_new_start_changes_nothing (snapshot и updated_at).
- AC-2.7 — PASS: replay.py:ReplayProvider.get_standings (только finished, тот же расчёт fixtures/loader.py:standings_from_matches); tests/test_providers_replay.py:test_standings_before_round_1_are_zero, test_standings_after_round_1_match_the_fixture_table_of_round_1 (rows == expected).

Проверено: все изменённые/новые файлы прочитаны целиком, сценарий restart воспроизведён временным тестом (удалён).
