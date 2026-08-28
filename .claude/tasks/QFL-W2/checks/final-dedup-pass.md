# dedup-pass — QFL-W2, весь диф задачи

База: `git diff 718d133cac0e9ffde0975d745b0f94e0362aec13` (87 файлов, +8674/−266).
Прочитано полностью: все новые и изменённые модули `backend/apps/**`, `backend/config/**`,
`backend/scripts/**`, все `backend/tests/*.py`, `docs/data-audit.md`,
`docs/ingest-verification.md`, `.claude/memory/series-scope.md`, `Makefile`,
`settings/base.py`. Живой источник не трогался ни одной командой; рабочее дерево я не менял.

Оговорка про базу: во время проверки в рабочее дерево прилетели правки параллельного
фикс-лупа (`providers/base.py`, `kff/{client,parsers,provider,rsc}.py`, `ingest/tasks.py`,
`backfill_season.py`, `mock.py`, два теста, CI-workflow). Все находки ниже перепроверены на
дереве **после** этих правок; единственная задетая — п. 6, там стоит явное уточнение.

## Summary

🟠 major: 3 · 🟡 minor: 7 · ⚪ nit: 5

Три major — это ровно тот класс, который постадийное ревью увидеть не могло: остаток
исправленного на этапе 4 дубля «текущий сезон» (этап 4 ↔ этап 4), определение live-матча,
разъехавшееся между этапом 2 (модель), этапом 4 (вьюха) и этапом 3 (задача ingest), и две
копии разбора матча в парсере, из которых этап 5 дополнил только одну.

## Findings

### 🟠 major

**1. Разбор параметра `?season=` — две копии плюс третий вариант, и схема расходится с кодом.**

`backend/apps/matches/views.py:73-74` → `backend/apps/standings/views.py:17-20`

```python
requested = request.query_params.get("season")
season = int(requested) if requested else services.current_season()
```

Строка побайтово одна и та же в двух приложениях. Это прямой остаток бага, который этап 4
уже чинил: `current_season()` вынесли в `apps/matches/services.py`, а *правило разбора
параметра вокруг него* размножилось заново.

Третий вариант — там же, в списке матчей: `apps/matches/views.py:47-48` кладёт сырую строку
прямо в `filter(season=season)` и **не подставляет текущий сезон по умолчанию**. При этом
`apps/matches/views.py:27` объявляет в OpenAPI `OpenApiParameter("season", int,
description="Сезон, по умолчанию текущий")` — то есть сгенерированный контракт (а по
CLAUDE.md он источник правды для Dart-клиента) обещает поведение, которого в коде нет:
`/api/v1/matches/` без параметра вернёт все сезоны, а не текущий. Клиент, написанный по
схеме, на границе сезона покажет прошлогодние матчи в списке — и правильный сезон в
`/standings/` и `/config/`. Это тот же сценарий рассинхрона, из-за которого логику и
выносили в сервис.

Побочно: `int("abc")` в обеих копиях и `filter(season="abc")` в третьей дают 500 вместо 400.

Что сделать: одна функция в `apps/matches/services.py` (место уже назначено этапом 4) —

```python
def resolve_season(raw: str | None) -> int | None:
    """Сезон из query-параметра: пусто или мусор → текущий по календарю матчей."""
```

и вызывать её во всех трёх местах, включая `MatchViewSet.get_queryset`, либо убрать из
описания параметра «по умолчанию текущий». Тест на дефолт у списка матчей есть только для
таблицы (`tests/test_api_reference.py:284`) — для `/matches/` его нет, поэтому расхождение
и не всплыло.

**2. «Идущий матч» определён в трёх местах тремя разными выражениями.**

`backend/apps/matches/models.py:88-90` → `backend/apps/matches/views.py:62-66` →
`backend/apps/ingest/tasks.py:270-275`

```python
# models.py (этап 2)
self.status in {self.Status.LIVE, self.Status.HALFTIME}
# views.py (этап 4)
Match.objects.filter(status__in=(Match.Status.LIVE, Match.Status.HALFTIME))
# tasks.py (этап 3), строка 273
Match.objects.filter(Q(status=Match.Status.LIVE) | Q(status=Match.Status.HALFTIME))
```

