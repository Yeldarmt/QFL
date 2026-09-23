# Feature map: трансферы, дом фэнтези, сложность соперника (QFL-W11)

Дата: 2026-09-23. База: `main` = `ae0c152` (PR #10 замерджен, неделя 10 закрыта).
Контексты (`pipeline.config.md` → Platforms): **backend** (`backend/`) · **mobile** (`mobile/`) ·
**landing** (`landing/`).
Скоуп карты — три узла нарезки W8–W14 на неделю 11: **экран трансферов** (поле с ценами на
карточках, бюджет и Free Transfers в шапке), **дом фэнтези** (очки тура, среднее, максимум,
кнопки и ссылки) и **FDR** (цвет сложности соперника).
Дизайн-источник — скриншоты FPL от заказчика `~/Desktop/2026-09-21 17.17.50.jpg` (трансферы) и
`17.17.39.jpg` (дом), разобранные ещё на W10 (`.claude/tasks/QFL-W10/STAGES.md:23-26`). Своей
Figma нет (`design_source: none`) → `figma-spec`/`figma-compare` **skip**.

## Как работает сейчас

**Трансферы в продукте есть, а экрана трансферов нет.** Движок трансферов написан на W4–W6 и
живёт целиком на сервере: своей точки записи у трансфера нет принципиально — он считается
диффом состава внутри `PUT /my-team/squad/` (`apps/fantasy/urls.py:1-9`). Пользователь делает
трансфер прямо на «Моей команде»: панель игрока → «Ауыстыру» → модальный прайс-лист, пришедший
занимает место ушедшего (`fantasy_screen.dart:331`). Цену правки человек видит до сохранения
благодаря клиентскому предпросмотру (`TransferPreview`), а шапка держит бюджет, остаток
бесплатных и отсчёт на виду.

**Дома фэнтези нет вовсе.** Первый таб и стартовый экран — сразу «Моя команда»
(`app_routes.dart` `start()`, `app_shell.dart:37`); промежуточного экрана со сводкой тура между
навигацией и полем не существует. Ближайший родственник дома — `PointsScreen` (`/fantasy/points`),
он показывает расшифровку выбранного тура и карточку итога с местом, но входа в него только
один — иконка в шапке «Моей команды».

**Сложности соперника (FDR) нет ни в одном контексте** — ни модели, ни поля, ни цвета. Есть
ровно два комментария-обещания, оба указывают на одно и то же место
(`opponent_label.dart:13`, `app_l10n.dart:2640`), и есть данные, из которых её считают.

## Точки входа

| Контекст | Экран / эндпоинт | Файлы |
|---|---|---|
| mobile | «Моя команда» — единственное место, где сегодня делают трансфер | `features/fantasy/fantasy_screen.dart:43` (экран), `:110` (`_Team`), `:331` (`_replace` — замена игрока) |
| mobile | Шапка с бюджетом, бесплатными трансферами и отсчётом | `features/fantasy/widgets/team_header.dart:16`; остаток бесплатных берётся из предпросмотра, а не из ответа сервера — `:83-86` |
| mobile | Витрина выбора игрока (прайс-лист) — **только модальный шит, своего экрана и роута нет** | `features/fantasy/widgets/player_picker_sheet.dart:34` (`showPlayerPicker`), фильтры `:244`, строка `:410`; единственный вызывающий — `fantasy_screen.dart:335,357` |
| mobile | Панель игрока — вход в трансфер кнопкой «Заменить» | `features/fantasy/widgets/player_panel_sheet.dart:51` (`onReplace`), кнопка `:353` |
| mobile | Очки за тур с расшифровкой (ближайшее к «дому») | `features/fantasy/points_screen.dart:33`, карточка итога `widgets/round_summary.dart:20`, адрес `core/router/app_routes.dart` (`fantasyPoints = '/fantasy/points'`) |
| mobile | Подпись соперника — **точка входа FDR** | `features/fantasy/widgets/opponent_label.dart:14` (единый виджет для карточки поля, строки списка и панели) |
| mobile | Календарь матчей (цель ссылки «Fixtures») | `features/matches/matches_screen.dart:17`, лента туров `core/widgets/round_strip.dart:22` |
| backend | Правка состава = запись трансферов | `apps/fantasy/views.py:263` (`MyTeamSquadView`) → `PUT /api/v1/fantasy/my-team/squad/` |
| backend | Моя команда: бюджет, `free_transfers`, `transfer_baseline` | `apps/fantasy/views.py:220` → `GET /api/v1/fantasy/my-team/` |
| backend | Прайс-лист с фильтрами и сортировками | `apps/fantasy/views.py:152` → `GET /api/v1/fantasy/players/` |
| backend | Очки за тур | `apps/fantasy/views.py:337` → `GET /api/v1/fantasy/rounds/{round}/points/` |
| backend | Серия с турами и парами клубов | `apps/fantasy/views.py:114` → `GET /api/v1/fantasy/series/current/` |
| backend | Календарь (цель ссылки «Fixtures») | `apps/matches/views.py:96` → `GET /api/v1/matches/rounds/` |
| landing | — | ни трансферов, ни дома, ни FDR; фэнтези упоминается только в `pages/[[lang]]/privacy.vue` |

## Архитектура данных

**Контракт — источник правды** (`docs/openapi.yaml`, Dart-клиент генерируется `make gen-api`).

### Трансферы (готово на сервере)

`apps/fantasy/transfers.py` — весь движок:

| Что | Где |
|---|---|
| Бесплатный трансфер за тур, потолок накопления, штраф | `:39` (`FREE_TRANSFERS_PER_ROUND = 1`), `:40` (`FREE_TRANSFERS_CAP = 2`), `:41` (`TRANSFER_PENALTY = 4`) |
| Wildcard и минимум туров под него | `:48` (`WILDCARD_MIN_ROUNDS = 9`), `:92` (`wildcard_available`) |
| Остаток бесплатных на входе в тур | `:189` (`free_transfers_for`), массово — `:204`, снимок в поле — `:225` (`refresh_free_transfers`) |
| Дифф состава → строки трансферов | `:252` (`record_transfers`), база сравнения — `:288` (`last_squad_before`) |
| Цена трансферов (пересчитывается, а не назначается) | `:322` (`price_transfers`) |

Модели: `FantasyTransfer` (`models.py:425`), снимок `FantasyTeam.free_transfers`
(`models.py:342`) — производное поле, держится в согласии с расчётом в `price_transfers`.

Контракт: `MyTeamSerializer` (`serializers.py:381`) отдаёт `free_transfers` («на входе в
открытый тур; null — открытых туров нет») и `transfer_baseline` (набор, против которого движок
считает дифф); ответ на правку — `SquadUpdatedSerializer` (`serializers.py:440`): `transfers`
(`TransferOutcome`) + `budget_left`.

Клиент: `TransferPreview` (`features/fantasy/data/transfer_preview.dart:23`) считает «сколько
трансферов и во сколько очков» из `transferBaseline` + `freeTransfers` + `chip`;
`transferPreviewProvider` (`squad_summary_providers.dart:42`), остаток бюджета с учётом
несохранённого — `draftBudgetLeftProvider` (`:22`). Константа штрафа продублирована в Dart
осознанно и под тестом по контракту (`transfer_preview.dart:4-13`).

### Дом фэнтези (данных на «очки тура» хватает, на «среднее и максимум» — нет)

`FantasyRoundScore` (`models.py:583`) несёт по паре «команда + тур»: `points`,
`transfer_cost`, `adjustment`, `total`, `rank` (место за этот тур в **общей** таблице серии),
`counted_ids`, `captain`, `captain_multiplier`, `substitutions`. Витрина — `RoundPoints`
(`teams.py:148`, сборка `:165`) → `RoundPointsSerializer` (`serializers.py:525`), на клиенте
`RoundBreakdown` + `RoundSummary` (`widgets/round_summary.dart:20`: очки игроков, бонус
капитана, штраф за трансферы, ручная корректировка, итог, место).

**Среднего и максимума тура в репозитории нет ни в каком виде**: `grep -i "average|highest"` по
`apps/fantasy/*.py` даёт только форму игрока (`players.py:55` `form_average`, `price_list.py:45`).
Агрегата по всем командам тура не считает никто — материал (`FantasyRoundScore.total` по серии)
есть, витрины нет. Это новый контракт (аддитивное поле или новая точка), а не правка существующей.

Ссылки со снимка дома (`17.17.39.jpg`) и их состояние в репозитории:

| Ссылка | Что есть сегодня |
|---|---|
| Fixtures | есть экран и эндпоинт (`matches_screen.dart:17`, `/api/v1/matches/rounds/`) — нужен только вход |
| Player Statistics | прайс-лист есть, но **только модальным шитом из поля** (`player_picker_sheet.dart:34`); отдельного экрана и роута нет |
| Price Changes | **данных нет.** `PlayerPrice.price_history` заведено (`models.py:289`), но не пишется нигде и в контракт не выходит (единственные упоминания — сама модель); динамическое изменение цены объявлено вне MVP (`models.py:252-253`) |
| FDR | нет ничего, см. ниже |

### FDR (пусто; данные под расчёт лежат в двух приложениях)

- Пары тура: `RoundFixtureSerializer` (`serializers.py:35`, клубы идентификаторами) внутри
  `FantasyRoundShortSerializer` (`:54`, поле `fixtures`); на клиенте — `RoundOpponents`
  (`data/round_opponents.dart`) и `PlayerCalendar` (`data/player_calendar.dart`, глубина три
  тура вперёд и назад — `playerCalendarDepth:11`).
- Таблица как основа сложности: `Standing` (`apps/standings/models.py:9`) — `position`,
  `points`, `form`, `zone`, разница мячей.
- **Прецедент цветовой шкалы из БД, а не из кода:** `StandingZone`
  (`apps/standings/models.py:60`) держит `code`, три локализованных имени, `color`,
  `position_from`/`position_to`. Ровно та форма, в которой администратор правит пороги без релиза.

## Матрица контекстов

| Аспект | backend | mobile | landing |
|---|---|---|---|
| Движок трансферов | **есть целиком** (`transfers.py`) | предпросмотр цены дублирует формулу для UX (`transfer_preview.dart`) | — |
| Экран трансферов | точка записи не нужна (дифф в `PUT squad/`) | **нет**; трансфер делается in-place на «Моей команде» | — |
| Цена на карточке поля | `PlayerPriceSerializer` (`serializers.py:198`) отдаёт `price` | карточка места цену **не показывает** (`SquadSlot`, `squad_field.dart:606`) | — |
| Дом фэнтези | сводки тура (среднее/максимум) **нет** | экрана **нет**; ближайший — `points_screen.dart:33` | — |
| FDR | модели и поля **нет** | **нет**; место под цвет размечено (`opponent_label.dart:13`) | — |
| Локализация | явные `name_kk/ru/en` в справочниках | ARB kk/ru/en (`mobile/lib/l10n/arb/`), ключи трансферов уже есть: `fantasyTransfersLabel`, `fantasyTransfersMade`, `fantasyTransferCost`, `fantasyTransferSummary`, `pointsTransferCost` | три локали, фэнтези не показывает |

Дублирования между контекстами ровно одно и оно задокументировано: `transferPenalty = 4`
(`transfer_preview.dart:13`) против `TRANSFER_PENALTY` (`transfers.py:41`), равенство держит
тест по контракту.

## Webview-бриджи

Неприменимо: мобильный контекст — нативное Flutter-приложение, webview-репозитория у проекта нет.

## Зоны риска

- **Шкала FDR — это правило, и ему место в БД, а не в коде.** §11 запрещает хардкод правил
  начисления; FDR не начисление, но это тот же класс — пороги и цвета, которые администратор
  захочет править без релиза. Прецедент в репозитории уже есть (`StandingZone.color`), решение
  «поля модели vs константы» стоит взять на kickoff, а не по ходу.
- **Продуктовый вход не закрыт:** от чего считать сложность — модели нет, «считать от таблицы»
  названо предположением, а не решением (`QFL-W10/STAGES.md:67-69`, память `roadmap-w8-w14`).
- **«Price Changes» нереализуема как есть:** `price_history` — поле-обещание без единой записи,
  а динамика цен объявлена вне MVP. Ссылка с дома либо ведёт в пустоту, либо неделя заводит
  запись истории — это расширение скоупа, не ссылка.
- **Второе место, где показывается цена правки.** Экран трансферов повторит то, что сегодня
  показывает шапка. Считать надо тем же `TransferPreview`: третья формула цены разойдётся с
  сервером ровно там, где человек принимает решение.
- **У фэнтези нет кеша by design** (`my_team_providers.dart:23-25`, гейт в `pipeline.config.md`):
  новый экран трансферов унаследует «без сети не открывается», и это тот же открытый вопрос
  заказчику, что вынесен в `QFL-W8/checks/stage-7-dod.md` §4.
- **Прайс-лист живёт только шитом.** Ссылка «Player Statistics» с дома потребует либо экрана,
  либо открытия шита не с поля — в обоих случаях у `showPlayerPicker` появится второй
  вызывающий, а он сегодня написан под один (обязательные `refuse`/`onPick`/`replacing`,
  `player_picker_sheet.dart:34`).
- Reverts в истории затронутых файлов нет; трансферы трогали `QFL-W4` (`5b6f857`), `QFL-W5`
  (`84d44f8`), `QFL-W6` (`a3fe9ca`), экран очков — `QFL-W6`/`QFL-W7`. Зона стабильная.

## Кандидаты на переиспользование

Экран трансферов:
- `TransferPreview` + `transferPreviewProvider` + `draftBudgetLeftProvider` — вся арифметика
  «сколько это стоит» уже написана и покрыта (`test/features/fantasy/transfer_preview_test.dart`).
- `showPlayerPicker` (`player_picker_sheet.dart:34`) — фильтры по амплуа/клубу/цене, сортировки,
  режим «по карману», отказ выбора; витрину заново не писать.
- `SquadField`/`SquadSlot` (`squad_field.dart:58`, `:606`) — поле с карточками мест; цену на
  карточку добавлять сюда же, а не рисовать второе поле.
- `TeamHeader` (`team_header.dart:16`) — шапка «бюджет · трансферы · отсчёт» уже ровно та, что
  на снимке трансферов; `PlayerPanelActions.onReplace` — существующий вход в замену.
- `squadDraftProvider` (`squad_draft_providers.dart:19`) — черновик состава с отказами схемы.

Дом фэнтези:
- `RoundSummary` (`round_summary.dart:20`) и `PointsLine` (`core/widgets/points_line.dart:17`) —
  готовая сетка «строка — значение» для очков тура.
- `RoundStrip` (`core/widgets/round_strip.dart:22`) — лента туров, общая с матчами и очками.
- `SectionTitle` (`core/widgets/section_title.dart:11`), `StatusView`, `LoadFailureView`,
  `AccountGuard` — стандартная обвязка экрана фэнтези.
- `LeagueCard`/`leagues_of` (`leagues.py:303`, `:317`) — образец «витрина считает место и итог
  одним ответом», если дому понадобятся место и сумма за серию.

FDR:
- `OpponentLabel` (`opponent_label.dart:14`) — единственная точка, где рисуется соперник на всех
  трёх экранах; цвет приезжает сюда и нигде больше.
- `RoundOpponents` (`data/round_opponents.dart`) и `PlayerCalendar` (`data/player_calendar.dart`) —
  пары тура и три будущих матча уже собраны.
- `StandingZone` (`apps/standings/models.py:60`) — образец модели цветовой шкалы с порогами и
  локализованными именами.
