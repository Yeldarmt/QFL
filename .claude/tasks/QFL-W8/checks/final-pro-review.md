# QFL-W8 — финальный прогон по всей ветке — pro-review

Тикет: QFL-W8 (данные игрока — ассисты, очки за тур, готовность, прайс-лист).
Ветка: `feature/QFL-W8-player-data`, HEAD = `d255310`.
База: `git diff d6d44cf...HEAD` — вся задача целиком, семь этапов, 94 файла
(8263 insertions, 202 deletions).
Контекст: `.claude/tasks/QFL-W8/STAGES.md`, `STAGES-ARCHIVE.md`, `checks/stage-*.md` —
каждый этап уже прошёл pro-review на своём дифе и получил Approve. Этот прогон целится в
классы дефектов, невидимые постадийным чекерам: радиус изменения общих модулей, дубли и
расхождения между этапами, отменённые решения, оставившие следы, целостность контракта.
Прогоны метрик не повторялись — на этом HEAD только что зелёные: ruff 0, mypy 0 (210 файлов),
`makemigrations --check` без изменений, pytest 875 passed, flutter analyze 0, flutter test
539 passed / 1 skipped.

## Сводка по severity
- 🔴 Critical: 0
- 🟠 Major: 0
- 🟡 Minor: 2
- ⚪ Nit: 0

## Находки

**🟡 Minor — `backend/apps/ingest/mappers.py:443-490` (`_find_by_name`, `_find_player`)**
Проблема: резолв игрока события по (клуб, номер) / по имени делает отдельный SQL-запрос
(`Lineup.objects.filter(...)`) на КАЖДОЕ событие матча — отдельно для главного игрока,
отдельно для ассистента, отдельно для `related_player` замены. Это прямой контраст с
остальными новыми модулями недели (`price_list`, `players`, `ownership`, `availability`),
которые сознательно считают пачкой по всей серии и охраняют это тестами на
`django_assert_max_num_queries` (`test_the_price_list_does_not_cost_a_query_per_row`). Для
ingest это не хот-путь пользователя (фоновая синхронизация), поэтому не блокер, но при
перепарсе сезона (`backfill_season`, сотни матчей по десятку событий) складывается в заметное
число лишних запросов, и асимметрия с остальным кодом недели неочевидна следующему автору.
Фикс: предзагрузить `Lineup` матча один раз в начале `apply_match_details` (как уже делает
`_find_by_name` внутри одного вызова) и резолвить всех игроков события по словарю в памяти;
делать это стоит только если профилирование ingest покажет реальную стоимость — сейчас это
наблюдение, а не измеренная проблема.

**🟡 Minor — `mobile/lib/features/fantasy/widgets/form_sparkline.dart:64`**
`if (played.isEmpty || points.length < 2) return;`
Проблема: в начале серии, когда `players.form_rounds()` на бэкенде вернул всего один
посчитанный тур, список `form` в ответе будет длины 1. Разворот карточки в этом случае рисует
пустой спарклайн (выходит из `paint()` раньше построения хоть одной точки), хотя данные для
одной точки есть и на витрине рядом уже показано числовое среднее по этому же значению. Не
баг контракта — сервер отдаёт список честно, — но раннесезонный UX расходится с описанным в
докстроке назначением компонента («форма по последним турам»): пользователь в первую неделю
серии видит пустой график там, где мог бы увидеть точку.
Фикс: рисовать одну точку без линии при `points.length == 1 && played.isNotEmpty` (частный
случай `step`, деления на `points.length - 1` не требует, раз линии всё равно нет).

## Дедуп-пасс (отдельный явный пункт финального чеклиста)

- **Кросс-этапное дублирование найдено и уже устранено внутри ветки.** `DISMISSAL_TYPES`
  (красная карточка + вторая жёлтая = удаление) существовало в двух независимых копиях —
  `apps/ingest/aggregation.py` и `scripts/audit_minutes.py`. Этап 3 недели 8 (готовность
  игрока, `fantasy/availability.py`) добавил бы третью копию для дисквалификации — вместо
  этого DISMISSAL_TYPES вынесен единым источником в `MatchEvent.DISMISSAL_TYPES`
  (`backend/apps/matches/models.py:162`), и все три потребителя (`ingest/aggregation.py` дважды,
  `scripts/audit_minutes.py`, новый `fantasy/availability.py:131`) переключены на него.
  Проверено грепом по всему `backend/` — самостоятельных копий списка типов удаления не
  осталось.
