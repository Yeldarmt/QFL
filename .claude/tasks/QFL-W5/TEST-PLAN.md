# QFL-W5 — план проверки критериев приёмки

Сведены все `WHEN … THEN` шести этапов (`STAGES-ARCHIVE.md`, `STAGES.md`) и сопоставлены с тестами
репозитория. Каждый тест открыт и прочитан: строка «автотест» означает, что тест проверяет именно
это утверждение, а не соседнее. Где тест проверяет соседнее — это сказано в колонке «как проверено».

Прогон не делался (тестовая база занята другим прогоном); документ собран чтением кода тестов.
Всего в бэкенде 543 теста, из них к неделе 5 относятся 12 файлов.

Обозначения колонки «как проверено»:
- **автотест** — pytest, проверяющий утверждение целиком;
- **автотест (частично)** — тест есть, но покрывает не всё утверждение; чего не хватает — сказано;
- **CI** — проверка живёт шагом workflow, а не тестом;
- **ручная проверка** — сделана по журналу этапа, следа в наборе тестов нет;
- **не проверено** — ни теста, ни записи о ручной проверке.

---

## Этап 1 — мост доменных ошибок и каркас `/api/v1/fantasy/`

| Критерий | Тест | Как проверено |
|---|---|---|
| Состав на тур с прошедшим дедлайном → 400 `round_locked`, не 500 | `backend/tests/test_api_errors.py::test_domain_refusal_is_client_error_with_machine_code`; сквозь HTTP — `backend/tests/test_fantasy_my_team_api.py::test_squad_after_the_deadline_is_refused_and_changes_nothing` | автотест. Первый тест бросает `RoundLockedError` из тестового URLconf (`tests/urls_errors.py`), а не через запись состава; настоящий сценарий закрывает второй тест этапа 4 |
| `FormationError` → стабильный машинный код, без трейсбека | `backend/tests/test_api_errors.py::test_one_exception_class_can_carry_several_codes`, `…::test_domain_refusal_without_own_code_falls_back_to_base`; коды схемы состава — `backend/tests/test_fantasy_my_team_api.py::test_invalid_squads_are_refused_with_distinguishable_codes` | автотест (частично). Через мост гоняются `RoundLockedError`, `ChipError` и базовый `FantasyError`; сам `FormationError` в тестах моста не бросается — его коды (`squad_scheme`, `formation_invalid`, `squad_duplicate`) проверены на HTTP этапа 4 |
| Не доменное исключение (`IntegrityError`, `KeyError`) → 500, ошибка не глушится | `backend/tests/test_api_errors.py::test_unexpected_exception_stays_a_server_error` | автотест (частично). Проверяется, что `KeyError` проходит наружу (`pytest.raises`), а не код ответа 500; `IntegrityError` отдельно не гоняется |
| Активной серии нет → `/fantasy/series/current/` отвечает 404 | `backend/tests/test_fantasy_series_api.py::test_no_active_series_is_not_found` | автотест (проверен и код `series_not_started`) |
| Несколько активных серий → выбор детерминирован | `backend/tests/test_fantasy_series_api.py::test_choice_between_active_series_is_deterministic` | автотест |
| Нечисловой `?season=` справочному эндпоинту → тот же конверт `{code, detail, fields}` | `backend/tests/test_api_errors.py::test_query_parameter_error_uses_the_same_envelope` | автотест |
| `/fantasy/series/current/` без токена → 200 | `backend/tests/test_fantasy_series_api.py::test_active_series_is_public` | автотест |
| Открытых туров не осталось → `current_round` = `null` | `backend/tests/test_fantasy_series_api.py::test_series_without_open_rounds_reports_null` | автотест |
| Схема выгружена → путь и компонент `ApiError` на месте, CI-диф проходит | `backend/tests/test_api_contract.py::test_error_shape_is_part_of_the_contract`, `…::test_error_fields_are_nullable_in_the_declared_oas_version`, `…::test_operations_declare_the_error_they_can_return`, `…::test_match_status_enum_keeps_its_name`; диф — `.github/workflows/backend.yml` (шаг «OpenAPI-схема не разошлась с кодом») | автотест + CI. Тесты читают живую схему через эндпоинт; актуальность самого `docs/openapi.yaml` стережёт шаг CI, а не pytest |