Один предикат, три записи, в трёх приложениях, написанные на трёх разных этапах. Пока
множество статусов совпадает, но `Match.Status` уже содержит шесть значений, а
`parsers.match_status` отдаёт `live`/`halftime` по флагу `is_live` и строке `live_phase`
(`apps/providers/kff/parsers.py:88-90`), где перечислены три варианта фазы перерыва. Стоит
источнику завести отдельную фазу (дополнительное время, пауза по погоде) — правится
`is_live` у модели, API отдаёт `is_live: true`, а `sync_live_matches` такой матч не заберёт
и счёт замёрзнет. Молча, потому что тест `test_sync_live_matches_does_not_touch_source_without_live`
проверяет обратную ситуацию.

Что сделать: `Match.LIVE_STATUSES = (Status.LIVE, Status.HALFTIME)` рядом с `Status` в
`apps/matches/models.py`, `is_live` считать по нему, а выборку поднять в
`apps/matches/services.py` (`live_matches()` — там же, где уже живёт календарь) и
использовать и во вьюхе, и в задаче. Заодно уйдёт вторая копия `select_related`/`order_by`
в `views.py:62-66`, дублирующая `get_queryset` того же класса.

**3. `match_from_center` и `match_from_detail` — 18 одинаковых маппингов, и они уже разошлись.**

`backend/apps/providers/kff/parsers.py:160-180` → `backend/apps/providers/kff/parsers.py:201-228`

Обе функции читают payload с одинаковыми ключами (`id`, `tour`, `stage_name`, `home_team.id`,
`away_team.id`, `date`, `time`, `*_score`, `stadium`, `visitors`) и обе зовут `match_status`
и `kickoff_at`. Отличие только в том, что версия для деталей достаёт дополнительно `minute`,
`half`, `live_phase`, `referee`, `protocol_url`, `ticket_url`, `is_free_entry` — все через
`_text`/`_int`, то есть на скудном payload они дают ровно те же дефолты, что и сейчас в
центре.

Дрейф не гипотетический: `ticket_url` и `is_free_entry` добавлены на этапе 5 (миграция
`0003_match_is_free_entry_match_ticket_url`) **только в `match_from_detail`**. Если источник
отдаёт эти поля и в списке матчей, `sync_matches` их сейчас не забирает, и заполнятся они
лишь для матчей около kickoff и для бэкфилла. Проверить это без запроса к живому сайту
нельзя (в `.probe-cache` доступа нет, фикстуры синтетические), поэтому формулирую честно:
подтверждён факт односторонней правки, не подтверждён факт потери данных.

Что сделать: одна `match_from_payload(payload, season)` с полным набором полей; обе точки
входа (`matches_from_center`, `match_details_from`) зовут её. `_apply_updates` в маппере уже
защищает от затирания известного пустотой, так что более богатый DTO из списка безопасен.
Если решение «в центре читаем только подмножество» осознанное — оно должно быть комментарием
в коде, потому что сейчас различие читается как забытая правка.

### 🟡 minor

**4. Резолв игрока события — две функции с одним алгоритмом.**

`backend/apps/ingest/mappers.py:267-284` (`resolve_event_player`) →
`backend/apps/ingest/mappers.py:287-301` (`_resolve_optional_player`)

Обе делают одно и то же в одном порядке: `_lookup` по `external_id`, если не нашли —
`Lineup.objects.filter(match, team, jersey_number)` `.select_related("player").first()`.
Разница ровно в хвосте: первая поднимает `UnresolvedEventPlayerError`, вторая возвращает
`None`. Это тот самый резолв, который по `docs/data-audit.md` §5 закрывает 22 % событий без
`player_id`; расхождение двух копий (например, если в одной добавить фолбэк по имени, как
предполагает аудит для ассистентов) даст разные очки главному игроку события и ассистенту.

Что сделать: приватная `_find_player(match, team, external_id, number, source) -> Player | None`,
а `resolve_event_player` — тонкая обёртка, которая на `None` поднимает исключение с текущим
подробным сообщением.

**5. Карта «язык → поле названия» продублирована.**

