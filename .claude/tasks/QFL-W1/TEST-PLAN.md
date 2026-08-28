# QFL-W1 — план проверки
Ветка: `feature/QFL-W1-foundation` · 4 коммита · Обновлено: 2026-08-28

Составлен из 22 критериев приёмки WHEN/THEN четырёх этапов. Автотестов — 52 в пяти файлах
плюс 2 смоук-теста, всего **55**. Ниже: что закрыто автотестом, что проверялось руками и
что проверить нельзя в принципе — с указанием причины.

## Как прогнать всё

```bash
make up                                              # web, worker, beat, postgres, redis
docker compose exec -T web python manage.py migrate  # миграции — отдельным шагом
make seed-mock                                       # 16 клубов, 3 тура
docker compose exec -T web pytest                    # 55 тестов
docker compose exec -T web ruff check . && docker compose exec -T web mypy .
docker compose exec -T web python manage.py check    # в т.ч. валидность QFL_DATA_PROVIDER
docker compose exec -T web python manage.py makemigrations --check --dry-run
```

## Этап 1 — аудит данных

| Критерий | Как проверено |
|---|---|
| По каждому из 8 полей §5.4 вердикт с путём в данных | Руками: `docs/data-audit.md` §4, 11 полей (8 из §5.4 + голы, посещаемость, легионер) |
| Данные в JSON → HTML-парсер не пишется, `selectolax` снят | Руками + `grep`: пакета нет ни в манифесте, ни в образе |
| Нет минут/ассистов → раздел «требует решения заказчика» | Руками: §8 и §10 документа |
| Между запросами к источнику ≥ 2 сек | Код: `MIN_INTERVAL_SEC = 2.0`, `fetch()` спит перед каждым запросом |
| Запрещённые robots.txt пути не запрашиваются | Код: `assert_allowed()` — первая строка `fetch()`, до кеша и сети |

**Автотестов нет намеренно:** пробник — инструмент аудита, а не рантайм-код; его проверка
означала бы обращения к чужому сайту из CI. Разбор RSC переезжает в `ScraperProvider` на
неделе 2 — там тесты обязательны (§11).

## Этап 2 — модели справочной части

| Критерий | Тест |
|---|---|
| `makemigrations --check` без изменений | CI-шаг + ручной прогон |
| `migrate` на чистой БД | Проверено дважды (пересоздание БД при смене `AUTH_USER_MODEL`) |
| Повторное одинаковое событие отклоняется БД | `test_duplicate_event_is_rejected_by_database` |
| `external_ids` под GIN-индексом | `test_external_ids_lookup_uses_gin_index` (проверяет `pg_indexes`, тип `USING gin`) |
| У клуба три поля `name_*`, `name_kk` обязателен | `test_team_requires_kazakh_name`, `test_team_name_follows_request_language` |
| У игрока `name_kk` пуст, а не подменён | `test_player_kazakh_name_stays_empty_instead_of_russian_fallback` |
| Событие без игрока не сохраняется | `test_event_without_player_is_rejected` |
| `mypy` 0 ошибок | Гейт |

Дополнительно: `test_same_minute_different_event_types_coexist` (гол и жёлтая на одной минуте
— не дубликат), `test_voided_event_is_kept_not_deleted` (§4.3), `test_teams_must_differ`,
`test_legionnaire_derived_from_citizenship` (4 параметра).

## Этап 3 — абстракция источника

| Критерий | Тест |
|---|---|
| `QFL_DATA_PROVIDER=mock` → `MockProvider` | `test_factory_returns_mock_provider` |
| Неизвестное значение → громкая ошибка, не фолбэк | `test_unknown_provider_fails_loudly_instead_of_falling_back`, `test_system_check_catches_bad_provider_before_runtime` |
| `has_saves=False` → правило неактивно | `test_rules_unsupported_by_source_are_inactive` |
| DTO строго dataclass | `test_dto_is_immutable`, `test_provider_capabilities_are_frozen` |
| Прямой вызов ABC невозможен | `test_data_provider_cannot_be_instantiated` |
| В карте правил нет коэффициентов (§11) | `test_capabilities_map_contains_no_scoring_values` |
| Все 12 правил §4.2 выражены кодами | `test_every_scoring_rule_of_the_spec_has_a_code` |