## Этап 2 — валидация состава на сервере

| Критерий | Тест | Как проверено |
|---|---|---|
| 14 или 16 игроков → отказ до записи, состав в БД не меняется | `backend/tests/test_fantasy_squad_rules.py::test_fourteen_players_are_rejected_before_anything_is_written`, `…::test_sixteenth_player_is_rejected` | автотест (оба проверяют `not FantasySquad.objects.filter(team=team).exists()`) |
| Игрок из старта на скамейке → отказ; скамейка ≠ 4 → отказ | `backend/tests/test_fantasy_squad_rules.py::test_starter_on_the_bench_is_rejected` (`squad_duplicate`), `…::test_bench_of_three_is_rejected` (`squad_bench`) | автотест |
| Скамейка из всех игроков серии + «скамейка в дело» → состав не записан вовсе | `backend/tests/test_fantasy_squad_rules.py::test_bench_of_the_whole_series_is_rejected` | автотест (частично). Фишка `bench_boost` в тесте не играется — проверено, что состав не записывается, то есть играть её не на что |
| Сумма цен > бюджета → `budget_exceeded`, без `IntegrityError` | `backend/tests/test_fantasy_squad_rules.py::test_squad_over_the_budget_is_rejected_without_an_integrity_error`; через HTTP — `backend/tests/test_fantasy_my_team_api.py::test_budget_refusal_names_the_budget` | автотест |
| Четыре игрока одного клуба по снимку `PlayerPrice.club` → `club_limit` | `backend/tests/test_fantasy_squad_rules.py::test_four_players_from_one_club_are_rejected`, граница — `…::test_exactly_three_from_one_club_is_allowed`, безклубные — `…::test_club_limit_ignores_players_without_a_club`; через HTTP — `backend/tests/test_fantasy_my_team_api.py::test_the_club_limit_is_counted_by_the_frozen_snapshot` | автотест |
| Клуб в справочнике изменился после записи → правка повязки проходит | `backend/tests/test_fantasy_squad_rules.py::test_club_limit_reads_the_frozen_snapshot_not_the_catalog`, `…::test_club_snapshot_survives_a_later_price_edit` | автотест |
| Цена поднята администратором → повязка и порядок скамейки правятся, покупка отклоняется | `backend/tests/test_fantasy_squad_rules.py::test_price_raised_mid_series_does_not_lock_the_captain`, `…::test_price_raised_mid_series_does_not_lock_the_next_round_either` | автотест (частично). Проверена смена повязки (в текущем и в следующем туре) и отказ на покупке; **перестановка скамейки отдельным тестом не гоняется** — она идёт тем же путём «набор пятнадцати не изменился» |
| Несколько нарушений сразу → код первой непройденной проверки | прямого теста нет; косвенно — `backend/tests/test_fantasy_squad_rules.py::test_bench_of_the_whole_series_is_rejected` (состав нарушает три правила, приходит один код `squad_bench`) и `…::test_sixteenth_player_is_rejected` | **прямого автотеста нет**; порядок проверок зафиксирован только докстрокой `backend/apps/fantasy/lineup.py:239` |
| Игрок без `PlayerPrice` серии → отказ | `backend/tests/test_fantasy_squad_rules.py::test_player_without_a_price_in_the_series_is_rejected` (`player_not_in_series`) | автотест |
| Фишка на тур чужой серии → отказ | `backend/tests/test_fantasy_squad_rules.py::test_chip_of_a_round_from_another_series_is_rejected` (и `play_chip`, и `cancel_chip`) | автотест |
| Валидный состав дважды → нет вторых трансферов и удвоенного штрафа | `backend/tests/test_fantasy_squad_rules.py::test_same_squad_twice_does_not_double_transfers_or_the_penalty` | автотест |
| *(сверх критериев)* команда берётся под блокировку | `backend/tests/test_fantasy_squad_rules.py::test_set_squad_takes_the_team_under_lock` | автотест по факту запроса `FOR UPDATE`, а не гонкой двух соединений (сознательное решение, см. журнал этапа 2) |