`backend/apps/catalog/views.py:17-22` (`NAME_FIELDS` + `_name_field()`) →
`backend/apps/models_base.py:8-15` (`localized_name`, `by_language`)

Этап 4 правильно вынес `localized_name` в `models_base` (было продублировано в модели и в
`StandingZone`), но тут же завёл рядом второй словарь тех же трёх языков — для сортировки.
Два места должны согласованно знать и список языков, и фолбэк на `name_ru`; появится
четвёртый язык или сменится фолбэк — сортировка и отображение разъедутся, и список на
казахском окажется отсортированным по русскому полю (это ровно тот баг, от которого
`_name_field` и защищает).

Что сделать: перенести карту в `apps/models_base.py` рядом с `localized_name`
(`LOCALIZED_NAME_FIELDS` + `localized_name_field()`), в `catalog/views.py` только импорт.
Заодно видно расхождение по существу: `localized_name` подставляет `name_ru`, когда
локализованное значение пустое, а сортировка по `name_kk` пустые строки поднимет наверх —
стоит решить это в одном месте.

**6. Слаг турнира и номер сезона живут в нескольких копиях.**

> **Уточнение по ходу проверки:** пока я читал диф, параллельный фикс-луп ввёл
> `PREMIER_LEAGUE_SLUG` в `backend/apps/providers/base.py` и перевёл на него
> `kff/parsers.py:28` и `ingest/tasks.py:47` — рантайм-половина этой находки уже закрыта.
> Ниже оставляю механизм отказа (он объясняет, зачем константа нужна именно в контракте) и
> то, что осталось не закрыто.

Было: `parsers.py` и `tasks.py` объявляли `TOURNAMENT_SLUG = "premier-league"` независимо.
Механизм отказа неприятный: `upsert_match` берёт турнир из `dto.tournament_slug` (копия
парсера), а `upsert_standings` — из аргумента задачи (копия `tasks.py`). Разъедутся копии —
матчи лягут в один турнир, таблица в другой, и ни одна проверка не сработает: обе строки
валидны по отдельности.

Осталось не закрыто: `backend/scripts/build_mock_fixtures.py:27` и дефолт аргумента
`backend/apps/standings/management/commands/setup_standing_zones.py:49` — обе точки могут
импортировать `PREMIER_LEAGUE_SLUG` (скрипт уже импортирует `apps.providers.kff.parsers`).

Рядом то же с сезоном: `tasks.py` `SEASON = 2026`, `SEASON_IDS = {2026: 200}`
(`kff/provider.py:28`), `SEASON_ID = 200` (`scripts/audit_event_types.py:25` — при том что
скрипт уже импортирует рантайм `flight`/`json_after`/`PageNotFoundError`, независимость тут
не декларируется), плюс дефолты `--season 2026` в трёх командах и скриптах.

Что сделать: остаток слага — импортом `PREMIER_LEAGUE_SLUG` в скрипт фикстур и в дефолт
команды зон; `SEASON` в задачах — в настройки (`QFL_INGEST_SEASON`) рядом с
`QFL_DATA_PROVIDER`, откуда его берут и дефолты команд; `audit_event_types.SEASON_ID` — из
`provider.SEASON_IDS`. Плюс тест «слаг из DTO провайдера резолвится в существующий
`Tournament`» — он ловит именно расхождение копий.

**7. Билдеры и фикстуры тестов пересозданы заново вместо `conftest.py`.**

`backend/tests/conftest.py:30-47` (`tournament`, `home_team`, `away_team` — заведён на этой
неделе именно ради дедупа) →
`backend/tests/test_ingest_aggregation.py:22-56` (`match`, `_player`, `_slot` — новый файл этапа 3)
→ `backend/tests/test_matches_models.py:12-45` (`match`, `player` — неделя 1)
→ `backend/tests/test_ingest_tasks.py:111-126` (`team_dto`, `match_dto` — новый файл)
→ `backend/tests/test_ingest_mappers.py:60-84` (`_player_dto`, `_match_dto` — неделя 1)