- **`apps/fantasy/{players,ownership,availability,price_list}.py`** — четыре модуля,
  написанные разными этапами (2, 4, 3/4, 5 соответственно), не дублируют друг друга и не
  разъезжаются в подходе: единый паттерн «пачкой по всей серии/туру, словарём
  `player_id → значение`», единая сигнатура (`series`/`fantasy_round`, опциональный
  `player_ids`), единое соглашение об отличии «пусто» (нечего сказать) от «ноль» (сыграл и не
  заработал), явные докстроки с перекрёстными ссылками друг на друга (`points_by_player`
  явно отстраивается от одноимённого `teams.round_points`, `price_list._availability`
  ссылается на решения kickoff этапов 4 и 5). Название `points_by_player` намеренно не
  `round_points` — ровно чтобы не столкнуться тёзкой с `teams.round_points`; это видно из
  докстроки как осознанное решение, а не случайное совпадение имён.
- **Размещение бизнес-логики.** Новые модули лежат прямо в `apps/fantasy/*.py`
  (`players.py`, `ownership.py`, `availability.py`, `price_list.py`), а не в
  `apps/fantasy/services/`, как абстрактно описано в `pipeline.config.md` → Code layout.
  Проверено: директории `services/` нет ни у одного приложения репозитория (`find backend/apps
  -maxdepth 2 -type d -name services` — пусто), а в `apps/fantasy/` уже до этой задачи лежало
  девять аналогичных модулей верхнего уровня (`adjustments.py`, `leagues.py`, `teams.py`,
  `transfers.py`, `series.py`, `lineup.py`, `recalculation.py`, `rules.py`, `scoring.py`).
  Новые файлы следуют реальному установленному эталону репозитория, а не устаревшей записи в
  конфиге пайплайна — это не нарушение конвенции, а корректный выбор эталона дедупа.
- **Mobile.** `player_picker_sheet.dart` и `form_sparkline.dart` переиспользуют существующие
  core-виджеты вместо новых параллельных реализаций: `ClubLogo`, `FactRow`, `NoticeCard`,
  `SectionTitle`, `DataAgeBanner`, `ScrollableStatus`, `StatusView`, `LoadFailureView`,
  `Money`, `core/football/points_format.dart`. Собственный код — только там, где переиспекать
  нечего (`FormSparkline` — свой `CustomPainter`, обоснование в докстроке: пакет графиков не
  оправдан сорока строками без осей/легенды/жестов, §11).
- **`ProviderCapabilities`** — новое поле `has_injuries` в frozen dataclass без default.
  Проверено грепом: ровно три места конструирования (`KFF_SCRAPER_CAPABILITIES`,
  `MOCK_CAPABILITIES`, `ALL_CAPABILITIES`), все обновлены согласованно; сторонних
  конструкторов в тестах или скриптах нет (и mypy --strict это в любом случае гарантирует —
  забытый конструктор не собрался бы).
- Расхождений поведения между копиями одного и того же паттерна, заведённых разными этапами,
  не найдено.

## Жёсткие правила §11 ТЗ / CLAUDE.md — проверено точечно

- **Правила начисления очков только в `ScoringRules`.** `fantasy/scoring.py` прочитан
  построчно: ни одного захардкоженного коэффициента, все числа идут через `rules.points_for`;
  единственная числовая константа в файле (`GOALS_CONCEDED_STEP = 2`) — это структура правила
  «раз в два пропущенных», а не очки, и она была в коде до этой задачи.
- **Логика начисления очков покрыта тестами без исключений.** Новая ветка «пропущенное в
  добавленное время ломает сухой матч» закрыта тестом
  `test_goals_conceded_in_stoppage_time_break_the_clean_sheet`
  (`backend/tests/test_fantasy_scoring.py`); новая сущность `PlayerRoundPoints` — файлом
  `test_fantasy_player_points.py` (275 строк) и `test_fantasy_recalculation.py`.
- **Валидация состава — на бэкенде.** `lineup.set_squad` не тронут этой задачей;
  `PickRefusal`/`refuseToPick`, вызываемый из `player_picker_sheet.dart`, — клиентское
  UX-предупреждение поверх серверной проверки, не источник истины (сама модель отказа не
  входит в диф этой задачи, виджет только её использует).
- **OpenAPI — источник правды контракта.** Сверены вручную построчно: новая схема
  `Availability` + `AvailabilityStatusEnum`/`AvailabilityOriginEnum`, расширение `PlayerPrice`
  (`points`, `form`, `form_average`, `ownership`, `availability`, `season_stats`, `price` и
  `position` стали `readOnly`), новое поле `FantasySeries.injuries_supported`, расширенный
  enum `sort` (`-form`/`form`/`-ownership`/`ownership`/`-points`/`points`) — всё совпадает 1:1
  с `mobile/lib/api/models/availability.dart`, `player_price.dart`, `fantasy_series.dart`,
  `sort.dart` (сгенерированы, вручную не тронуты). Расхождений схема↔сериализатор↔Dart не
  найдено.
