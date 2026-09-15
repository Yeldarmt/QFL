# Feature map: фэнтези (QFL-W8)

Дата: 2026-09-15 · Репо: монорепо QFL — контексты `backend`, `mobile`, `landing`
(`.claude/pipeline.config.md` → Platforms)

## Как работает сейчас

Фэнтези собрано за недели 4–7 и работает целиком: серия (`FantasySeries`) задаёт бюджет и
диапазон туров, администратор заводит прайс-лист (`PlayerPrice`), пользователь собирает
пятнадцать игроков, назначает капитана и вице, тратит трансферы и фишки. Начисление идёт
построчно в `FantasyPointsEntry` с кодом правила, коэффициенты живут в `ScoringRules.rules`
(`JSONField`) и правятся из админки без релиза. Пересчёт идемпотентен и переживает отмену
события по VAR. Лиги трёх видов — общая, клубная, мини по коду приглашения. Клиент на
Flutter повторяет всё это семью экранами, пуши недели 7 доставляют дедлайн и итоги.

Дыра ровно одна и она в данных, а не в механике: **прайс-лист отдаёт пять полей**, поэтому
выбор игрока на клиенте слепой — ни формы, ни статистики, ни готовности к туру.

## Точки входа

| Контекст | Роут / экран | Файлы |
|---|---|---|
| backend | `/api/v1/fantasy/series/current/` | `backend/apps/fantasy/views.py:110` |
| backend | `/api/v1/fantasy/players/` — прайс-лист | `views.py:144`, `serializers.py:98` |
| backend | `/api/v1/fantasy/my-team/` + `/squad/` + `/chip/` | `views.py:198,241,274` |
| backend | `/api/v1/fantasy/rounds/{round}/points/` | `views.py:315` |
| backend | `/api/v1/fantasy/leagues/` + `/join/` + `/{id}/standings/` | `views.py:364,396,417` |
| backend | подключение роутов | `backend/config/api_urls.py:24`, `apps/fantasy/urls.py:24-32` |
| mobile | `/fantasy` — «Моя команда» | `core/router/app_router.dart:76`, `features/fantasy/fantasy_screen.dart` |
| mobile | `/fantasy/points` — расшифровка очков | `app_router.dart:82`, `features/fantasy/points_screen.dart` |
| mobile | `/leagues`, `/leagues/join`, `/leagues/join/:code`, `/leagues/:id`, `/leagues/:id/points/:team` | `app_router.dart:94,102,114,121,126` |
| mobile | `/player/:id` — карточка игрока справочной части | `app_router.dart:188`, `features/catalog/player_screen.dart` |
| landing | фэнтези отдельной страницей **нет**; упоминается только в политике | `landing/pages/[[lang]]/privacy.vue` |

## Архитектура данных

**Backend — модели** (`backend/apps/fantasy/models.py`): `FantasySeries:32`,
`ScoringRules:73`, `FantasyRound:118`, `FantasyRoundMatch:193`, `PlayerPrice:235`,
`FantasyTeam:308`, `FantasySquad:347`, `FantasyTransfer:390`, `FantasyPointsEntry:431`,
`FantasyRoundScore:498`, `FantasyPointsAdjustment:576`, `FantasyLeague:671`,
`FantasyLeagueEntry:788`.

**Backend — сервисы** (бизнес-логика вне вьюх, §11):