Маппер: `test_event_resolves_by_number_when_source_omits_player_id`,
`test_event_without_lineup_raises_instead_of_silent_skip`,
`test_apply_match_details_is_idempotent` (тройной прогон),
`test_partial_match_update_does_not_clear_known_stadium` (регрессия),
`test_team_without_kazakh_name_fails_instead_of_substituting_russian` (регрессия),
`test_empty_standings_raise_instead_of_wiping_table`.

## Этап 4 — фикстуры и seed_mock

| Критерий | Тест |
|---|---|
| `make seed-mock` → 16 клубов и 3 тура, код 0 | `test_seed_mock_loads_sixteen_clubs_and_three_rounds` + ручной прогон через `make` |
| Второй и третий прогон не меняют количество | `test_seed_mock_is_idempotent` |
| У клуба заполнены три языка | `test_every_club_has_three_language_names` |
| В репозитории нет логотипов и фото | `test_fixtures_contain_no_photos_or_logos` |
| Тест идемпотентности присутствует | он же выше |

Дополнительно: `test_players_keep_empty_kazakh_name_after_seed`,
`test_fixtures_contain_no_personal_data_beyond_players` (судьи и тренеры),
`test_partial_override_keeps_other_fixtures` (регрессия),
`test_upcoming_round_is_scheduled_so_deadlines_can_be_tested`,
`test_finished_matches_have_lineups_and_events`,
`test_events_include_rare_types_found_on_wider_sample`.

## Как воспроизвести краевые состояния

| Состояние | Рецепт |
|---|---|
| Опечатка в источнике данных | `docker compose exec -T -e QFL_DATA_PROVIDER=scrapper web python manage.py check` → `providers.E001` |
| Событие без игрока в составе | `MatchEventDTO(player_number=99)` без соответствующего `LineupSlotDTO` → `UnresolvedEventPlayerError` |
| Пустая таблица от парсера | `upsert_standings([], ...)` → `IngestError` (пустая таблица = сломанный парсер, а не пустая лига) |
| Клуб без казахского названия | `TeamDTO(name_kk="")` → `IngestError` |
| Неизвестный тип события у источника | добавить тип в кеш и прогнать `build_mock_fixtures.py` → падение с указанием типа |
| Повторный ingest | `make seed-mock` трижды → счётчики не меняются |
| Чистая база | `psql -c 'DROP DATABASE qfl' -c 'CREATE DATABASE qfl'` (сначала оборвать соединения `pg_terminate_backend`), затем `migrate` |

## Слепые зоны — проверить нельзя или не проверялось

1. **Реальный `ScraperProvider`** — не существует, неделя 2. Значит на живом источнике не
   проверено ничего, кроме самого аудита: rate limit, ретраи, алерты при пустых данных,
   поведение при редизайне сайта.
2. **Отражённый пенальти** — тип события у источника не встретился на 19 матчах. Возможно,
   он существует и ждёт на остальных турах; рекомендованный прогон по всем сыгранным турам
   (~180 запросов) не выполнялся.
3. **Минуты на поле** — механика вывода из замен описана в аудите, но кода ещё нет
   (неделя 2), значит и теста нет. Добавленное время источник не отдаёт вообще.
4. **Нагрузка** — `sync_live_matches` каждые 15 секунд (§6.4) не проверялась: задач ingest
   нет. Индексы под `/matches/live/` заложены (`status`, `kickoff_at`), но запросов ещё нет.
5. **Celery** — worker и beat поднимаются и живут, но ни одной задачи не зарегистрировано,
   расписание §6.4 не заведено.
6. **Флаги фэнтези** — `PlayerSeasonStats` и `Device` созданы, но не наполняются ничем:
   агрегация статистики — неделя 2, пуши — неделя 7.
7. **API** — эндпоинтов нет, `/api/v1/` пуст, `docs/openapi.yaml` содержит `paths: {}`.
   Локализация по `Accept-Language`, cursor-пагинация и кеш `/matches/live/` (§6.3) —
   неделя 2.