- **Никакой бизнес-логики во вьюхах DRF и в виджетах Flutter.** `fantasy/views.py` прочитан
  целиком: методы `get`/`post`/`put`/`patch`/`delete` — только разбор параметров, вызов
  сервиса и сериализация; вся сортировка/фильтрация делегирована `price_list.rows` и
  querystring-хелперам. В `player_picker_sheet.dart` и `form_sparkline.dart` решения о том,
  можно ли купить игрока, вычисляются вызывающим кодом (`refuse`), не самим листом; виджет
  только рисует ответ.
- **Ни одной пользовательской строки вне ARB.** Все видимые строки в новых и изменённых
  mobile-файлах идут через `AppL10n`/`l10n.*`; коды перечислений (`AvailabilityStatusEnum`,
  `Origin`/`AvailabilityOriginEnum`) переводятся explicit-`switch` в
  `core/l10n/enum_labels.dart` по образцу уже существующих в файле меток (`MatchStatusLabel`,
  `PlayerPositionLabel` и т.д.), с одинаковым фолбэком `$unknown → l10n.unknownCode`. Новый
  паттерн не отличается от старых и не дублирует их логику.
- **Локализация явными полями `name_kk/name_ru/name_en`.** Этой задачей не тронута; новые
  модели (`PlayerAvailability`, `PlayerRoundPoints`) локализуемых текстовых полей не несут.
- **Секреты и ассеты в репозиторий не попадают.** Диф не добавляет `.env`,
  `google-services.json`, логотипов клубов или фото игроков; `Team.logo_url` — по-прежнему
  ссылка, не файл (см. докстроку `catalog/models.py`, не менялась).
- **Гейты FEATURE-MAP.** Риск 3 («очков в прайс-листе нет — зафиксированное решение W5») и
  риск 4 («у `Player` нет статуса готовности») были осознанно переоткрыты и закрыты новыми
  решениями заказчика в рамках kickoff этапов 3 и 4 — задокументировано в `STAGES.md` строками
  451, 488, 502, 531 («2026-09-16, гейт 2 снят решением заказчика»). Это штатный процесс
  пересмотра гейта, а не расхождение между тем, что записано, и тем, что сделано.

## Что проверено адверсариально — дефектов не найдено

- **`suspended_player_ids` (`fantasy/availability.py:110-161`)** — построен сценарий: два
  игрока одного клуба получают удаления в разных матчах с разным временем. Очередь матчей
  строится один раз с `earliest = min(...)` по всем карточкам, но `_first_match_after`
  пересканирует очередь заново для каждого игрока от его собственного `card_kickoff` —
  результат не смешивается между игроками. Дефекта не нашёл.
- **`PlayerPriceListView._ordering` + `price_list._ordered` (`views.py:194-216`,
  `price_list.py:120-143`)** — проверено, что тай-брейк по `PlayerPrice.pk` в
  `price_list._ordered` делает порядок равных значений детерминированным независимо от
  порядка выборки БД (не полагается на «стабильность» Python-сортировки поверх случайного
  порядка запроса); подтверждено тестом `test_ties_keep_a_stable_order_in_every_sort` на трёх
  игроках с одинаковыми очками и на инвертированном входном списке.
- **Бюджет запросов прайс-листа** — `test_the_price_list_does_not_cost_a_query_per_row`
  реально прогнан на двух конфигурациях (1 строка через фильтр `team`, 22 строки без
  фильтра) с одним и тем же порогом в 11 запросов — заявление докстрок «число запросов не
  зависит от числа строк» подтверждено тестом, а не только словом.
- **Идемпотентность `award_round_points`/`_write_player_points`
  (`fantasy/scoring.py:372-451`)** — построен сценарий повторного вызова пересчёта на тех же
  данных: обе функции удаляют прошлые строки тура перед записью новых, отменённые по VAR
  награды пересчитываются заново, а не сохраняются от прошлого прохода — расхождения при
  повторном запуске не возникает.
- **`ProviderCapabilities.has_injuries` и `injuries_supported()`
  (`fantasy/availability.py:60-66`, `fantasy/serializers.py:98-115`)** — проверено, что при
  переключении источника (`QFL_DATA_PROVIDER`) без `has_injuries` готовность из источника
  (`Origin.SOURCE`) не подмешивается в ответ даже при наличии `source_status` в БД (ветка
  `if source_trusted:` в `availability_for_round`) — старые данные предыдущего источника не
  протекают как «здоровье» после смены провайдера.
