# Feature map: фэнтези-движок, бэкенд (QFL-W4)

Дата: 2026-08-30 · Репо: `QPL` (монорепо), контекст — **backend** (`backend/`)
Ветка: `feature/QFL-W4-fantasy-engine` (от `feature/QFL-W3-flutter-skeleton`; своих коммитов ещё нет)
Источник фактов: код репозитория + живая база (`docker compose exec -T web python manage.py shell`), прогон 2026-08-30.

## Как обстоит сейчас (сводка)

Фэнтези на бэкенде **не существует**: приложение `apps.fantasy` зарегистрировано в
`INSTALLED_APPS`, но содержит только `apps.py` (6 строк) и пустой `models.py` (0 строк),
папка `migrations/` без единой миграции. Ни одной модели, сервиса, задачи, эндпоинта или
теста по фэнтези в репозитории нет. Вся неделя 4 — **greenfield**.

При этом **весь входной слой под начисление уже готов и наполнен реальными данными**:
события матчей с типами, отменой по VAR и дедуп-констрейнтом (`MatchEvent`), заявки на
матч (`Lineup`), вывод минут на поле из замен (`apps/ingest/aggregation.py`), сезонная
статистика (`PlayerSeasonStats`), карта «правило → требования к провайдеру»
(`apps/providers/capabilities.py`, коды правил §4.2 уже перечислены, без коэффициентов),
календарь тура (`apps/matches/services.py`) и `/api/v1/config/` как канал доставки
настроек клиенту. Живая база: 240 матчей сезона-2026, 2845 событий, 7562 заявки,
418 строк `PlayerSeasonStats`, 513 игроков, 16 клубов.

---

## 1. `backend/apps/fantasy/` — подтверждено: пусто, строится с нуля

| Файл | Строк | Содержимое |
|---|---|---|
| `backend/apps/fantasy/__init__.py` | 0 | — |
| `backend/apps/fantasy/apps.py` | 6 | `FantasyConfig(name="apps.fantasy", label="fantasy")` |
| `backend/apps/fantasy/models.py` | **0** | пусто |
| `backend/apps/fantasy/migrations/` | — | только `__init__.py`, ни одной миграции |

Приложение подключено: `backend/config/settings/base.py` — `"apps.fantasy"` в `INSTALLED_APPS`.
Слово `fantasy` во всём `backend/` встречается только в `apps/fantasy/apps.py`,
`config/settings/base.py`, а также как посторонние совпадения в `apps/providers/kff/client.py`
и `tests/test_ingest_mappers.py`. В `docs/openapi.yaml` — **0 упоминаний** фэнтези.

Значит, с нуля пишутся: все 11 моделей §6.2 (`FantasySeries`, `ScoringRules`, `FantasyRound`,
`PlayerPrice`, `FantasyTeam`, `FantasySquad`, `FantasyTransfer`, `FantasyPointsEntry`,
`FantasyRoundScore`, `FantasyLeague`, `FantasyLeagueEntry`), движок начисления, пересчёт,
дедлайны/заморозка/трансферы/автозамены/капитан, Celery-задачи и тесты.

Что переиспользуется как каркас: `apps/models_base.py:43-91` — `TimestampedModel`,
`ExternalIdsModel`, `LocalizedNameModel` + функция `localized_name()`
(`FantasySeries.name_*` — по §11 явными полями, не `modeltranslation`).
`ExternalIdsModel` фэнтези-сущностям **не нужен**: это наши сущности, не сущности источника —
тот же довод уже применён к `PlayerSeasonStats` (`apps/standings/models.py:116`).

---

## 2. Данные под начисление: `backend/apps/matches/models.py`

### `MatchEvent` (`backend/apps/matches/models.py:130-192`)

- **Типы** (`EventType`, строки 142-150): `goal`, `penalty_goal`, `penalty_missed`,
  `own_goal`, `yellow_card`, `second_yellow`, `red_card`, `substitution`.
