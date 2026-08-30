# QFL-W4 — план проверки: чем закрыт каждый критерий приёмки

Собран из WHEN/THEN всех шести этапов (`STAGES.md`, `STAGES-ARCHIVE.md`). Для ревьюера:
что проверено автоматически, что — прогоном на живых данных, а что остаётся на приёмку.

Прогон всего: `make up && docker compose exec -T web pytest` — 338 тестов, из них 107
добавила эта неделя. Сверка с ручным расчётом: `docker compose exec -T web python -m
scripts.verify_fantasy_round --round 22`, протокол — `docs/fantasy-verification.md`.

## Этап 1 — модели и правила начисления в БД

| Критерий | Чем закрыт |
|---|---|
| Одиннадцать моделей §6.2 с ограничениями из ТЗ | `test_fantasy_models.py`: `series_rounds_must_be_ordered`, `one_team_per_user_in_series`, `points_entry_is_not_awarded_twice`, `bench_order_belongs_to_bench_only`, `captain_is_not_also_vice`; плюс `makemigrations --check` |
| Команда заполнения правил идемпотентна | `test_setup_command_is_idempotent` |
| Правка коэффициента не требует релиза | `test_setup_command_keeps_admin_edits`, `test_points_lookup_reads_position_and_flat_rules`, `test_admin_form_rejects_broken_rules` |
| Числовых коэффициентов начисления в коде ноль | проверено grep по `backend/apps/fantasy/*.py` — находок ноль (см. «Оговорки» ниже) |
| В наборе нет сейвов, сухой матч GK 6 / DEF 4, вторая жёлтая −3 | `test_rules_without_data_are_not_in_the_set`, `test_goalkeeper_clean_sheet_compensates_missing_saves`, `test_second_yellow_costs_as_much_as_red`, `test_starting_rules_cover_everything_the_source_can_give` |

## Этап 2 — движок начисления с расшифровкой

| Критерий | Чем закрыт |
|---|---|
| 60+ минут заменяет «вышел на поле», а не суммируется | `test_sixty_minutes_replace_appearance_and_do_not_add_to_it` |
| Сухой матч: защитнику 4, вратарю 6 | `test_clean_sheet_costs_six_for_keeper_and_four_for_defender` (+ `forward_clean_sheet_is_not_stored_at_all`, `clean_sheet_needs_sixty_minutes`) |
| Три пропущенных — одна полная пара, −1 | `test_three_conceded_cost_one_full_pair`, `test_conceded_counted_only_while_on_pitch` |
| Позиция берётся из серии, не из заявки | `test_position_is_taken_from_the_series_not_from_the_lineup` |
| Присуждённый матч не приносит начислений | `test_technically_awarded_match_brings_no_points` |
| Вторая жёлтая стоит как красная | `test_second_yellow_costs_as_much_as_red` (scoring) |
| Ассист — ассистенту, не автору гола | `test_assist_goes_to_the_assistant_not_the_scorer` |
| Каждая строка расшифровки ссылается на событие | `test_event_rules_reference_the_event_and_time_rules_do_not` |
| Цена штрафных правил (пенальти мимо, автогол, жёлтая, красная) | `test_punitive_rules_cost_what_the_table_promises` — **добавлен на этапе 6**, пробел нашла финальная проверка |

## Этап 3 — идемпотентный пересчёт и VAR

| Критерий | Чем закрыт |
|---|---|
| Три пересчёта подряд ничего не меняют | `test_three_runs_change_nothing`; на живом туре 22 — сверка, слепок совпадает побайтово |
| Отменённый гол уменьшает очки, строка остаётся помеченной | `test_voided_goal_lowers_points_of_scorer_and_assistant_and_keeps_the_line` |
| Отмена единственного гола возвращает сухой матч | `test_voiding_the_only_goal_restores_the_clean_sheet` |
| Все матчи сыграны → `provisional`, не `final` | `test_all_matches_played_makes_the_round_provisional_not_final` (+ `a_match_two_months_away_does_not_hold_the_round_live`, `a_match_tomorrow_keeps_the_round_live`) |
| Зафиксированный тур пересчёт не трогает | `test_finalized_round_is_left_alone` |

## Этап 4 — дедлайны, заморозка, капитан, автозамены

| Критерий | Чем закрыт |
|---|---|
| За час до первого матча состав заморожен | `test_squad_is_frozen_after_the_deadline`, `test_deadline_is_an_hour_before_the_first_unplayed_match` |
| Капитан не вышел → удвоение у вице-капитана | `test_vice_captain_takes_over_when_captain_did_not_play` (+ `no_doubling_when_neither_captain_nor_vice_played`) |
| Несыгравшего меняет первый подходящий со скамейки | `test_absent_starter_is_replaced_by_the_first_suitable_bench_player` |
| Замена, ломающая схему, не делается | `test_autosub_that_breaks_the_formation_is_not_made` |
| Дедлайн не оказывается в прошлом при переносах | `test_deadline_is_an_hour_before_the_first_unplayed_match`, `test_round_that_has_already_started_does_not_enter_the_series`, `test_deadline_follows_the_calendar_until_the_round_locks` |
| Туры серии по календарю-2026: порядок 25, 26, 27, 28, **23**, 29, 30 | `test_rounds_are_ordered_by_deadline_not_by_number`, `test_matches_of_foreign_rounds_inside_the_window_are_reported`; **прогон на живом календаре** — журнал этапа 4 |
| Пропущенный дедлайн → состав перенесён снимком | `test_lock_carries_the_previous_squad_over_and_keeps_a_fresh_one` |
| Пока тур идёт — автозамен нет, капитан ×2 по выставленному | `test_live_round_keeps_the_squad_as_it_was_set` |
| Три пересчёта с автозаменами не меняют итог | `test_three_runs_with_autosubs_change_nothing` |