- **`pick_by_name` (`ingest/mappers.py:403-440`)** — проверены оба прохода (точное совпадение,
  частичное по подмножеству частей имени) на сценарии с несколькими кандидатами: неоднозначный
  результат (`len(exact) > 1` или `len(partial) > 1`) возвращает `None`, а не «первого
  попавшегося» — ложная привязка ассиста не подтверждена ни разу, функция консервативна по
  построению.
- **Контракт `Availability`/`PlayerPrice`** — сверено, что `readOnly`-поля, добавленные в
  схему (`price`, `position`, `points`, `form`, `form_average`, `ownership`, `availability`,
  `season_stats`), не открывают неожиданной записи: `PlayerPriceSerializer` —
  `serializers.Serializer[PriceRow]` (не `ModelSerializer`), тело запроса эндпоинт вообще не
  принимает (`GET`-only `PlayerPriceListView`).
- **Радиус изменения общих модулей.** Для каждого изменённого (не нового) файла из дифа —
  `matches/models.py`, `providers/{capabilities,dto,kff/parsers}.py`, `ingest/{aggregation,
  alerts}.py`, `fantasy/models.py`, `config/{schema,settings/base}.py` — проверены все
  потребители вне этапов недели (`grep -rn` по `backend/`): сторонних мест конструирования
  `ProviderCapabilities`, независимых копий `DISMISSAL_TYPES` или неучтённых импортов
  удалённых имён не найдено; `mypy --strict` дополнительно гарантирует отсутствие забытых
  вызывающих мест (не молчаливый рантайм-разрыв, а тип-ошибка на сборке).
- **`mobile/pubspec.lock`** — сверено на симлинки/`path:`/`git:`-зависимости: все новые записи
  (`flutter_driver`, `integration_test`, `fuchsia_remote_debug_protocol`, `process`,
  `sync_http`, `webdriver`) — транзитивные зависимости Flutter SDK от добавленного
  `integration_test`, ни одна не резолвится в локальный чекаут.

## Что проверено (объём)

Прочитаны целиком: `backend/apps/fantasy/{players,ownership,availability,price_list,scoring,
serializers,views,models}.py`, `backend/apps/catalog/{models,admin}.py`,
`backend/apps/ingest/mappers.py`. Прочитаны построчно дифы: `matches/models.py`,
`providers/{capabilities,dto,kff/parsers}.py`, `ingest/{aggregation,alerts}.py`,
`config/{schema,settings/base}.py`, `docs/openapi.yaml`. Прочитаны целиком мобильные
`player_picker_sheet.dart`, `form_sparkline.dart`, `core/l10n/enum_labels.dart`,
`core/football/points_format.dart`, сгенерированный `api/models/availability.dart`.
Прочитаны обе новые миграции (`catalog/0005_playeravailability.py`,
`fantasy/..._roundpoints_fantasyseries_form_rounds_and_more.py`) и сверены с моделями.
Прочитаны выборочно построчно тесты: `test_fantasy_scoring.py` (новый тест добавленного
времени), `test_fantasy_price_list.py` (весь файл), `test_fantasy_players_api.py` (тесты
сортировки, бюджета запросов, `injuries_supported`), `scripts/audit_minutes.py`. Прочитан
`checks/stage-7-dod.md` на предмет уже раскрытых заказчику открытых вопросов (403 от
источника, офлайн «Моя команда», два казахских термина на подтверждении) — они не
переоткрываются здесь как новые находки, поскольку уже явно вынесены в DoD/PR как открытые
для заказчика, а не как дефект кода. Метрики (`ruff`, `mypy`, `pytest`, `flutter analyze`,
`flutter test`, `makemigrations --check`) не перезапускались — только что прогнаны на этом
HEAD и зелёные (см. таблицу в `checks/stage-7-dod.md` §5).

## Вердикт

**Approve.**

Ветка исключительно дисциплинирована: докстрока каждого нового модуля фиксирует принятое
решение, отвергнутую альтернативу и причину; единственное найденное за всю задачу
кросс-этапное дублирование (`DISMISSAL_TYPES`) команда обнаружила и устранила сама, ещё до
этого финального ревью; бюджет запросов прайс-листа закреплён тестом на двух конфигурациях, а
не только докстрокой; контракт OpenAPI↔сериализаторы↔Dart синхронен построчно. Обе
Minor-находки — наблюдения на будущее (стоимость ingest при перепарсе сезона, пустой
спарклайн на одной точке в начале серии), не блокируют мерж. Главный оставшийся риск —
не дефект кода, а внешний блокер (403 от источника на `QFL-bot/0.1`), уже явно вынесенный в
DoD-отчёт этапа 7 и `PR.md` как открытый вопрос для заказчика.