- **VAR-отмена**: `is_voided: BooleanField(default=False)` + `voided_reason: CharField(255)`
  (строки 177-178). Событие не удаляется — помечается (§4.3).
- **Дедуп-констрейнт** (строки 184-189): `UniqueConstraint(match, event_type, minute, player)`
  под именем `matchevent_dedup`. `player` **обязателен** (строка 159) именно ради него:
  в Postgres `NULL != NULL`, на пустом игроке констрейнт дубликаты бы не задержал.
- **`assist_player`** (164-166) — ассистент; **`related_player`** (168-170) — двойное
  назначение: для `substitution` это вышедший на замену, для гола — пропустивший вратарь.
- Сырьё для разбора спорных начислений: `source_player_number`, `source_player_name` (172-173).
- Индекс `(match, minute)` (183).

### Живая база — типы событий и их количество (замер 2026-08-30)

| Тип | Всего | Отменённых (`is_voided`) |
|---|---|---|
| `substitution` | 1497 | 0 |
| `yellow_card` | 849 | 0 |
| `goal` | 378 | 0 |
| `penalty_goal` | 45 | 0 |
| `red_card` | 39 | 0 |
| `second_yellow` | 14 | 0 |
| `own_goal` | 14 | 0 |
| `penalty_missed` | 9 | 0 |
| **Итого** | **2845** | **0** |

Сопутствующие факты из той же выборки:
- `assist_player` заполнен у **224** событий — и **все 224 приходятся на тип `goal`**;
  у `penalty_goal` (45 шт.) ассистент не заполнен **ни разу**, у `own_goal` — ни разу.
  Ассистов у голов: 224 из 423 (`goal` + `penalty_goal`), то есть **53 %**.
- `related_player` заполнен у **1661** события: 1496 из 1497 замен (одна замена — pk 1896,
  матч 134, тур 13, 83-я минута — **без вышедшего игрока**) + 163 гола (вратарь).
- **Отменённых событий в базе ноль** — VAR-ветку пересчёта проверить на живых данных
  нечем, только синтетикой в тестах.

### `Lineup` (`backend/apps/matches/models.py:99-127`)

`match`, `team`, `player`, `jersey_number`, `position` (choices `Player.Position`),
`field_position`, `is_starter`, `is_captain`. Констрейнты: `lineup_unique_player`
(`match`,`player`) и `lineup_unique_number` (`match`,`team`,`jersey_number`).

Живая база: 7562 заявки, из них 3872 старта, `is_captain=True` — 352; заявки есть у
**176 матчей** (все сыгранные, кроме одного — см. риск R4). Размер заявки на матч
(обе команды): min 37, med 43, max 52. `field_position` заполнен у всех 7562 (значения
`C`, `RC`, `R`, `L`, `LC`).

### `Match` (`backend/apps/matches/models.py:14-96`)

Ключевое для W4: `season`, `round`, `kickoff_at` (nullable, индекс), `is_schedule_tentative`,
`status` (6 значений, включая `technical_defeat`), `home_score`/`away_score`,
`LIVE_STATUSES = (live, halftime)`, `protocol_url` (заведён именно под ручную сверку
начислений §4.3). Живая база: 240 матчей сезона-2026 — 176 `finished`, 63 `scheduled`,
**1 `technical_defeat`**; сезон в базе один (2026), туров 30 по 8 матчей.

---

## 3. Минуты на поле — уже выводятся, переиспользуемо целиком

Источник поля `minutes_played` не отдаёт (`docs/data-audit.md` §4, поле 3). Вывод сделан
в `backend/apps/ingest/aggregation.py` и это **единственное место в проекте, где минута
появляется расчётом**:

- `OnPitch` (`aggregation.py:47-70`) — полуоткрытый интервал `[start, end)`:
  минута замены принадлежит вышедшему, не ушедшему. `contains()` отдельно обрабатывает
  добавленное время: если `end >= 90`, событие 90+ (видели 97-ю минуту) считается «его».
