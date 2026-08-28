# pro-review — QFL-W1, финальное ревью всей ветки

База: `git diff main..HEAD` (`feature/QFL-W1-foundation`, 4 коммита, 51 файл).
Каждый изменённый файл (кроме `season_2026.json`, читан выборочно скриптом) прочитан целиком.
Верифицировано заново: `ruff check .`, `ruff format --check .`, `mypy .`, `pytest -q`,
`manage.py check`, `manage.py makemigrations --check --dry-run` — все зелёные (mypy 60/60 файлов
без ошибок, pytest весь набор проходит), подтверждает заявленный baseline.

Фокус — то, что постадийные ревью видеть не могли: дубли между этапами, сквозная связность
документ↔код↔тесты, протечки слоёв, готовность к неделям 2 и 4.

## Находки

🟠 **Major: 0**

🟡 **Minor: 3**

1. 🟡 `docs/data-audit.md:126-134` — раздел 7 (`ProviderCapabilities` для `ScraperProvider`)
   пропускает `has_missed_penalties`, хотя `capabilities.py` объявляет 6 флагов, а раздел 8
   этого же документа и `KFF_SCRAPER_CAPABILITIES` в коде используют `has_missed_penalties=True`.
   Это регрессия относительно того, что заявлено закрытым: `checks/stage-4-pro-review.md:170-172`
   утверждает «`has_missed_penalties = True` — на месте... Закрыто полностью», но `git show
   9419be4 -- docs/data-audit.md` показывает, что правкой было затронуто только `has_own_goals`;
   `has_missed_penalties` в код-блок раздела 7 так и не попал. Проверено по факту: `grep -n
   "has_missed_penalties" docs/data-audit.md` — 0 совпадений. Это тот самый документ-гейт недели 4
   («docs/data-audit.md отправлен заказчику» — `STAGES.md`), заказчик увидит неполный список.
   Фикс: дописать строку `has_missed_penalties = True    # тип missed_penalty подтверждён на
   выборке 19 матчей` в код-блок раздела 7.

2. 🟡 `backend/apps/providers/capabilities.py:89-96` + `backend/apps/providers/dto.py` —
   `MOCK_CAPABILITIES.has_saves=True` не подкреплён ни одним каналом данных нигде в кодовой базе,
   в отличие от всех остальных пяти флагов. Сравнение: `has_own_goals=True` →
   `MatchEvent.EventType.OWN_GOAL` существует и реально встречается в `season_2026.json` (2
   события); `has_missed_penalties=True` → `EventType.PENALTY_MISSED`, 1 событие в фикстурах;
   `has_assists=True` → `MatchEventDTO.assist_player_external_id` (10/25 голов). У `has_saves`
   нет ни `MatchEvent.EventType`, ни поля в `PlayerStatsDTO`/`MatchEventDTO`/`PlayerSeasonStats`
   — сейв структурно негде хранить, даже в идеальном моке (фикстуры реального сезона его
   объективно не содержат — источник не отдаёт, `docs/data-audit.md` §9 верно). Тест
   `tests/test_providers.py:90-91` (`test_all_rules_active_when_source_provides_everything`)
   утверждает, что на моке активны ВСЕ правила, включая `SAVES`/`PENALTY_SAVED`, — контракт
   врёт о готовности данных. Неделя 4, реализуя правило «сейвы», обнаружит разрыв абстракции
   только на месте. Фикс дешёвый и не ломающий: либо добавить `saves: int = 0` в `PlayerStatsDTO`
   и `PlayerSeasonStats` сейчас (dataclass/поле — безопасное расширение), либо честно выставить
   `MOCK_CAPABILITIES.has_saves=False` до появления канала данных и поправить тест.

3. 🟡 `backend/tests/test_ingest_mappers.py:38-45` и `backend/tests/test_matches_models.py:12-19`
   — фикстура pytest `tournament()` продублирована побайтово (одинаковые `slug`, `name_kk`,
   `name_ru`, `name_en`) в двух файлах теста; `backend/tests/conftest.py` не существует вовсе.
   Классический случай «каждый этап писал тесты в своём файле и выглядел чисто по отдельности».
   Фикс: вынести в `backend/tests/conftest.py` — на неделе 2 тестовых файлов с этой же фикстурой
   станет больше, и разъезжание неизбежно.

⚪ **Nit: 2**

4. ⚪ `backend/apps/ingest/mappers.py` — `upsert_stadium` (52-66), `upsert_team` (69-100),
   `upsert_match` (132-180) повторяют один и тот же паттерн «`_lookup` → собрать `fields: dict` →
   `create` если нет, иначе `setattr` в цикле + `save(update_fields=[...])`» три раза (фактически
   четыре считая `upsert_player`). Не баг и не блокер — но неделя 2 (полноценный ingest от
   `ScraperProvider`, больше сущностей) с высокой вероятностью добавит пятый-шестой такой блок.
   Небольшой generic-хелпер `_upsert(model, source, external_id, fields)` избавил бы от ~40 строк
   копипаста. Чисто стилистически, можно отложить на неделю 2.