## Этап 3 — аккаунты: телефон, SMS-код, JWT, Apple Sign In

| Критерий | Тест | Как проверено |
|---|---|---|
| Шесть кодов в час с одного адреса → шестой отклонён ставкой `sms_code` | `backend/tests/test_accounts_auth_api.py::test_rate_is_counted_by_address`; обход заголовком — `…::test_rate_survives_a_forged_forwarded_for_header` | автотест |
| Верный код → пара access/refresh, пользователь заводится или находится по канону | `backend/tests/test_accounts_auth_api.py::test_sign_in_creates_the_account_and_returns_a_token_pair`, `…::test_the_same_number_in_two_formats_is_one_user` | автотест |
| Неверный код N раз → код инвалидируется | `backend/tests/test_accounts_codes.py::test_attempts_are_finite_and_kill_the_code`; смежное — `…::test_attempts_are_counted_atomically`, `…::test_wrong_attempt_never_rewrites_the_code_record`, `…::test_correct_code_burns_after_use` | автотест (проверено и то, что после исчерпания попыток не работает ВЕРНЫЙ код) |
| Код просрочен → отказ с кодом, отличным от «неверный» | `backend/tests/test_accounts_codes.py::test_missing_code_is_not_the_same_refusal_as_wrong_one`, `backend/tests/test_accounts_auth_api.py::test_expired_code_is_told_apart_from_a_wrong_one` | автотест (частично). Просрочка имитируется исчезновением записи (`cache.clear()`), настоящий TTL Redis тестом не отсчитывается — см. список 3 |
| `+7…` и `87…` — один пользователь | `backend/tests/test_accounts_phone.py::test_one_device_one_canonical_string` (7 написаний), `…::test_refuses_what_is_not_a_kazakh_number`, `backend/tests/test_accounts_auth_api.py::test_the_same_number_in_two_formats_is_one_user` | автотест |
| Справочные эндпоинты без токена → 200 | `backend/tests/test_accounts_auth_api.py::test_reference_endpoints_still_work_without_a_token` (`/config/`, `/teams/`, `/matches/`, `/standings/`) | автотест |
| Четвёртый код за час на один номер с разных адресов → лимит по номеру | `backend/tests/test_accounts_auth_api.py::test_quota_is_counted_by_number_across_addresses` (`sms_quota_exceeded`); на сервисе — `backend/tests/test_accounts_codes.py::test_quota_counts_the_phone_not_the_caller`, `…::test_daily_quota_closes_what_hourly_lets_through` | автотест |
| Apple-токен чужой подписи / чужой `aud` / просроченный → вход отклонён | `backend/tests/test_accounts_apple.py::test_foreign_token_does_not_open_an_account` (параметризован `aud`, `iss`, `exp`), `…::test_token_signed_by_another_key_is_refused`, `…::test_unknown_key_id_is_refused_after_one_refetch`, `…::test_garbage_key_ids_cannot_be_used_to_make_us_call_apple`, `…::test_empty_client_ids_is_our_misconfiguration_not_a_user_refusal` | автотест (подпись гоняется настоящим RS256 на своём JWKS через `respx`) |
| Тестовые пары «номер → код» не заданы → обходного пути нет вовсе | `backend/tests/test_accounts_codes.py::TestTestPhones::test_no_backdoor_when_variable_is_empty`, `…::test_forgotten_variable_does_not_work_outside_debug`, `…::test_explicit_flag_turns_them_on_in_prod`, `…::test_typo_in_the_variable_is_loud`; старт — `backend/tests/test_accounts_sms_provider.py::TestStartupChecks::test_fixed_codes_outside_debug_are_an_error` | автотест |
| `make gen-api` → Dart-клиент с телом запроса компилируется, `flutter analyze` чист | `.github/workflows/mobile.yml` (шаги «Dart-клиент не разошёлся со схемой», `flutter analyze`, `flutter test`) | CI + ручной прогон этапа (журнал: 175 Dart-тестов зелёные; проба вскрыла `multipart`-тела и игнор `readOnly`) |