- `on_pitch_intervals(match, events)` (`aggregation.py:82-111`) — публичная функция,
  возвращает `dict[player_id, OnPitch]`. Стартовый состав — с 0-й; вышедший на замену —
  с минуты выхода; уход по своей замене, красной или второй жёлтой; иначе до
  `FULL_TIME_MINUTE = 90`. **Не вышедший со скамейки в результат не попадает** —
  ровно та семантика, которую §4.2 требует для «вышел на поле».
- `_live_events(match)` (`aggregation.py:73-79`) — фильтрует `is_voided` **в Python**,
  чтобы не ходить мимо prefetch-кеша.
- `DISMISSAL_TYPES = (RED_CARD, SECOND_YELLOW)` (строка 26) — вторая жёлтая уже
  трактуется как удаление в расчёте минут.

**Вывод: движок очков обязан звать `on_pitch_intervals` и `_live_events`, а не
пересчитывать минуты своим кодом.** Иначе в проекте появится вторая, расходящаяся
формула минут — и «вышел на поле»/«60+» разъедутся со статистикой и с ценами игроков.
`_live_events` придётся сделать публичной (сейчас с подчёркиванием) либо вынести
общий модуль.

Дополнительно готовы: `_conceded_while_on_pitch` (`aggregation.py:114-126`, считает
голы соперника + автоголы своей команды, попавшие в интервал), `_team_conceded`
(`129-132`), константа `CLEAN_SHEET_MINUTES = 60` (строка 23).
Позиция для «сухого матча»/«пропущенных» берётся **из `Lineup.position`**
(`aggregation.py:161`, `DEFENSIVE_POSITIONS = (GK, DEF)`), а не из `Player.position` — см. риск R3.

---

## 4. `PlayerSeasonStats` (`backend/apps/standings/models.py:110-151`)

Поля: `player`, `tournament`, `season`, `team` (nullable), `appearances`, `starts`,
`minutes_played`, `goals`, `assists`, `penalties_scored`, `yellow_cards`, `red_cards`,
`clean_sheets`, `goals_conceded`, `computed_at`.
Констрейнт `playerseasonstats_unique` (`player`, `tournament`, `season`). `external_ids`
намеренно нет.

**Кто считает:** `rebuild_player_season_stats(tournament_id, season)`
(`apps/ingest/aggregation.py:188-215`) — под `@transaction.atomic`, через
`collect_season_totals` (`135-185`), которая обходит матчи со статусом
`FINISHED` **и `TECHNICAL_DEFEAT`** с `prefetch_related("events", "lineups")`.
Вызывается Celery-задачей `ingest.rebuild_player_stats`
(`apps/ingest/tasks.py:251-257`), в расписании — раз в сутки
(`apps/ingest/management/commands/setup_ingest_schedule.py:28`).

**Идемпотентность:** да, по конструкции — `update_or_create` по уникальному ключу,
все значения пересчитываются с нуля из событий, ничего не инкрементируется поверх
существующего (`aggregation.py:190-191` — это заявлено в докстроке). Ровно эта же
модель идемпотентности требуется от `recalculate_round_points` (§4.3).
⚠ Функция **не удаляет** строки игроков, которые перестали попадать в выборку — для
`FantasyPointsEntry` этого мало: при VAR-отмене начисление обязано **исчезнуть**, а не
остаться со старым значением, поэтому пересчёт тура должен либо перезаписывать
`points`, либо удалять записи, которых нет в новом расчёте.

Живая база: 418 строк `PlayerSeasonStats` при 513 игроках.

---

## 5. `backend/apps/providers/capabilities.py` — карта правил уже есть

- `ProviderCapabilities` (строки 11-20) — 6 флагов: `has_lineups`, `has_minutes_played`,
  `has_assists`, `has_saves`, `has_own_goals`, `has_missed_penalties`.