Фикстура `match` в двух файлах — это один и тот же завершённый матч 1:0 между `home_team` и
`away_team` (различаются тур, kickoff, `attendance`, `external_ids`). `_player` и `player`
строят игрока по одному шаблону («Игрок Номер{N}»/номер/амплуа). `match_dto` в задачах и
`_match_dto` в мапперах — один и тот же `MatchDTO` с одними и теми же магическими
`external_id` 92/51/932, `season=2026`, `tournament_slug="premier-league"`,
плюс ещё две копии того же конструктора в `tests/test_providers.py:112-120,127-135` (неделя 1).

Дубль не опасный, но именно он делает будущие правки моделей многофайловыми: добавление
обязательного поля в `Match` придётся править в двух фикстурах и четырёх билдерах DTO. Файл
`conftest.py` для этого и создан на этой неделе — стоит довести: `match_factory`
(параметризованная фабрика вместо двух почти одинаковых фикстур), `player_factory`,
`lineup_slot_factory` и `dto_factories` (`team_dto`, `match_dto`, `player_dto`) с
дефолтами, которые тест переопределяет только там, где различие — предмет проверки.
Контраргумент «литералы рядом с тестом читаются лучше» здесь слабый: сейчас в четырёх файлах
повторяются одни и те же 92/51/2026, то есть литералы уже не локальны, а просто размножены.

**8. Переносы матчей описаны в документации двумя противоречащими друг другу способами.**

`.claude/memory/series-scope.md:14` → `docs/ingest-verification.md:118` +
`backend/apps/matches/services.py:84-88` + `backend/tests/test_api_reference.py:300`

- `series-scope.md`: «Туры 1–22 сыграны: **168 матчей из 172**, **четыре** перенесены… формально
  относятся к турам **6, 14, 18, 21**».
- `ingest-verification.md`: «В сезоне **пять** матчей перенесены на осень (туры **1**, 6, 14, 18, 21)».
- `services.current_round` (docstring) и тест `test_current_round_survives_rescheduled_match`:
  те же **пять** туров, включая тур 1.

Это не безобидная опечатка: наличие перенесённого матча **в туре 1** — единственное
обоснование выбранного правила «максимум по уже начавшимся турам» (журнал этапа,
`STAGES.md:188`: живая проверка показала текущим тур 1). Читатель `series-scope.md`, где
тура 1 в списке нет, не поймёт, зачем правило вообще менялось, и при рефакторинге вернёт
прежнее «первый тур с несыгранными матчами». Плюс «168 из 172» прямо противоречит
`docs/data-audit.md:11` («все 172 сыгранных матча сезона»).

Что сделать: канонический абзац — один, в `docs/data-audit.md` (там уже живут все выводы по
данным сезона): сколько матчей сыграно, сколько перенесено и в какие туры. `series-scope.md`
и `ingest-verification.md` ссылаются на него, а не пересказывают; docstring
`services.current_round` оставить как есть (он объясняет решение, а не хранит факт) со
ссылкой на раздел аудита.

**9. Доля событий без `player_id`: устаревшая копия факта в самом аудите.**

`docs/data-audit.md:124` («Обратный порядок даст потерю **43 %** событий») ↔
`docs/data-audit.md:110` («пуст в **22 %** случаев на полной выборке сезона») и шесть копий
цифры 22 % в коде: `apps/providers/dto.py:116`, `apps/ingest/tasks.py:7`,
`apps/ingest/mappers.py:7`, `apps/matches/models.py:97,127`, плюс три в тестах.

Строки 118 и 121 честно помечены как выборка из 8 матчей — там 43 % законны. А строка 124 —
безусловный вывод, и он остался на старом числе, которое расширенный аудит этого же этапа
опроверг. Ровно случай «расхождение хуже отсутствия»: документ в одном разделе называет два
разных числа как итог.

Что сделать: строку 124 привести к 22 % (или переформулировать «потерю пятой части
событий»). И вообще держать цифру в одном месте: в коде уместнее ссылка
`docs/data-audit.md §5`, чем шестая копия процента — предыдущая правка 43 → 22 уже потребовала
обхода пяти файлов, и один из них (сам аудит) пропустили.

**10. Состав клуба и список игроков собирают queryset по-разному, и правило `is_active` есть
только в одном.**