| Файл | Что держит |
|---|---|
| `scoring.py` | `match_awards:86`, `played_until:139`, `match_appearances:346`, `award_round_points:372` |
| `rules.py` | форма набора правил и валидатор; `RULE_ORDER:68`, `validate_rules` |
| `lineup.py` | `formation_is_valid:107`, `effective_squad:123`, `set_squad:338`, `carry_over_squads:419` |
| `transfers.py` | `Chip:51` (3 фишки), `play_chip:122`, `free_transfers_for:189`, `record_transfers:252` |
| `recalculation.py` | `recalculate_round:81`, `apply_adjustments:128`, `recalculate_active_rounds:227`, `derive_status:488` |
| `schedule.py` | `round_deadline:66`, `setup_series_rounds:95`, `lock_due_rounds:126` |
| `leagues.py` | `standings:188` (оконный `Rank()`), `leagues_of:317`, `setup_series_leagues:460` |
| `teams.py` | `team_of:38`, `squad_of:81`, `round_points:124`, `budget_left:190` |
| `notifications.py` | `send_deadline_reminders:162`, `notify_round_points:186`, `notify_recalculated_rounds:224` |

**Celery** (`apps/fantasy/tasks.py`): `fantasy.recalculate_round_points:31`,
`fantasy.recalculate_active_rounds:64`, `fantasy.lock_fantasy_round:89`,
`fantasy.send_deadline_reminders:113`.

**Mobile — слой данных** (`mobile/lib/features/fantasy/data/`, 13 файлов):
`price_list_repository.dart`, `my_team_repository.dart`, `round_points_repository.dart`,
`price_catalog.dart`, `squad_draft.dart`, `squad_assembly.dart`, `squad_layout.dart`,
`transfer_preview.dart`, `round_breakdown.dart`, `deadline.dart`, `round_choice.dart`,
`pick_refusal_label.dart`, `squad_problem_label.dart`.
Riverpod-провайдеры: `my_team_providers.dart`, `price_list_providers.dart`,
`squad_draft_providers.dart`, `squad_assembly_providers.dart`, `round_points_providers.dart`,
`squad_summary_providers.dart`, `features/leagues/leagues_providers.dart`.

**Mobile — виджеты** (`features/fantasy/widgets/`): `squad_field.dart` (516 строк — поле),
`player_picker_sheet.dart` (394 — выбор игрока), `chips_sheet.dart`, `team_header.dart`,
`deadline_countdown.dart`, `player_points_tile.dart`, `round_summary.dart`,
`squad_selection_bar.dart`, `assembly_field.dart`, `team_creation_form.dart`.

**Флаги:** отдельных фичефлагов у фэнтези нет. Ближайший рубильник — `club_logos_enabled`
в `/config/` (используется `core/widgets/club_logo.dart`).

**i18n:** 366 ключей в каждой из трёх локалей `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`,
расхождений ноль (проверено разбором JSON). Казахская — шаблонная, несёт `@`-метаданные.

## Матрица контекстов

| Аспект | backend | mobile | landing |
|---|---|---|---|
| Правила начисления | источник правды, `ScoringRules` в БД | не знает о них, показывает расшифровку | текст правил на трёх языках (W7) |
| Валидация состава | источник правды (`lineup.py`) | дублирует для UX (§11) | — |
| Прайс-лист | `/fantasy/players/`, без пагинации, фильтры position/team/max_price, сортировки | фильтрует и сортирует на клиенте по загруженному списку | — |
| Статистика игрока | `PlayerSeasonStats` в `standings` | показана на `/player/:id` | — |
| Статистика в фэнтези | **не отдаётся** | **не показана** | — |
| Лиги | три вида, участие не материализовано кроме мини | четыре экрана | — |

Дублирования кода между контекстами нет: Dart-клиент генерируется из OpenAPI
(`make gen-api`), модели не пишутся руками.

## Зоны риска

1. **`FULL_TIME_MINUTE = 90` захардкожено** — `backend/apps/ingest/aggregation.py:22`.
   Добавленное время не моделируется вовсе: матч считается отыгранным до 90-й минуты,
   `played_until` (`scoring.py:139`) возвращает эту константу для завершённого матча.
   Аудит недели 1 подтверждает: источник добавленное время не отдаёт. Гол на `90'+3'`
   начисляется, а вот граница «60+ минут» у вышедшего на замену считается приближённо.