5. ⚪ `backend/apps/providers/fixtures/loader.py:76-133` (`FixtureData.standings()`) —
   пересчитывает таблицу из результатов матчей (3/1/0 очка) вместо того, чтобы взять таблицу,
   которую источник реально отдаёт (`docs/data-audit.md` §3: `league:200:::::0:ru:table`,
   «полная, все 16 клубов»). `build_mock_fixtures.py` эти данные не сохраняет вовсе (использует
   страницу таблицы только для `next_game` в `build_upcoming`). Для мока это осознанный компромисс
   (комментарий в коде это объясняет — «один источник правды на фикстуры»), и он не влияет на
   `ScraperProvider`, который получит реальную таблицу напрямую. Просто отмечаю: если в реальной
   лиге когда-нибудь будут технические поражения/вычеты очков, наивный пересчёт по W/D/L разойдётся
   с реальной таблицей — не для этого PR, но не путать примитивный пересчёт мока с источником
   истины на будущее.

## Что не нашло проблем (адверсариально перепроверено, но подтверждено консистентным)

- `MatchEvent.EventType` (7 типов) ↔ `EVENT_TYPE_MAP` в `build_mock_fixtures.py` ↔ фактические
  типы событий в `season_2026.json` — 1:1 совпадение, посчитано скриптом
  (`{substitution, yellow_card, goal, red_card, own_goal, penalty_goal, penalty_missed}`).
- `RULE_REQUIREMENTS`/`RuleCode` в `capabilities.py` — ни одного коэффициента, только флаги
  требований (§11 соблюдён); подтверждено тестом `test_capabilities_map_contains_no_scoring_values`.
- `seed_mock.py` не пишет в модели напрямую — весь путь идёт через `ingest/mappers.py`
  (`_ensure_tournament` — единственное исключение, и то он использует `Tournament.objects
  .update_or_create`, справочный турнир не относится к DTO-границе провайдера, это сидинг
  самого приложения, не путь провайдера; консистентно с докстрингом файла).
  §11 «сервисы и репозитории, не вьюхи/команды» соблюдён.
  logic начисления очков в `providers/`/`ingest/` не протекла — искал явно, коэффициентов нет.
  `scripts/_rsc.py` действительно общий и используется обоими скриптами (`probe_source.py`,
  `build_mock_fixtures.py`) без копипаста — дедуп этапа 4 держится.
- Готовность к неделе 2 (`/matches/live/`): `Match.Meta.indexes` содержит индекс по `status` и
  `db_index=True` на `kickoff_at` — фильтрация live-матчей не упрётся в full scan с первого дня.
- Готовность к неделе 4: `MatchEvent.is_voided`/`voided_reason` заложены под пересчёт после VAR
  (§4.3), дедуп-констрейнt `matchevent_dedup` на NOT NULL `player` — идемпотентный пересчёт не
  сломается на NULL != NULL (было бы дырой без решения этапа 2). `PlayerSeasonStats.computed_at`
  предполагает место под агрегацию.
- `STAGES.md` решения (`Player.name_kk` пустой не подменяется, `city`/`city_kk` дублируются у
  Team и Stadium намеренно, `MatchStat` не создана, `Stadium` добавлен сверх ТЗ,
  `AUTH_USER_MODEL` заведён заранее, `is_technical` свёрнут в `Match.Status.TECHNICAL_DEFEAT`) —
  все сверены с фактическим кодом моделей, расхождений не нашёл.
- Фикстуры (`season_2026.json`): 16 клубов, 382 игрока, 24 матча, 239 событий, 86 без
  `player_external_id` (36%, близко к заявленным «43% на выборке аудита» — расхождение ожидаемо,
  разные выборки) — числа из `STAGES.md` подтверждены прогоном.
- `i18n-sweep` этапа 4 (0 находок) и `dead-code` этапа 3/4 — отчёты почитаны, выводы не
  противоречат тому, что вижу в финальном состоянии кода.

## Вердикт

**Approve with comments.**

0 critical, 0 major, 3 minor, 2 nit. Ни одна находка не блокирует PR: minor #1 — правка
документации перед отправкой заказчику (это буквально гейт недели 4, стоит поправить, но не
код); minor #2 — примечание для недели 4, дешёвый фикс, не влияет на текущий DoD; minor #3 и
nit #4-5 — housekeeping без функционального риска. Рекомендую закрыть minor #1 и #3 перед PR
(дёшево, за 10 минут), #2 зафиксировать как заметку в `STAGES.md` для недели 4 (уже есть похожий
блок про сейвы/пенальти — естественное место), #4/#5 можно оставить как есть.

**Проверено:** весь диф `main..HEAD` (51 файл) прочитан целиком, включая построчную сверку
`docs/data-audit.md` ↔ `capabilities.py` ↔ `MatchEvent.EventType` ↔ `season_2026.json` ↔ тесты;
JSON-фикстура верифицирована скриптом (счётчики сущностей и типов событий); `ruff`/`ruff format`/
`mypy`/`pytest`/`manage.py check`/`makemigrations --check` перезапущены и зелёные; STAGES.md-
решения всех 4 этапов сверены с фактическим кодом моделей и провайдеров.