`backend/apps/catalog/views.py:37-47` (`TeamViewSet.squad`) →
`backend/apps/catalog/views.py:50-54` (`PlayerViewSet.get_queryset`)

`squad` строит `Player.objects.filter(team=team, is_active=True).select_related("team")
.order_by(...)` — второй queryset игроков в том же файле, мимо `PlayerViewSet`. И правило
расходится: `TeamViewSet` фильтрует `is_active` в списке (строки 33-35), `squad` фильтрует
всегда, а `/api/v1/players/` не фильтрует вообще — то есть общий список игроков отдаёт и тех,
кто уже ушёл из клуба (маппер их создаёт из исторических заявок, `mappers.py:229-251`, так что
такие записи в базе реально есть).

Что сделать: решить правило один раз — «в списках только активные, в detail любые» — и
положить его туда, где его видно обоим: менеджер `Player.objects.active()` в
`apps/catalog/models.py` либо общий миксин вьюх. Сейчас это два ответа на один вопрос в
двадцати строках друг от друга.

### ⚪ nit

**11.** `backend/apps/providers/kff/client.py:96` (`cache_ttl_for`) и `:141` (`_assert_allowed`) — дважды одно выражение
`path.startswith(prefix) or path.startswith(f"/ru{prefix}")` Локальный префикс тут — фактически список поддерживаемых локалей
источника; когда добавится `/kk` (а §3.1 требует казахский), обновить нужно будет оба места,
и промах в `_assert_allowed` — это запрос по закрытому `robots.txt` пути. Один хелпер
`_path_matches(path, prefix)` плюс `LOCALE_PREFIXES = ("", "/ru")`.

**12.** `backend/apps/providers/kff/provider.py:114-126` и `:128-134` (`get_team`, `get_squad`)
— одинаковая шестистрочная форма: одна страница клуба, цикл по `SEASON_IDS.values()`,
`json_after` по ключу-шаблону, `isinstance`-проверка, `RscFormatError`. Просится
`_team_section(external_id, section, expected_type)`.

**13.** `backend/apps/providers/kff/parsers.py:183-188` и `:191-198`
(`matches_from_center`, `teams_from_center`) — дважды вложенный обход
`groups[].games[]`. Генератор `_games(payload)` убирает копию и заодно фиксирует форму
payload в одном месте.

**14.** Бутстрап Django для скриптов написан дважды по-разному:
`backend/scripts/verify_round.py:124-127` (внутри `main`) и
`backend/scripts/probe_source.py:_client()` (внутри функции, с `os.environ.setdefault`).
`scripts/__init__.py` уже существует и объясняет способ запуска — там же уместна
`setup_django()`. К независимости сверки это отношения не имеет: бутстрап не бизнес-логика.

**15.** Обоснования в комментариях, продублированные дословно по смыслу:
«мерим медленные ОТВЕТЫ, а не длительность задачи» — `client.py:58-62`, `base.py:122-127`,
`tasks.py:99-105` (три копии одного абзаца с одним и тем же примером ложного алерта на 38
секунд); «интервал 30 сек, а не 15 из §6.4» — `tasks.py:192-198` и
`setup_ingest_schedule.py:9-11`. Плюс в тестах дважды один и тот же конструктор клиента без
троттлинга: `tests/test_kff_client.py:32-35` и `tests/test_kff_provider.py:31-33` — фикстура
`kff_client` в `conftest.py`. Каноническое место для первого обоснования — контракт
`DataProvider.slow_requests` в `base.py`, остальные два — короткая ссылка.

## Проверено, дублем не является

- **`scripts/verify_round.py` — независимость реальная.** Ни `parsers`, ни `rsc`, ни DTO не
  импортируются; свой `payload_of`, свой `grab`, своя `EXPECTED_EVENT_TYPES`, свой
  `CHUNK_RE`. Из рантайма — только `KffClient` (иначе сверка сама нарушила бы §5.2). Это
  согласованный дубль, в отчёт не пишу, кроме одного наблюдения ниже про бутстрап (п. 14).