- `RuleCode` (23-37) — **коды правил §4.2 уже перечислены**, без единого коэффициента:
  `appearance`, `played_60`, `goal`, `assist`, `clean_sheet`, `goals_conceded`, `saves`,
  `penalty_saved`, `penalty_missed`, `yellow_card`, `red_card`, `own_goal`.
  Докстрока прямо говорит: «Значения коэффициентов — в `ScoringRules`, не здесь».
- `RULE_REQUIREMENTS` (42-55) — «правило требует таких-то данных»; пустой кортеж = работает
  на любом источнике (`goal`, `yellow_card`, `red_card`).
- `active_rule_codes(caps)` / `inactive_rule_codes(caps)` (58-72).
- Наборы: `KFF_SCRAPER_CAPABILITIES` (77-87) и `MOCK_CAPABILITIES` (92-99) — оба с
  `has_saves=False`; `ALL_CAPABILITIES` (102-109) — синтетика для теста самой функции.

**Что это значит для W4:** при текущем провайдере `active_rule_codes` даёт 10 кодов из 12;
неактивны `saves` и `penalty_saved`. Решением заказчика от 2026-08-30 эти два правила
**убираются из правил игры вовсе** — надо решить, остаются ли коды в `RuleCode`
(как «известное, но неактивное») или удаляются; если остаются, `ScoringRules` не должен их
отдавать пользователю. В `RuleCode` **нет кода второй жёлтой** — его придётся заводить
или маппить `second_yellow` на `red_card` (решение заказчика: считать как красную, −3).

---

## 6. Календарь: `backend/apps/matches/services.py` — на что опереть дедлайны

- `current_season()` (67-70) — максимальный `season` среди матчей.
- `rounds_total(season)` (73-82) — максимальный `round`.
- `rounds_summary(season)` (85-112) — `TypedDict RoundSummary`:
  `round`, `matches`, `first_kickoff_at` (**`Min("kickoff_at")`**), `last_kickoff_at`
  (`Max`), `finished`, `is_current`. **`first_kickoff_at` — это ровно та величина, от
  которой §4.1 отсчитывает дедлайн (за 60 минут до первого матча тура).**
- `current_round(season)` (115-143) — самый поздний тур, который уже начался или начнётся
  в окне `CURRENT_ROUND_WINDOW = timedelta(days=3)` (строка 20); фолбэк на первый тур
  календаря, если сезон не начался.
- `live_matches()` (34-41) — единая выборка «матч идёт»; `match_participants()` (44-64).

**Живая база на 2026-08-30 11:29 UTC:** `current_season=2026`, `current_round=25`,
`rounds_total=30`. И здесь два расхождения (риски R1, R2 ниже): туры **не** упорядочены
хронологически, а `MIN(kickoff_at)` тура 25 = **2026-04-18** — дедлайн, посчитанный
наивно, оказался бы в прошлом на четыре месяца.

---

## 7. `/api/v1/config/` — канал доставки правил и дедлайнов клиенту

`backend/config/api_views.py:22-68`, зарегистрирован в `backend/config/api_urls.py:18`.
`ConfigView` — `APIView` с `@extend_schema(responses=inline_serializer(name="Config", ...))`;
сейчас отдаёт `min_app_version`, `club_logos_enabled`, `languages`, `default_language`,
`timezone`, `tournament`, `current_season`, `current_round`, `rounds_total`,
`standing_zones`. Бизнес-логики во вьюхе нет — календарь берётся из `apps.matches.services`
(строки 41, 56-57).

**Образец «настройка живёт в БД, а не в коде»** — `StandingZone`
(`apps/standings/models.py:60-107`) + `setup_standing_zones` + миграция данных
`standings/0004_default_standing_zones.py`. Это готовый шаблон для `ScoringRules`:
модель в БД, идемпотентная management-команда/дата-миграция с дефолтами, выдача клиенту
через `/config/` (или через `/fantasy/series/current/` по §6.3).