## Этап 4 — эндпоинты фэнтези

| Критерий | Тест | Как проверено |
|---|---|---|
| Аноним на любом `/fantasy/my-team/*` → 401 | `backend/tests/test_fantasy_my_team_api.py::test_my_team_paths_are_closed_to_anonymous` (3 пути); от карты URL, а не от списка — `backend/tests/test_api_auth_contract.py::test_authenticated_path_answers_anonymous_with_401` + `…::test_the_map_of_authenticated_paths_is_not_empty` | автотест (второй закрывает и пути, которых ещё нет) |
| Чужой `team_id` в теле правки игнорируется | `backend/tests/test_fantasy_my_team_api.py::test_foreign_team_id_in_the_body_is_ignored` | автотест |
| Чужой состав тура до дедлайна не отдаётся, после — отдаётся | `backend/tests/test_fantasy_points_api.py::test_a_foreign_squad_is_hidden_until_the_deadline` (403 `squad_hidden` → 200); смежное — `…::test_a_team_from_another_series_is_not_found` | автотест |
| **DoD:** состав после дедлайна → 400 `round_locked`, БД не изменилась | `backend/tests/test_fantasy_my_team_api.py::test_squad_after_the_deadline_is_refused_and_changes_nothing` | автотест (состав сверяется до и после) |
| **DoD:** невалидный состав → 400 с кодом, отличающим причину | `backend/tests/test_fantasy_my_team_api.py::test_invalid_squads_are_refused_with_distinguishable_codes` (параметризован: `invalid`, `squad_duplicate`, `squad_scheme`, `formation_invalid`), `…::test_budget_refusal_names_the_budget`, `…::test_the_club_limit_is_counted_by_the_frozen_snapshot` | автотест |
| Правка состава прошла → ответ несёт трансферы, цену и остаток бесплатных | `backend/tests/test_fantasy_my_team_api.py::test_squad_is_written_and_priced` | автотест |
| Очки тура: каждое начисление названо правилом, игроком и матчем, отменённые помечены | `backend/tests/test_fantasy_points_api.py::test_points_name_the_rule_the_player_and_the_match`; смежное — `…::test_the_round_total_is_null_until_it_is_counted` | автотест (частично). Тест утверждает `rule_code`, `match` и `is_voided`; поле `player` в утверждениях не проверяется — оно есть в `PointsEntrySerializer` (`apps/fantasy/serializers.py:224-237`) и, значит, в схеме |
| Схема: каждая операция объявляет ровно те параметры, что читает | `backend/tests/test_api_contract.py::test_operations_declare_only_parameters_they_read` (параметризован путями фэнтези, включая `/rounds/{round}/points/` с единственным `team`) | автотест |
| `POST /my-team/` второй раз → отказ с машинным кодом | `backend/tests/test_fantasy_my_team_api.py::test_team_is_created_once_per_series` (`team_exists`, одна команда в БД); переименование — `…::test_team_is_renamed_in_place` | автотест |
| `sort=points` → 400 `invalid_parameter` | `backend/tests/test_fantasy_players_api.py::test_bad_parameters_are_the_clients_error` (случай `points_is_not_a_sort` плюс пять соседних) | автотест |
| Фишка снята `DELETE` до дедлайна → снова доступна; после дедлайна → 400 `round_locked` | `backend/tests/test_fantasy_my_team_api.py::test_chip_is_played_and_taken_back`, `…::test_chip_after_the_deadline_is_refused`; на движке — `backend/tests/test_fantasy_transfers.py::test_chip_can_be_cancelled_while_the_round_is_open` | автотест (частично). По HTTP после дедлайна проверен `POST` (включение), а не `DELETE`; отказ `cancel_chip` после дедлайна закрыт тестом движка |

## Этап 5 — лиги

