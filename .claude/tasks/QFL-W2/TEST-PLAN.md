# TEST-PLAN — QFL-W2: справочный API и парсер kffleague.kz

**Дата:** 2026-08-28 · **Ветка:** `feature/QFL-W2-reference-api` (от `718d133`)
**Покрытие:** 186 автотестов, `ruff` 0, `mypy` 0/94 файлов.
Неделя бэкендовая: визуала нет, мобильного клиента ещё нет (неделя 3), поэтому «платформы»
здесь — это провайдер данных (`mock` / `scraper`) и режим источника (живой, кеш, недоступен).

## Как прогнать всё

```bash
make up && make migrate          # Postgres 16 + Redis + web + worker + beat
make test                        # 186 тестов, сети не касаются
make lint && make type           # ruff, mypy --strict
make schema                      # OpenAPI 3.1 → docs/openapi.yaml, валидность схемы
make seed-mock                    # детерминированные фикстуры сезона-2026 для ручных проверок
```

Автотесты **не ходят в сеть и не пишут в рабочий Redis** — `conftest.py` подменяет кеш на
locmem. Это не мелочь: до этой изоляции тест записал в рабочий Redis строку, которую я потом
прочитал в ручной проверке и почти списал на редизайн источника.

## Критерии приёмки → чем проверяются

### Этап 1 — HTTP-клиент источника и разбор RSC

| WHEN / THEN | Проверка |
|---|---|
| два запроса подряд → между ними ≥ 2 с | `test_second_request_waits_for_free_slot`, `test_busy_slot_blocks_request` |
| путь под `/api/` или `/_next/` → отказ до сетевого вызова | `test_disallowed_path_is_refused_before_network`, `test_next_path_is_refused_with_locale_prefix` |
| редирект на другой хост → запрос не выполняется, ошибка | `test_redirect_to_other_host_is_refused` (пара: `test_redirect_within_host_is_followed`) |
| payload оборван / структура изменилась → ошибка с маркером | `test_truncated_payload_fails_loudly`, `test_broken_json_fails_loudly`, `test_dict_after_rejects_array` |
| 5xx → ретраи с backoff, затем ошибка | `test_server_error_is_retried_then_raises`, `test_no_sleep_before_final_failure`, `test_network_error_is_retried` |
| разбор RSC покрыт тестами без сети | весь `tests/test_kff_rsc.py` (10 тестов, фикстуры payload на диске) |
| повторный запрос в пределах TTL → из кеша | `test_second_request_within_ttl_comes_from_cache`, `test_cache_ttl_depends_on_page_type` |
| флаг обхода кеша → запрос к источнику | `test_bypass_cache_hits_source` |
| 429 → ждать `Retry-After` | `test_too_many_requests_honours_retry_after` |

Сверх критериев: предохранитель (`test_breaker_opens_after_repeated_failures`,
`test_successful_request_resets_breaker`), 404 отдельным типом ошибки
(`test_missing_page_has_its_own_error_type`) — без него обход диапазона id падал на первой
«дыре» в нумерации.

### Этап 2 — ScraperProvider, шесть методов §5.1

| WHEN / THEN | Проверка |
|---|---|
| любой из методов → DTO из реального payload | `tests/test_kff_provider.py` (9 тестов на сохранённых живых payload) |
| `second_yellow` → сохраняется отдельным типом | `test_events_include_second_yellow`, `test_events_map_all_source_types` |
| неизвестный тип события → ошибка с названием | `test_unknown_event_type_fails_loudly` |
| таблица с `/ru/premier-league`, содержит `zone` и `form` | `test_standings_keep_zone_and_form`, `test_get_standings_uses_premier_league_page` |
| `makemigrations --check` → изменений нет | `docker compose exec -T web python manage.py makemigrations --check --dry-run` (в CI) |
| `mypy .` → 0 ошибок | `make type` |
| обновление клуба без `name_kk` → сохранённое не затирается | `test_team_update_without_kazakh_name_keeps_stored_one` |
| создание клуба без `name_kk` → `IngestError` | `test_team_without_kazakh_name_fails_instead_of_substituting_russian` |
| `get_match_ids(2026)` → id матчей сезона из sitemap | `test_match_ids_from_sitemap`, `test_get_match_ids_reads_sitemap` |

Сверх критериев: незнакомый статус матча падает громко (`test_unknown_status_fails_loudly`) —
карта статусов построена на 178 реальных страницах, а не на догадке; время матча
конвертируется из алматинского в UTC (`test_kickoff_at_converts_almaty_local_time_to_utc`).