## Этап 5 — трансферы и фишки

| Критерий | Чем закрыт |
|---|---|
| Второй трансфер при одном накопленном стоит −4 | `test_second_transfer_costs_four_points_when_one_is_accumulated`, `test_transfer_cost_is_subtracted_from_the_round_total` |
| Два тура без трансферов дают два, а не три | `test_free_transfers_accumulate_to_two_and_stop`, `test_snapshot_never_contradicts_the_computed_remainder` |
| Тройной капитан даёт ×3 и тратится на серию | `test_triple_captain_multiplies_by_three_and_is_spent_for_the_series` (+ `bench_boost_counts_all_fifteen`, `only_one_chip_plays_in_a_round`) |
| Серия короче девяти туров — Wildcard недоступен | `test_wildcard_is_unavailable_to_a_series_shorter_than_nine_rounds` |
| Трансфер после дедлайна отклонён | `test_transfer_after_the_deadline_is_rejected` |

## Этап 6 — DoD недели

| Критерий | Чем закрыт |
|---|---|
| Очки по каждому игроку тура 22 совпали с ручным расчётом | сверка: 348 игроков, 516 начислений, **0 расхождений**; нижний якорь — 32 игрока, посчитанные руками (`docs/fantasy-verification.md`) |
| Три пересчёта того же тура не меняют результат | сверка: слепок начислений и итогов совпадает побайтово |
| Отмена гола роняет очки ровно на стоимость гола и ассиста | сверка: −8 на составе, где из отменяемого матча только автор и ассистент |
| `ruff`, `mypy --strict`, `pytest` без ошибок | 0 / 0 на 120 файлах / 338 passed |
| Независимый счёт сверки не разойдётся с движком молча | `test_fantasy_verification.py` — 7 тестов, сталкивают обе реализации на каждом прогоне |

## Что тестами не закрыто и остаётся на приёмку

1. **Живой тур.** Начисление по ходу матча проверено синтетикой (`live_match_awards_only_the_minutes_actually_played`), но не на реально идущем туре — тур 22 доигран. Продуктовое следствие («очки растут по ходу игры, сухой матч может пропасть после 60-й») заказчик принял по описанию 2026-08-30.
2. **Автогол и незабитый пенальти на живых данных.** В туре 22 их нет ни одного (за сезон 14 и 9), цена правил проверена тестами.
3. **Пуш при VAR-отмене** (§4.3) — неделя 7; пересчёт уже возвращает, у каких команд итог изменился и на сколько.
4. **Бюджет, пятнадцать игроков, не больше трёх из клуба** — валидация недели 5 в той же `lineup.set_squad`. До неё трансфером можно взять любого игрока независимо от цены. Два следствия этого пробела нашла финальная проверка безопасности, и ждут они ту же валидацию: размер скамейки ничем не ограничен (а «скамейка в дело» считает её целиком), и при составах разной длины лишние уходы не попадают в пары `_pair_departures`, то есть проходят бесплатно. Оба закрываются проверкой «в составе ровно пятнадцать».
5. **Эндпоинты и права доступа** — неделя 5. Сервисы недели 4 не проверяют, чей состав правят: точка входа появится вместе с аутентификацией. Полный список того, что неделя 5 обязана закрыть на входе, — в `checks/final-security-review.md`; первым пунктом владение командой, иначе прямой IDOR, если брать `team_id` из тела запроса.
6. **Гонка правки состава с заморозкой.** `set_squad` не перечитывает тур под блокировкой, поэтому устаревшая копия тура у вызывающего теоретически даёт правку в момент заморозки. Закрывается там же, где появится HTTP-слой, — неделей 5.
7. **Автофиксация тура через 24 часа** (§6.4) не реализована сознательно: `final` ставит человек. Расхождение с ТЗ принято заказчиком 2026-08-30.

## Оговорки к критерию «коэффициентов в коде ноль»

Коэффициенты §4.2 в рантайме отсутствуют — все читаются из `ScoringRules`. Числа, которые
в коде остались, описывают **устройство игры, а не цену события**: схема состава
(`STARTING_SIZE`, `MIN_DEFENDERS`), множители капитана, шаг «каждые два пропущенных»
(`GOALS_CONCEDED_STEP` — часть формулировки §4.2, а не настройка), потолок накопления
трансферов и штраф `TRANSFER_PENALTY = 4` из §4.1. Стартовые значения самих коэффициентов
лежат в `setup_scoring_rules.py` как данные для первичного заполнения БД, а не как источник
правды для начисления.