| Критерий | Тест | Как проверено |
|---|---|---|
| Код лиги выдан криптографическим генератором и не повторяет существующий | `backend/tests/test_fantasy_leagues_api.py::test_invite_code_is_random_and_readable` (500 кодов без повтора, алфавит без `0/O/1/I`) | автотест (частично). Что источник — `secrets`, а не `random`, тест не доказывает (сказано в его же докстроке): инвариант 6 держится чтением кода и pro-review |
| Неверный код → отказ не сообщает, существует ли лига | `backend/tests/test_fantasy_leagues_api.py::test_wrong_code_does_not_say_whether_such_a_league_exists` (сверяется тело целиком); соседнее — `…::test_mini_league_standings_are_invisible_to_outsiders`, `…::test_empty_code_does_not_join_an_automatic_league` | автотест |
| 101-й участник мини-лиги → `league_full` | `backend/tests/test_fantasy_leagues_api.py::test_hundred_and_first_member_is_refused` | автотест |
| Команда чужой серии → отказ | `backend/tests/test_fantasy_leagues_api.py::test_code_from_another_series_is_refused_by_its_own_code` (`league_foreign_series`) | автотест |
| Повторное вступление — не ошибка и не вторая строка | `backend/tests/test_fantasy_leagues_api.py::test_joining_twice_is_neither_an_error_nor_a_second_entry`; регистр — `…::test_lowercase_code_still_joins` | автотест |
| Таблица: равные суммы делят место (1, 1, 3), изменение — против предыдущего тура | `backend/tests/test_fantasy_leagues_api.py::test_equal_totals_share_the_place_and_the_next_one_is_skipped`, `…::test_standings_share_places_and_count_the_change_against_the_previous_round`, `…::test_place_change_is_empty_until_there_is_a_previous_round` | автотест |
| Пересчёт заполняет место в общей таблице серии, число запросов не выросло | `backend/tests/test_fantasy_recalculation.py::test_round_rank_is_shared_on_a_tie_and_the_next_place_is_skipped`, `…::test_round_rank_follows_the_totals_after_a_void`, бюджет — `…::test_writing_totals_does_not_grow_with_the_number_of_teams` (24 запроса на 12 и на 24 командах) | автотест |
| Смена любимого клуба → сразу в клубной лиге нового клуба, не в прежней | `backend/tests/test_fantasy_leagues_api.py::test_club_league_follows_the_favourite_club_without_any_manual_action` (смена настоящим `PATCH /me/`) | автотест |
| Выбран любимый клуб → состоит в его лиге без ручного действия | тот же тест; общая лига — `…::test_global_league_holds_every_team_of_the_series_and_ranks_them`; заведение лиг — `…::test_setup_of_automatic_leagues_is_idempotent`, `…::test_automatic_leagues_carry_no_name_and_no_code` | автотест |
| *(сверх критериев)* цена экрана «Мои лиги» не растёт по числу лиг | `backend/tests/test_fantasy_leagues_api.py::test_league_list_does_not_grow_with_the_number_of_mini_leagues` (5 и 30 лиг) | автотест, заведён на закрытии этапа поверх чекеров |

## Этап 6 — админка: ручная корректировка очков с логом