### Этап 3 — задачи ingest, расписание §6.4, алерты §11

| WHEN / THEN | Проверка |
|---|---|
| `sync_matches` дважды на тех же данных → счётчики не изменились | `test_sync_matches_is_idempotent` |
| нет live-матчей → ни одного запроса к источнику | `test_sync_live_matches_does_not_touch_source_without_live` |
| пустая таблица → задача падает, алерт, база не перезаписана | `test_empty_standings_raise_and_alert`, `test_empty_standings_raise_instead_of_wiping_table` |
| структура изменилась → алерт содержит маркер | `test_structure_change_and_outage_give_different_alerts` |
| события пришли раньше состава → сначала грузится состав | `test_sync_live_matches_loads_lineup_before_events` |
| расписание применено → periodic tasks правятся без релиза | `test_schedule_command_is_idempotent` + ручная проверка в админке (ниже) |
| 8 live-матчей → проход укладывается в интервал, задачи не накладываются | `test_slow_source_raises_alert` (порог), ручной замер в день тура (ниже) |
| агрегация → минуты выведены из замен | `tests/test_ingest_aggregation.py` (11 тестов) |
| токен Telegram не задан → алерт в лог, задача не падает | `test_without_token_alert_goes_to_log_only`, `test_telegram_failure_does_not_break_task` |

Сверх критериев: полуоткрытый интервал присутствия на поле — минута замены принадлежит
вышедшему (`test_goal_in_substitution_minute_counts_once`), иначе один мяч засчитался бы
дважды; троттлинг `sync_matches` вне дней туров (`test_matches_sync_throttles_outside_matchdays`,
`test_matchday_disables_throttle`); кулдаун алерта о медленном источнике
(`test_slow_source_alert_has_cooldown`).

### Этап 4 — эндпоинты справочной части §6.3

| WHEN / THEN | Проверка |
|---|---|
| `/matches/?round=23` → матчи тура с cursor-пагинацией | `test_matches_list_filters_by_round`, `test_matches_list_is_cursor_paginated` |
| `/matches/live/` дважды за 10 с → второй из кеша | `test_live_endpoint_returns_only_live_matches` + `test_live_cache_does_not_mix_languages` |
| `Accept-Language: kk` → казахские названия клубов | `test_localized_name_follows_accept_language`, `test_teams_sorted_by_requested_language` |
| у игрока нет казахского имени → русская форма, поле не пустое | `test_player_name_follows_language` |
| статус матча / тип события → код enum, не подпись | `test_status_is_returned_as_code_not_label` |
| `/config/` → зоны из настроек, не из клиента | `test_config_exposes_zones_and_current_round`, `test_zone_label_follows_language` |
| `make schema` → схема валидна, все девять эндпоинтов | `test_schema_is_served`, `test_openapi_schema_is_served`; в CI шаг «OpenAPI-схема не разошлась с кодом» сверяет `docs/openapi.yaml` с сериализаторами |
| в ответе все три языковых поля | `test_teams_expose_three_languages` |
| админ изменил зону → `/config/` отдаёт новое | `test_config_zone_change_is_visible_without_restart` |
| карточка игрока → статистика сезона | `test_player_detail_includes_season_stats` |
| `/rounds/` → туры с датами и признаком текущего | `test_rounds_endpoint_marks_current_round`, `test_current_round_survives_rescheduled_match` |
| флаг `club_logos_enabled` выключен → логотипы не показывать | `test_logo_url_is_hidden_when_flag_is_off` (поле убирается из ответа, а не «советуется») |
| в репозитории и хранилище нет файлов логотипов и фото | `test_fixtures_contain_no_photos_or_logos`, `deps-audit` по бинарным файлам ветки |

### Этап 5 — сверка с источником (DoD недели)

| WHEN / THEN | Проверка |
|---|---|
| 16 строк таблицы совпадают по позиции, очкам, разнице, форме | `python -m scripts.verify_round --round 22` → 0 расхождений; `docs/ingest-verification.md` |
| счёт, составы и события каждого матча совпадают с сайтом | там же: 8 матчей, 139 событий, 348 заявок |
| повторный ingest → счётчики не изменились | три прогона бэкфилла, таблица до/после в отчёте; плюс `test_apply_match_details_is_idempotent`, `test_rebuild_is_idempotent`, `test_standings_upsert_is_idempotent` |
| расхождение → в отчёте с причиной, а не молча исправлено | два найденных блокера описаны в отчёте с причиной и регресс-тестами (`test_player_missing_from_catalog_is_created_from_lineup`, `test_stadium_is_created_from_match_details`) |
| события и составы: количество, минуты, типы, игроки | сверка сравнивает кортежи целиком, включая фамилию и гражданство |
| сверка читает источник в обход `parsers.py` и DTO | `verify_round.py` не импортирует ни `parsers`, ни `rsc`, ни DTO — только `KffClient` (ради §5.2) |