⚠ Любое изменение ответа `/config/` — это изменение контракта: `make schema` →
`docs/openapi.yaml` → `make gen-api` (Dart-модель `mobile/lib/api/models/config.dart`,
`.freezed.dart`, `.g.dart`) **в том же PR** (CLAUDE.md). Плюс проверки схемы в
`backend/tests/test_api_contract.py`.

---

## 8. Тесты бэкенда

- Раскладка: `backend/tests/` (18 файлов `test_*.py`) + общие фикстуры
  `backend/tests/conftest.py`: `isolated_cache` (autouse, подменяет кеш на LocMem),
  `tournament`, `home_team`, `away_team`. Каталога `backend/apps/<app>/tests/` фактически нет.
- Конфиг — `backend/pyproject.toml`, `[tool.pytest.ini_options]`:
  `DJANGO_SETTINGS_MODULE = "config.settings.dev"`, `addopts = "-q --strict-markers"`.
  БД-тесты помечаются `@pytest.mark.django_db`.
- Прогон: `docker compose exec -T web pytest` (или `make test`).
  **Замер 2026-08-30: 231 passed** (72+72+72+15).
- Фикстуры данных: `backend/apps/providers/fixtures/season_2026.json` (351 КБ, реальный
  сезон-2026) + `loader.py`, грузится командой `seed_mock` (`make seed-mock`).
  В `backend/tests/fixtures/` — только `rsc/match_slice.txt` (сырьё парсера).
- Ближайший образец для тестов движка — `backend/tests/test_ingest_aggregation.py`
  (10,8 КБ): локальные фабрики `_player` / `_slot`, фикстура `match`, разбор минут
  «по одному случаю». Тест «полный тур» из DoD естественно строится поверх
  `season_2026.json` + `collect_season_totals`.
- Инструмент ручной сверки, который стоит взять за образец независимой проверки:
  `backend/scripts/verify_round.py` — намеренно **свой** разбор payload, чтобы не
  проверять парсер самим парсером. Тот же принцип напрашивается для DoD «совпадение с
  ручным расчётом»: эталон считать независимым кодом/таблицей, не движком.

---

## 9. Правила начисления §4.2 — полный список к реализации

Из `~/Desktop/QFL_TZ_v3_final.md`, строки 126-144.

| # | Событие | ВР | ЗАЩ | ПЗ | НАП | Код (`RuleCode`) | Данные есть? |
|---|---|---|---|---|---|---|---|
| 1 | Вышел на поле (до 60 мин) | 1 | 1 | 1 | 1 | `appearance` | да, через `on_pitch_intervals` |
| 2 | Сыграл 60+ минут | 2 | 2 | 2 | 2 | `played_60` | да, минуты выводятся из замен |
| 3 | Гол | 6 | 6 | 5 | 4 | `goal` | да: `goal` 378 + `penalty_goal` 45 |
| 4 | Ассист | 3 | 3 | 3 | 3 | `assist` | частично: 224 события, только у `goal` |
| 5 | Сухой матч (при 60+ мин) | **6*** | 4 | 1 | 0 | `clean_sheet` | да (счёт матча + минуты) |
| 6 | Каждые 2 пропущенных | −1 | −1 | 0 | 0 | `goals_conceded` | да (`_conceded_while_on_pitch`) |
| 7 | Отражённый пенальти | ~~5~~ | — | — | — | ~~`penalty_saved`~~ | **нет — правило убрано*** |
| 8 | Незабитый пенальти | −2 | −2 | −2 | −2 | `penalty_missed` | да: 9 событий |
| 9 | Жёлтая карточка | −1 | −1 | −1 | −1 | `yellow_card` | да: 849 событий |
| 10 | Красная карточка | −3 | −3 | −3 | −3 | `red_card` | да: 39 событий |
| 11 | Автогол | −2 | −2 | −2 | −2 | `own_goal` | да: 14 событий |
| 12 | Сейвы (1 очко за 3) | ~~1/3~~ | — | — | — | ~~`saves`~~ | **нет — правило убрано*** |
| 13 | **Вторая жёлтая** | −3 | −3 | −3 | −3 | нового кода нет | да: 14 событий* |