- **Миграция `0004_default_standing_zones`** — литеральный снапшот зон против
  `setup_standing_zones.DEFAULT_ZONES`. Расхождение объявлено намеренным в обоих файлах,
  команда и миграция вызываются в разных ситуациях (пустая база / база с турниром). Не дубль.
- **`CreatedAtCursorPagination` / `KickoffCursorPagination`** (`config/pagination.py`) — не
  копипаста: разный `ordering`, и вторая существует именно потому, что матчи листаются по
  календарю. Общий предок (`CursorPagination`) уже есть, свой не нужен.
- **`OnPitch.contains` (`aggregation.py:63`) и `StandingZone.contains` (`standings/models.py:97`)**
  — одинаковое имя, ничего общего: полуоткрытый интервал минут против диапазона позиций.
  Ложная общность, объединять нельзя. (Второй, кстати, нигде не вызывается — это к
  `dead-code`, не ко мне.)
- **`EVENT_TYPES` в `parsers.py` литералами, а не через `MatchEvent.EventType`** — намеренная
  граница: парсеры чистые, без Django. Соответствие проверяется в мапперах
  (`mappers.py:333` (`MatchEvent.EventType.values`)) и тестом `test_events_map_all_source_types`. Единственная карта
  «источник → наш код» в рантайме — одна.
- **`CountingProvider` (`tests/test_ingest_tasks.py:36`) против `MockProvider`** — разные
  задачи: подделка, считающая обращения и ломающаяся по заказу, против провайдера на
  фикстурах. Сведение к общему предку сделало бы хуже обоим (и `MockProvider` — рантайм-код,
  тестовые счётчики ему не нужны).
- **`name = serializers.CharField(read_only=True)` плюс тройка `name_kk/ru/en` в пяти
  сериализаторах трёх приложений** — рассматривал `LocalizedNameSerializerMixin`. Отказался:
  DRF всё равно требует явного `fields`, экономия — одна строка на класс, а лишний уровень
  наследования между `catalog`, `standings` и `matches` дороже. `LogoUrlMixin`
  (`catalog/serializers.py:49`) — правильный случай, там есть логика.
- **Ключи кеша** (`kff:page:*`, `kff:request_slot`, `kff:consecutive_failures`,
  `kff:breaker_open_until`, `kff:slow_requests`, `ingest:*:last_idle_run`,
  `ingest:slow_alert_sent`) — каждый объявлен ровно один раз константой модуля, литералов в
  вызовах нет. Троттлинг `_idle_throttled`/`_mark_idle_run` параметризован ключом, копий нет.
- **Обработка ошибок внешнего запроса** — один диспетчер `_alert_for` (`tasks.py:88-96`), один
  `AlertKind`, один `send_alert`. Второй копии классификации ошибок в задачах нет.
- **Уже устранённые на этой неделе дубли** (проверил, что устранены полностью, а не
  наполовину): `localized_name` вынесен из модели, `EVENT_TYPE_MAP` в
  `build_mock_fixtures.py` теперь импортирует рантайм-карту, `probe_source.fetch` делегирует
  ограничения §5.2 в `KffClient` вместо своей копии, `scripts/_rsc.py` удалён и заменён
  `apps/providers/kff/rsc.py`, `apps/providers/scraper.py` удалён (ни одного оставшегося
  импорта), фикстура турнира сведена в `conftest.py`. Остатков старых копий не нашёл.

## Вердикт

Мержить можно, но три major стоит закрыть в этом же PR — все три дешёвые (одна функция,
одна константа, одна склейка парсера), и все три относятся к сезону/туру/live, то есть к
той части, где расхождение проявляется не ошибкой, а неверными данными на экране. Находка 1
дополнительно расходится с опубликованной OpenAPI-схемой, а схема по CLAUDE.md — источник
правды контракта, так что это ещё и обещание клиенту.

🟡 7 и ⚪ 5 — на усмотрение; из них практическую отдачу дают быстрее всего п. 7 (фабрики в
`conftest.py`, потому что неделя 3 добавит ещё тестов на те же модели) и п. 8-9 (правки в
документации на пять минут, а противоречие в фактах сезона переживёт неделю и будет
прочитано как истина).