2. **Ассист заполнен примерно у половины голов.** `apps/ingest/mappers.py:479` резолвит
   `assist_player` по внешнему id либо номеру; аудит недели 1 — 10 из 25 голов выборки.
   Это очки, которых игрок не получил. Данные чужие, чинится только со стороны КФФ.
3. **Прайс-лист отдаёт пять полей** — `serializers.py:116`,
   `fields = ("id", "player", "club", "price", "position")`. Отсутствие очков в строке
   **зафиксировано решением kickoff этапа 4 недели 5** с обоснованием: очки хранятся на
   команду, у невостребованного игрока их нет, пустое поле читалось бы как честный ноль.
   Любая правка W8 обязана это решение либо переиграть явно, либо обойти сезонной
   статистикой, которая живёт отдельно и от команд не зависит.
4. **У `Player` нет ни фото, ни статуса готовности** — `apps/catalog/models.py:91`.
   Ни `photo_url`, ни травмы/дисквалификации. У `Team` `logo_url` есть (`models.py:74`).
   Травма — не поле источника, а редакторская работа: у конкурента `kpl.kz` это ручные
   `missing_next_reason` / `missing_next_comment`.
5. **`ScoringRules` активируются по возможностям провайдера** (`rules.py:36` →
   `providers/capabilities.active_rule_codes`). Сейвы и отражённые пенальти в
   `forbidden_rules()`: источник их не даёт, цена сухого матча вратарю поднята в
   компенсацию (решение заказчика 2026-08-30). Трогать набор правил без пересмотра этой
   компенсации нельзя.
6. **Туры не хронологичны** — тур 25 доигран раньше, чем сыгран тур 21. Уже кусало на
   неделе 4, `round_deadline:66` и `derive_status:488` это держат. Любая новая механика
   поверх туров (фазы, битва клубов на W10) обязана считаться с этим.
7. **Реверты в истории отсутствуют.** 21 коммит в `backend/apps/fantasy` (W4 — 6, W5 — 6,
   W6 — 4, W7 — 4), 12 в `mobile/lib/features/fantasy` (W6 — 8, W7 — 3, W3 — 1).
   Проблемных зон по истории не видно.

## Кандидаты на переиспользование

- **`PlayerSeasonStats`** — `backend/apps/standings/models.py:110`. Уже несёт
  `appearances`, `starts`, `minutes_played`, `goals`, `assists`, `penalties_scored`,
  `yellow_cards`, `red_cards`, `clean_sheets`, `goals_conceded`, `computed_at`. **Это
  готовый источник для карточки игрока в фэнтези** — считается по всему матчу, к
  фэнтези-командам не привязан, а значит обходит возражение из зоны риска 3.
  Сериализатор есть: `apps/standings/serializers.py:59`.
- **`season_stats_table.dart`** — `mobile/lib/features/catalog/widgets/`, уже рисует эту
  статистику на `/player/:id` (`player_screen.dart:153`). Перенести в шит выбора игрока
  дешевле, чем написать заново.
- **`PlayerWithSeasonStats`** — модель уже в сгенерированном клиенте
  (`mobile/lib/api/models/player_with_season_stats.dart`), перегенерация не нужна, если
  расширять существующий эндпоинт.
- **`player_picker_sheet.dart`** — фильтры, пустое состояние, `DataAgeBanner`, обработка
  отказа в выборе (`refusal`) уже на месте; W8 добавляет строки в карточку, а не экран.
- **`price_catalog.dart` + `price_list_repository.dart`** — клиентские фильтры и
  сортировка по загруженному прайс-листу; новые поля встраиваются сюда.
- **`FactRow`** — `mobile/lib/core/widgets/fact_row.dart`, строка «подпись — значение» с
  бейджем, используется карточкой игрока.
- **`ProviderCapabilities`** — `apps/providers/capabilities.py`. Если КФФ дополнит фид,
  новые правила и поля включаются через возможности провайдера, а не правкой кода.
