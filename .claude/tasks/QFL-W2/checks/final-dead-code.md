# Dead code — QFL-W2, финальная проверка (вся ветка)

База сравнения: `git diff 718d133..HEAD` (`feature/QFL-W2-reference-api` от merge-base с `main`),
87 файлов, +8674/-266, 9 коммитов (`566ba7a`…`792e8a2`).

## Итог: 0 удалить / 0 под вопросом

Постадийные прогоны (`checks/stage-{1,2,3,4}-dead-code.md`) уже дали 0 находок «удалить»
каждый — перепроверил их выводы построчно (не поверил на слово): все перечисленные там
символы/файлы всё ещё имеют потребителя на HEAD. Дополнительно закрыл единственный пробел —
этап 5 (сверка с источником, DoD недели) не проходил отдельный dead-code чекер, добавил его
здесь: новый `backend/scripts/verify_round.py` (300 строк) внутренне цельный, все импорты и
функции используются в `main()`, изменения в `mappers.py`/`dto.py`/`parsers.py` этого этапа не
оставили осиротевших веток (см. проверку `stadium_external_id` ниже — самый похожий на
осиротевший код кусок, но он живой).

Инструментальная проверка всей ветки:
`docker compose exec -T web ruff check --select F401,F811,F841,ERA .` → **0 ошибок** (полный
репозиторий, не только диф) — ни одного неиспользуемого импорта, переменной, недостижимого
кода или закомментированного кода нет нигде в `backend/`.
`--select ARG001` дал 74 срабатывания, все — pytest-фикстуры, запрошенные параметром ради
побочного эффекта (`db`, `seeded`, `alerts`, `match`, `tournament`, `home_team`, …) — идиома
pytest, не мёртвый код; один непрошедший диф хит (`apps/providers/checks.py:17`,
`app_configs`/`kwargs` — сигнатура Django `register()`-чека) предсуществующий с W1, вне дифа.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | нет находок для «удалить» | — | — | — | — |

## Под вопросом

Нет пунктов, не подтверждённых за разумное время. Единственный кандидат из этапа 1
(`client: httpx.Client \| None` в `KffClient.__init__`, `backend/apps/providers/kff/client.py:86`,
не вызывается с аргументом нигде в репозитории) остаётся тем же самым «под вопросом», что и
в `stage-1-dead-code.md` — по HEAD ветки ничего не изменилось (`grep -rn "client="` всё ещё
даёт только `sleep=` в тестах). Не поднимаю до «удалить»: стандартный DI-параметр по образцу
уже принятого `sleep` того же конструктора, решение по нему — за автором, не за чекером.

## Точечная перепроверка мест, похожих на новых сирот (диф этапа 5)

1. **`MatchDTO.stadium_external_id` vs новый `MatchDTO.stadium`**
   (`backend/apps/providers/dto.py:75/76`, `backend/apps/ingest/mappers.py:165-173`).
   Этап 5 добавил `dto.stadium: StadiumDTO | None` и в `upsert_match` — ветку
   `if dto.stadium is not None: upsert_stadium(...) elif dto.stadium_external_id: _lookup(...)`.
   Подозрение: раз `parsers.py` теперь всегда заполняет оба поля из одного и того же условия
   (`stadium.get("id")` — `backend/apps/providers/kff/parsers.py:176,220`), `elif`-ветка для
   `ScraperProvider` недостижима.
   Проверка: `grep -rn "stadium_external_id" backend --include="*.py"` вне тестов → помимо
   `dto.py`/`mappers.py`/`parsers.py` есть `apps/providers/fixtures/loader.py:74-75` и
   `scripts/build_mock_fixtures.py:120-125`. Фикстура `season_2026.json` (генерируется
   `build_mock_fixtures.py`) кладёт в JSON матча только `"stadium_external_id"`, БЕЗ ключа
   `"stadium"` — конструктор `MatchDTO(**item)` в `loader.py:40` оставляет `dto.stadium` на
   дефолте `None`. Значит для `MockProvider` (дефолтный провайдер разработки/тестов,
   `QFL_DATA_PROVIDER=mock`) `elif`-ветка реально проходится. Не осиротела: у неё второй
   живой потребитель, отличный от `ScraperProvider`.
2. **`LineupSlotDTO.first_name/last_name/country_code/country_name`** (новые поля DTO,
   `dto.py:106-109`) — читаются в `mappers.py::_upsert_lineup_slot` только в ветке
   «игрок не найден в справочнике» (`upsert_player(PlayerDTO(...))`). Не мёртвые: ветка
   реально исполняется — сверка тура 22 (`docs/ingest-verification.md`) описывает именно
   этот кейс на матчах 1059/1060 (игрок ушёл из клуба). Заполняются в
   `parsers.py::lineup_slots:241-256`; читаются также в `verify_round.py:225-253`
   независимой копией для сверки. Оба потребителя — рабочий код.