| Критерий | Тест | Как проверено |
|---|---|---|
| Комментарий обязателен, пустой не сохраняется | `backend/tests/test_fantasy_adjustments.py::test_empty_comment_is_not_saved` (форма и констрейнт БД), `…::test_admin_form_refuses_an_empty_comment` (экран админки); соседнее — `…::test_zero_delta_and_foreign_series_are_refused` | автотест |
| После регулярного пересчёта корректировка сохранилась и учтена в итоге | `backend/tests/test_fantasy_adjustments.py::test_adjustment_survives_the_regular_recalculation`; на зафиксированном туре — `…::test_adjustment_applies_to_a_finalized_round`; строка без состава — `…::test_a_team_without_a_squad_still_gets_its_adjustment` | автотест |
| Пересчёт трижды подряд → итог с корректировкой не изменился | `backend/tests/test_fantasy_adjustments.py::test_three_runs_with_an_adjustment_change_nothing`; повторное применение узкого пути — `…::test_applying_twice_changes_nothing_the_second_time`; бюджет — `…::test_recalculation_query_budget_holds_with_adjustments` | автотест |
| В логе видны автор, время, тур, команда, дельта и комментарий | `backend/tests/test_fantasy_adjustments.py::test_admin_takes_the_author_from_the_session_and_logs_everything`; неизменяемость лога — `…::test_admin_forbids_editing_and_deleting_the_log` | автотест |
| Отмена → итог возвращается к расчётному, запись в логе остаётся | `backend/tests/test_fantasy_adjustments.py::test_cancelled_adjustment_returns_the_total_and_keeps_the_log`, `…::test_admin_cancels_without_erasing`, `…::test_cancelling_the_only_adjustment_of_a_squadless_team_removes_the_row`, `…::test_cancelling_does_not_erase_a_row_that_stands_on_its_own` | автотест |
| *(сверх критериев)* корректировка видна пользователю строкой и двигает таблицу лиги | `backend/tests/test_fantasy_points_api.py::test_manual_adjustment_shows_up_as_its_own_line` (в ответе нет `comment`), `backend/tests/test_fantasy_leagues_api.py::test_manual_adjustment_moves_the_league_table`, `backend/tests/test_fantasy_adjustments.py::test_adjustment_moves_the_rank_of_everyone_around` | автотест |
| *(сверх критериев)* админка `accounts` — чтение плюс `is_active` | `backend/tests/test_accounts_admin.py::test_phone_and_apple_sub_survive_an_attempt_to_edit_them`, `…::test_blocking_a_user_is_the_one_thing_that_changes`, `…::test_staff_rights_are_not_granted_from_the_support_screen`, `…::test_users_are_neither_created_nor_deleted_here`, `…::test_user_screen_exists_and_finds_by_phone` | автотест |

---

## 1. Критерии без автотеста, проверенные руками

Таких критериев, у которых **не было бы ни одного** автотеста, в неделе нет. Ниже — то, что
проверено руками **в дополнение** к тестам, потому что тест этого класса вопросов не решает:

- **`make gen-api` и сборка Dart-клиента** (критерий этапа 3, тот же приём на этапах 1, 4, 5, 6).
  Ручные прогоны по журналу: этап 3 вскрыл, что все тела запросов выписывались `@MultiPart`
  (закрыто сужением `DEFAULT_PARSER_CLASSES` до `JSONParser`) и что `swagger_parser` игнорирует
  `readOnly` (заведён свой `TokenRefreshRequestSerializer`); этап 5 поймал переименование
  `KindEnum` → `TournamentKindEnum` и осиротевший `mobile/lib/api/models/kind_enum.dart`;
  этап 6 проверил нулевой `$ref` (`PointsAdjustment?`). В CI то же стережёт `.github/workflows/mobile.yml`.
- **Форма конверта ошибки на живом DRF** (этап 1). Обе minor pro-review — отказ списком сообщений и
  вложенная ошибка `ListField` — воспроизведены запросами до правки, и только потом записаны тестами
  `test_non_field_messages_survive_in_full` и `test_nested_field_errors_are_flattened_to_strings`.
- **Настоящий TTL кода на живом Redis** (этап 3). Замер руками: до фикса каждая неверная попытка
  давала 297 → 300 секунд, после — 297 → 297. В наборе тестов вместо этого закреплён инвариант, не
  зависящий от бэкенда кеша (`test_wrong_attempt_never_rewrites_the_code_record`), потому что
  прошлая версия теста подменяла кеш самодельным классом с методом `ttl` и проверяла заглушку.
- **Ручной вход по четырём номерам в dev-БД** (этап 3) — сквозная проверка `request-code → verify → /me/`
  через консольного поставщика SMS.
- **Перевод `fields` конверта на трёх языках** (долг W6). По журналу: «проверено живьём на трёх
  языках», что стандартные валидаторы DRF переводятся и в казахский. Тестом не закреплено.
- **Замеры бюджета запросов** этапов 1, 3, 4 (`checks/stage-{1,3,4}-metrics*.md`): прайс-лист 2,
  моя команда 9, расшифровка 9, запись состава 22, фишка 16, справочная часть 23, авторизация +1
  запрос. Тестами закреплены только два бюджета — пересчёт (24) и список лиг.