`*` — решения заказчика от 2026-08-30, см. ниже.

Сверх таблицы §4.2 требует: «все коэффициенты хранятся в конфигурации на бэкенде
(`ScoringRules`), а не в коде; правила должны меняться администратором без релиза».

### Решения заказчика от 2026-08-30 (`.claude/tasks/QFL-W2/DESIGN-QUESTIONS.md`, «Закрыто 2026-08-30»)

1. **Сейвы и отражённые пенальти убираются из правил.** Источник не отдаёт их ни в одном
   из 172 сыгранных матчей (2764 события, `docs/data-audit.md`); «спящее» правило било бы
   по метрике доверия §1.3. Компенсация — **сухой матч вратарю 6 очков вместо 4, защитнику
   остаётся 4** (в FPL вратарь добирает сейвами 1–2 очка сверх четвёрки; поднимать всем
   нельзя — вратарь снова сравняется с защитником). Число живёт в `ScoringRules` в БД.
2. **Вторая жёлтая считается как красная, −3.** Тип `second_yellow` источник отдаёт
   отдельным событием (14 за сезон); цена удаления не должна зависеть от того, пришла ли
   первая жёлтая отдельно — по данным сезона так бывает не всегда, и вариант «−1» сделал
   бы удаление дешевле обычной красной.

Оба решения — **в `ScoringRules`, не в коде** (§11). Гейт недели 4 закрыт: работу можно начинать.

### Прочие продуктовые границы, уже зафиксированные

- `.claude/memory/series-scope.md` (решение 2026-08-28): серия «Күзгі сериясы» —
  до тура **30** включительно, ≤ 8 туров, **Wildcard не вводится**; фишки — Тройной капитан
  и Скамейка в дело. **`start_round` нельзя зашивать как 23** — это поле данных, дефолт —
  первый тур, чей дедлайн ещё в будущем. Живой календарь это подтверждает: тур 23
  перенесён на 16-17 октября и весь помечен `is_schedule_tentative`, а играется сейчас
  тур 24 (29-31 августа).
- §4.1: 15 игроков (2/5/5/3), бюджет 100,0 млн, ≤ 3 из клуба, старт 11 (1 ВР, ≥3 ЗАЩ,
  ≥1 НАП), капитан ×2, вице-капитан при невыходе капитана, автозамены по `bench_order`,
  1 бесплатный трансфер с накоплением до 2, каждый сверх — −4, дедлайн за 60 минут до
  первого матча тура, `price_history` в модели предусмотреть.
- §4.3: статусы очков тура `live → provisional → final`; идемпотентный
  `recalculate_round_points`; VAR-отмена пересчитывает и шлёт корректирующий пуш;
  `FantasyPointsEntry` со ссылкой на конкретный `MatchEvent`; ручная корректировка в
  админке с обязательным комментарием и логом.
- §6.2 констрейнты: `UniqueConstraint(FantasyPointsEntry: team, round, player, event, rule_code)`,
  `UniqueConstraint(FantasyTeam: user, series)`, проверки состава в сервисе + БД.
- §6.4 задачи недели 4: `lock_fantasy_round` (каждую минуту), `recalculate_round_points`
  (после обновления событий), `finalize_round` (через 24 ч), `send_deadline_reminders`
  (ежечасно). Расписание живёт в БД — образец `setup_ingest_schedule.py`.

---

## 10. Зоны риска и расхождения ТЗ с данными