3. **`SourceFormatError` в `verify_round.py`** — не дублирует `RscFormatError` из
   `apps/providers/kff/rsc.py` бесцельно: докстрока модуля прямо объясняет, что скрипт
   намеренно не использует рантайм-код разбора («иначе проверялся бы парсер сам собой»).
   Имеет собственный потребитель (`grab()`) и историю в журнале (см. `STAGES.md`, minor
   fix-loop этапа 5, п.3). Не в скоупе dead-code (осознанный дубль, не сирота).
4. **`verify_round.py` без цели в `Makefile`** — как и `scripts/probe_source.py` и
   `scripts/audit_event_types.py` (оба тоже без `make`-целей), запускается вручную
   (`python -m scripts.verify_round --round 22`, докстрока модуля). Согласовано с
   уже принятым паттерном W1/W2 для разовых dev/verification-инструментов — не
   потерявшая смысл цель, цели никогда не было.

## Осознанно оставлено (сводка по всей ветке, из постадийных отчётов + перепроверено)

- **`KffClient.__init__(client: httpx.Client | None = None)`** — не вызывается с аргументом
  нигде в репозитории; оставлено как «под вопросом» (см. выше), не как мёртвый код.
- **`ScraperProvider` необязательные методы контракта** (`get_teams`, `get_match_ids`,
  `get_live_match_details` в `DataProvider`) — используются `apps/ingest/tasks.py` и
  реализованы обоими провайдерами; не сироты.
- **`MockProvider` и `apps/providers/fixtures/*`** — дефолтный провайдер разработки/тестов
  (`QFL_DATA_PROVIDER=mock`), используется `seed_mock`, тестами API, `build_mock_fixtures.py`;
  реальный `ScraperProvider` его не вытесняет, переключение — через `QFL_DATA_PROVIDER`.
- **`Device` (`apps/devices/models.py`)** — пуст, ни одного writer'а. Задел недели 7
  (пуш-уведомления), существует с W1, этой веткой не тронут — вне скоупа.
- **`MatchEvent.voided_reason`** — без писателя и на конец W2. Задел под обработку VAR-отмен
  (неделя 4 по `STAGES.md`), пре-существующий (W1), эта ветка его не трогала.
- **`Stadium.city_kk`, `Player.name_kk`/`name_en`** — источник их не отдаёт, поля ждут ручного
  заполнения через админку (осознанное решение мэппера, задокументировано комментарием в
  `mappers.py`) — не автоматизируемый источник, не мёртвый код.
- **`PlayerSeasonStats`** — наполняется `apps/ingest/aggregation.py` и отдаётся
  `PlayerViewSet.retrieve`; опережает неделю 4 (цены игроков/движок очков) по решению
  `STAGES.md`, но живёт end-to-end уже сейчас — задел, не сирота.
- **`stadium_external_id` рядом с новым `stadium`** — см. п.1 выше: два разных потребителя
  (`ScraperProvider` идёт через `dto.stadium`, `MockProvider`/fixtures — через
  `stadium_external_id` + `_lookup`), обе ветки `upsert_match` живые.
- **Дублирование карт типов событий/парсинга между `apps/providers/kff/{parsers,rsc}.py`,
  `scripts/{build_mock_fixtures,audit_event_types,verify_round}.py`** — три независимые копии
  существуют по дизайну (dev-фикстуры, разовый аудит по всему сайту без привязки к сезону,
  независимая от рантайма сверка DoD) — задокументировано в самих файлах и в
  `stage-2-dead-code.md` п. «под вопросом»; не новое осиротение этой финальной проверки.

## Что смотрел

- Все 4 постадийных отчёта (`checks/stage-{1,2,3,4}-dead-code.md`) — перечитаны целиком,
  каждый пункт «осознанно оставлено»/«под вопросом» перепроверен на HEAD, а не принят на веру.
- Полный `git diff 718d133..HEAD --stat` (87 файлов) — сверен со списком в постадийных отчётах;
  единственная непокрытая dead-code-чекером зона — диф этапа 5 (`886c7fa..792e8a2`):
  `mappers.py`, `dto.py`, `parsers.py`, `verify_round.py` (новый), `test_ingest_mappers.py`.
- `docker compose exec -T web ruff check --select F401,F811,F841,ARG,ERA .` — по всему
  `backend/`, не только по дифу.
- `grep -rn` по `backend/` и `docs/`: `stadium_external_id`, `SourceFormatError`,
  `scripts/_rsc`, `apps.providers.scraper`, `ScraperProvider()`.
- `Makefile` (`grep -n` по целям) — сверка, что `verify_round.py`/`probe_source.py`/
  `audit_event_types.py` одинаково без `make`-цели (паттерн, не пробел).
- `backend/requirements/{base,dev}.txt` — diff всей ветки: `httpx` вернулся в `base.txt`
  с комментарием-обоснованием удалённым (сам комментарий из `dev.txt` исчез вместе со
  строкой — не осиротевший комментарий, а часть перемещённой зависимости).
- `.env.example`, `pyproject.toml`, `capabilities.py`, `base.py` (провайдеров) — diff всей
  ветки построчно, все новые записи имеют потребителя (см. таблицу выше).