- **Отсутствие полей прав на экране пользователя** (`/admin/accounts/user/<id>/change/`) —
  подтверждено заказчиком глазами; в тестах закрыто `test_staff_rights_are_not_granted_from_the_support_screen`.

## 2. Критерии, не проверенные ничем

- **«Состав нарушает сразу несколько правил → отдаётся код первой непройденной проверки»** (этап 2).
  Прямого теста нет. Косвенно свойство видно в `test_bench_of_the_whole_series_is_rejected` (состав
  нарушает длину скамейки, пересечение со стартом и схему, а приходит один код `squad_bench`) и в
  `test_sixteenth_player_is_rejected`, но ни один тест не заявляет порядок проверок предметом
  утверждения — он держится докстрокой `backend/apps/fantasy/lineup.py:239`. Дешевле всего закрыть
  параметризованным тестом «состав с двумя нарушениями → код старшей проверки».

Частично непокрытые куски формулировок (сам критерий при этом проверен):

- **«…и порядка скамейки»** в критерии этапа 2 про поднятую цену: проверена только смена повязки.
- **`DELETE /my-team/chip/` после дедлайна** (этап 4): по HTTP после дедлайна гоняется `POST`;
  отказ `cancel_chip` закрыт тестом движка `test_chip_can_be_cancelled_while_the_round_is_open`.
- **`IntegrityError`** в критерии этапа 1 про не доменные исключения: гоняется только `KeyError`.
- **`player` в строке расшифровки** (этап 4): поле есть в сериализаторе и в схеме, но не утверждается
  тестом.
- **Источник `secrets`** для `invite_code` (этап 5): тест доказывает отсутствие повторов и алфавит,
  но не библиотеку генератора.

## 3. Что нельзя проверить в этом окружении — только на стенде после деплоя

- **Живой SMS-провайдер.** В репозитории есть только `ConsoleSmsProvider` и тестовый
  `RecordingProvider`; боевой Mobizon/SMSC.kz заказчиком не выбран (гейт §12). Проверено тестами:
  выбор поставщика по окружению, громкий отказ на неизвестном имени, консольный поставщик вне
  `DEBUG` — ошибка старта (`backend/tests/test_accounts_sms_provider.py`). **На стенде проверить:**
  доставку SMS на настоящий номер и то, что ключи провайдера пришли окружением, а не из репозитория.
- **Настоящий identity-токен Apple.** Все тесты подписывают токен своим ключом и отдают свой JWKS
  через `respx`; поход в `appleid.apple.com` не делается ни разу. **На стенде проверить:** вход с
  устройства с боевым `client_id`, ротацию ключей Apple и таймаут при недоступности Apple.
- **`QFL_APPLE_CLIENT_IDS`.** Поведение при **пустом** списке как раз покрыто автотестом —
  `test_empty_client_ids_is_our_misconfiguration_not_a_user_refusal` требует `ImproperlyConfigured`,
  а `backend/tests/test_accounts_sms_provider.py::TestStartupChecks::test_missing_apple_ids_are_only_a_warning`
  проверяет, что старт при этом не запрещён. **На стенде проверить:** что боевой идентификатор
  приложения выставлен; до этого кнопку «Войти через Apple» на клиенте показывать нельзя (долг W6).
- **`QFL_NUM_PROXIES=1` за nginx.** Тест `test_rate_survives_a_forged_forwarded_for_header`
  проверяет саму логику на настройке тестов; сколько прокси стоит перед приложением на стенде,
  из репозитория не видно. **На стенде проверить:** что ставки считаются по адресу клиента, а не по
  подставленному `X-Forwarded-For` и не на всех пользователей разом.
- **Реальный TTL и рестарт Redis** (истечение кода по времени, потеря кодов при рестарте): в тестах
  просрочка имитируется исчезновением записи.
- **`manage.py setup_fantasy_leagues <series_id>`** и `manage.py createsuperuser` — обязательные
  шаги развёртывания серии и выдачи прав. Идемпотентность команды закрыта тестом
  (`test_setup_of_automatic_leagues_is_idempotent`), но факт её запуска на стенде проверяется руками:
  забытая команда даёт не падение, а пустой экран «Мои лиги» у всех игроков серии.