**R1. Дедлайн по `MIN(kickoff_at)` тура даёт дату в прошлом.** §4.1 требует дедлайн за
60 минут до первого матча тура. В живой базе туры **не хронологичны**: матч pk 43
(тур 25, клубы 4–10) сыгран **2026-04-18**, остальные 7 матчей тура 25 — 5-6 сентября.
Наивный `MIN` дал бы дедлайн 2026-04-18. Аналогично тур 22 (`MIN` 2026-05-10,
`MAX` 2026-08-16), тур 20 (05-06 → 08-02), тур 21 (05-17 → 09-09), тур 6 (04-18 → 09-05).
`FantasyRound.deadline_at` обязан считаться по матчам, которые **ещё не сыграны** (или быть
полем с ручной правкой администратором), иначе тур откроется уже замороженным.

**R2. `current_round()` возвращает 25, хотя играется тур 24.** По той же причине: матч от
18 апреля в туре 25 попадает под условие `kickoff_at <= now + 3 дня`
(`services.py:127-132`). На 2026-08-30 тур 24 играется прямо сейчас (4 из 8 матчей
`finished` 29 августа, 4 — на 30-31 августа), а `/config/` отдаёт `current_round=25`.
Опирать выбор «тура серии» на `current_round()` как есть — нельзя.

**R3. Позиция игрока: `Lineup.position` ≠ `Player.position` в 1060 заявках из 7562 (14 %).**
Затронуто **208 игроков из 513**, из них 684 случая — в стартовом составе.
Разбивка: FWD→MID 391, DEF→MID 379, MID→DEF 136, MID→FWD 130, FWD→DEF 16, DEF→FWD 5,
**GK→FWD 3**. §4.2 начисляет очки **по позиции**, а `aggregation.py:161` берёт позицию из
`Lineup`. Нужно явное решение: фэнтези-позиция фиксируется на уровне серии
(`Player.position`, замороженная в `PlayerPrice`, — как в FPL) или берётся из заявки на
матч. Молчаливое расхождение здесь даёт ровно тот спор о цифрах, который §4.3 запрещает.

**R4. Матч с техническим поражением: события есть, заявки нет.** Матч pk 195 (тур 21,
2026-08-08, счёт 3:0) — `status=technical_defeat`, **15 событий, 0 заявок**.
`collect_season_totals` включает такие матчи в выборку (`aggregation.py:142`), поэтому
голы и карточки из него попадают в сезонную статистику, а минуты и «вышел на поле» — нет.
Для фэнтези нужен явный ответ: считаются ли очки за события технически присуждённого
матча. Вопрос к заказчику, не изобретать обходной путь (§11).

**R5. Дедуп-констрейнт `(match, event_type, minute, player)` не различает два события
одного игрока в одну минуту.** Дубль гола в 45-ю минуту от одного игрока сохранить
физически нельзя. Пока сезон-2026 таких случаев не дал (проверок на коллизию нет), но
движок очков стоит на этом ключе, и потеря будет молчаливой.

**R6. Ассисты у пенальти отсутствуют системно.** Ассистент заполнен у 224 событий и **все
224 — тип `goal`**; у всех 45 `penalty_goal` его нет. Правило `assist` будет срабатывать
только на игровых голах — это ожидаемо (у пенальти ассиста и не бывает), но покрытие
ассистов у игровых голов **53 %** (224 из 423 голов вообще) означает, что часть реальных
ассистов теряется. Это влияет на DoD «совпадение с ручным расчётом»: эталон надо считать
по тем же событиям, что в базе, а не по протоколу лиги.

**R7. Отменённых событий в базе ноль** — ветку VAR-пересчёта нечем проверить на живых
данных. DoD «отмена гола уменьшает очки затронутых команд» закрывается только
синтетическим тестом (пометить `is_voided=True` и перезапустить пересчёт).

**R8. Добавленное время источник не отдаёт** (`docs/data-audit.md` §9, пункт 5):
`FULL_TIME_MINUTE = 90`, игрок, вышедший на 90+2, получит расчётные 0 минут и не получит
очко за «вышел на поле».