## Рецепты симуляции состояний

Аналог «throttle / block / offline / краш» для бэкенда — это состояния внешнего источника.
Все проверяются без похода в живой источник, кроме отдельно помеченных.

| Состояние | Как воспроизвести | Ожидаемое поведение |
|---|---|---|
| **Источник тормозит** | `httpx.MockTransport` с задержкой > порога (`test_slow_response_is_counted`) | алерт «отвечает медленнее обычного» с кулдауном; задача не падает |
| **Источник отдаёт 429** | mock-транспорт с `Retry-After: 5` | клиент ждёт указанное время, затем повторяет |
| **Источник недоступен (offline)** | mock-транспорт, поднимающий `httpx.ConnectError`; живой аналог — остановить сеть контейнера | ретраи с backoff → `SourceOutage` → алерт; после N отказов предохранитель размыкает цепь и перестаёт долбить источник |
| **Источник сменил вёрстку** | подменить фикстуру payload на обрезанную / без маркера | `RscFormatError` с указанием маркера; алерт отличается от алерта недоступности |
| **Источник отдал пустоту** | mock, возвращающий payload без строк таблицы | задача падает, таблица в БД НЕ перезаписывается пустой |
| **Незнакомые данные** | добавить в фикстуру событие с типом, которого нет в карте | `IngestError` с названием типа (молчаливый пропуск запрещён — так уже терялся `second_yellow`) |
| **Гонка троттлинга** | два процесса просят слот одновременно (`test_busy_slot_blocks_request`) | второй ждёт; §5.2 не нарушается |
| **Пересечение задач** | запустить `sync_live_matches` при занятом слоте | задачи не накладываются, проход укладывается в интервал |
| **Кеш пуст / Redis перезапущен** | `docker compose restart redis`, затем запрос | клиент идёт к источнику, троттлинг начинается с чистого слота |
| **Перестановка позиций в таблице** | `test_standings_survive_position_swap` | констрейнт DEFERRED, обмен позициями не падает |
| **Токен Telegram отсутствует** | снять `TELEGRAM_BOT_TOKEN` из окружения | алерт в лог, задача продолжается |
| **Живой прогон** *(ходит в источник, лимит §5.2)* | `make ingest-once`, `make backfill`, `python -m scripts.verify_round --round 22` | нужен явный `QFL_DATA_PROVIDER=scraper`; вне CI |

## Ручные проверки, которые автотест не заменяет

1. **Расписание в админке.** `make schedule` → `/admin/django_celery_beat/periodictask/`:
   пять задач с интервалами, интервал правится без релиза. Проверить, что `beat` их подхватил
   (`docker compose logs beat`) — расхождение манифеста и `INSTALLED_APPS` уже ронял beat молча.
2. **День тура на живых данных.** Единственный способ проверить `sync_live_matches`: минута,
   `live_phase`, изменение счёта по ходу, отсутствие наложения задач при 8 матчах.
3. **Локализация глазами.** `curl -H 'Accept-Language: kk' .../api/v1/teams/` — казахские
   названия клубов; они приходят только из списка матчей, поэтому проверить и после
   `sync_catalog` (страница клуба их не содержит).
4. **Сверка глазами заказчика.** Таблица в `docs/ingest-verification.md` рядом с
   `https://kffleague.kz/ru/matches/<id>` — доказательство DoD не требует запуска кода.

## Чего этот план не покрывает (осознанно)

- Live-путь на живых данных — только в день тура (см. ручную проверку 2).
- Отмена события после VAR: `is_voided` в данных не встречался, семантика неизвестна; влияет
  на пересчёт очков недели 4 (§4.3), вопрос открыт.
- Переносы матчей: четыре матча сезона перенесены на осень; смена даты уже загруженного матча
  не проверена.
- Граница сезонов.
- Смена провайдера: `external_ids[source]` даст второй набор сущностей вместо сопоставления
  (проверено на dev-базе: mock + kff = 32 клуба). Решается до `SotaProvider`.
- Начисление очков (§4) — неделя 4; в этой ветке проверяется только качество входных данных.