**R9. Одна замена без вышедшего игрока** (событие pk 1896, матч 134, тур 13, 83-я минута,
`source_player_name = "Александр Мрынский"`). `on_pitch_intervals` это переживает
(ушедший фиксируется, вышедший — нет), но при начислении «вышел на поле» такой игрок
пропадёт.

**R10. Тур 23 — весь `is_schedule_tentative=True`** (8 из 8, время 19:00 у всех), как и
туры 28, 29, 30, и 1 матч тура 27. Дедлайн, посчитанный от предварительного времени,
сдвинется — `lock_fantasy_round` обязан пересчитывать `deadline_at`, пока тур не заморожен.

---

## 11. Кандидаты на переиспользование (взять как есть, не переписывать)

| Что | Где | Зачем в W4 |
|---|---|---|
| `on_pitch_intervals`, `OnPitch`, `FULL_TIME_MINUTE`, `CLEAN_SHEET_MINUTES` | `backend/apps/ingest/aggregation.py:22-111` | минуты для `appearance` / `played_60` / `clean_sheet` — единственная формула минут в проекте |
| `_live_events` (фильтр `is_voided` в Python, мимо повторного запроса) | `backend/apps/ingest/aggregation.py:73-79` | база пересчёта; сделать публичной |
| `_conceded_while_on_pitch`, `_team_conceded` | `backend/apps/ingest/aggregation.py:114-132` | `goals_conceded`, `clean_sheet` |
| `RuleCode`, `RULE_REQUIREMENTS`, `active_rule_codes` | `backend/apps/providers/capabilities.py:23-72` | какие правила вообще вводить при текущем провайдере |
| `rounds_summary` / `RoundSummary.first_kickoff_at`, `current_round`, `current_season` | `backend/apps/matches/services.py:23-143` | база для `FantasyRound.deadline_at` — **с поправкой на R1/R2** |
| `StandingZone` + `setup_standing_zones` + дата-миграция `standings/0004` | `apps/standings/models.py:60-107`, `apps/standings/management/commands/`, `apps/standings/migrations/0004_default_standing_zones.py` | эталон «настройка в БД, дефолты идемпотентной командой, выдача через `/config/`» для `ScoringRules` |
| `TimestampedModel`, `LocalizedNameModel`, `localized_name()` | `backend/apps/models_base.py:33-91` | `FantasySeries.name_kk/ru/en`, временные метки |
| `setup_ingest_schedule` (расписание в БД, идемпотентная команда) | `apps/ingest/management/commands/setup_ingest_schedule.py` | шаблон для `lock_fantasy_round`, `recalculate_round_points`, `finalize_round`, `send_deadline_reminders` |
| `season_2026.json` + `seed_mock` | `backend/apps/providers/fixtures/` | данные для теста «полный тур» |
| `verify_round.py` (независимый от рантайма разбор) | `backend/scripts/verify_round.py` | принцип независимого эталона для DoD «совпадение с ручным расчётом» |
| `test_ingest_aggregation.py` (фабрики `_player`/`_slot`, разбор по случаям) | `backend/tests/test_ingest_aggregation.py` | образец структуры тестов движка |

**Хороший кандидат на «полный тур» из DoD — тур 22:** 8 матчей, все `finished`,
139 событий (65 замен, 47 жёлтых, 19 голов, 5 пенальти, 2 вторые жёлтые, 1 красная),
348 заявок, две команды с сухим матчем (клубы 6 и 1). Тур 25 для этого не годится —
1 сыгранный матч; тур 23 — 0 сыгранных.

---

## 12. Что НЕ входит в W4 (по плану §10)

Эндпоинты фэнтези `/api/v1/fantasy/*`, регистрация/JWT, лиги, админка цен и ручной
корректировки — это **неделя 5**. На неделе 4 из контракта затрагивается разве что
`/config/` (если правила и дедлайны решено отдавать там) — и тогда обязательны
`make schema` + `make gen-api` в том же PR.
