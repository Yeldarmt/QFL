# QFL-W2 — финальный pro-review (whole-branch)

Режим: whole-branch. База: `git diff 718d133cac0e9ffde0975d745b0f94e0362aec13...HEAD` (87 файлов,
+8674/-266). Постадийные ревью (`checks/stage-{1..5}-pro-review.md`) уже приняты и закрыты —
здесь только то, что видно исключительно в сумме этапов: абстракции, спроектированные в одном
этапе и не соблюдённые в другом, дублирующиеся константы, протёкшие через слои детали источника.

Прочитано целиком: `apps/providers/{base,dto,capabilities,factory,mock}.py`,
`apps/providers/kff/{client,rsc,parsers,provider}.py`, `apps/ingest/{mappers,tasks,aggregation,alerts}.py`,
`apps/{catalog,matches,standings}/{models,serializers,views}.py`, `apps/matches/services.py`,
`apps/models_base.py`, `config/{api_urls,api_views,pagination}.py`, `apps/ingest/management/commands/*`,
`apps/standings/management/commands/setup_standing_zones.py`, миграции данных (`standings/0004`),
`Makefile`, `.env.example`, `pyproject.toml`, `config/settings/base.py`, срез `docs/openapi.yaml`
по изменённым сериализаторам, ключевые тестовые файлы (`test_kff_provider.py`, `test_ingest_tasks.py`,
`test_api_reference.py`). STAGES.md/STAGES-ARCHIVE.md — для контекста решений по этапам.

## Находки

🟠 Major — `apps/providers/kff/provider.py:47,88` (+ `apps/providers/mock.py:57,69`) — `ScraperProvider.get_matches`/`get_standings` молча игнорируют параметр `tournament` контракта `DataProvider`
  Проблема: интерфейс `DataProvider.get_matches(tournament, season, round)` и `get_standings(tournament, season)` спроектирован в расчёте на несколько турниров (в модели уже есть `Tournament.Kind.CUP`, сериализуется в `/config/`). `MockProvider.get_matches` честно фильтрует по `tournament`, а вот боевой `ScraperProvider.get_matches`/`get_standings` параметр `tournament` не используют вообще — `parsers.matches_from_center` жёстко проставляет `tournament_slug=parsers.TOURNAMENT_SLUG` ("premier-league"), `get_standings` всегда читает `/ru/premier-league`. Сценарий: как только в код попадёт второй турнир (кубок КПЛ) и кто-то вызовет `provider.get_matches("cup", 2026)` (или это сделает будущий `sync_matches` с параметром), метод молча вернёт матчи Премьер-лиги, промаркированные как `tournament_slug="premier-league"` — данные кубка окажутся не загружены, а данные лиги задвоятся/перезапишутся под чужим ключом без единого предупреждения. Ни один тест (`test_kff_provider.py`) не вызывает эти методы с отличным от `"premier-league"` значением — расхождение не поймано.
  Фикс: в `ScraperProvider.get_matches`/`get_standings` явно проверить `tournament == TOURNAMENT_SLUG` и поднять `NotSupportedByProviderError`/`ProviderError` на несовпадении (как уже сделано для неизвестного `season_id` в `_season_id`) — падать громко, а не тихо возвращать чужие данные, в духе §11 этого же файла.

🟠 Major — `apps/ingest/tasks.py:39,86` и `apps/ingest/management/commands/backfill_season.py:18,49` — классификация ошибок ingest завязана на конкретный класс исключения провайдера kff, а не на общий тип абстракции
  Проблема: `apps/ingest/tasks.py` импортирует `RscFormatError` прямо из `apps.providers.kff.rsc` и в `_alert_for` делает `isinstance(exc, RscFormatError)`, чтобы отличить «структура источника изменилась» от прочих ошибок. Это тот же класс проблемы, который в этапе 2 уже чинили для `get_teams`/`get_match_ids` («иначе ingest пришлось бы типизировать на конкретный провайдер») — но для классификации ошибок decision этого не применили. `apps/providers/base.py` не содержит общего `ProviderFormatError`; `RscFormatError` — понятие, специфичное для RSC-парсинга kff. Когда появится `SotaProvider` (официальный JSON API) со своей ошибкой формата (например, `SotaSchemaError`), `_alert_for` не распознает её как `STRUCTURE_CHANGED` и отправит общий `INGEST_FAILED` — ровно то нарушение §11 («алерт... при изменении структуры»), от которого весь механизм алертов защищает. Тест `test_ingest_tasks.py:32,248` закрепляет эту связку, подавая `RscFormatError` в generic `CountingProvider` — сам тест обнажает утечку: провайдер-заглушка, не имеющая отношения к kff, вынуждена бросать kff-специфичный класс, чтобы проверить общую ingest-логику. Тем же путём `backfill_season.py` ловит `PageNotFoundError` из `apps.providers.kff.client` поверх `get_provider()` — тоже жёстко привязан к конкретной реализации.
  Фикс: завести в `apps/providers/base.py` общий `ProviderFormatError(ProviderError)`, унаследовать от него `RscFormatError` (и будущие ошибки формата других провайдеров), убрать импорт `apps.providers.kff.rsc` из `apps/ingest/tasks.py`, классифицировать по `ProviderFormatError`. Для `backfill_season.py` — либо завести аналогичный общий `PageNotFoundError`/`NotFoundError` в `base.py`, либо явно задокументировать, что команда работает только с провайдерами, поддерживающими постраничный бэкфилл по id (она и так завязана на необязательный `get_match_ids()`).

🟡 Minor — `apps/ingest/tasks.py:44` и `apps/providers/kff/parsers.py:27` — `TOURNAMENT_SLUG = "premier-league"` продублирован как независимая константа в generic-слое ingest и в kff-специфичном парсере
  Проблема: два разных модуля из разных приложений держат один и тот же литерал независимо друг от друга. Сегодня совпадение случайное (никто не менял значение), но это ровно тот класс дрейфа, который уже один раз стоил недели 1 неверного вердикта аудита (задвоенная карта типов событий). Если тур/турнир переименуют в источнике или добавят второй слаг, поправить нужно будет в двух не связанных импортом местах, и рассинхрон не будет виден на компиляции.
  Фикс: константа турнира должна иметь одного владельца — либо `apps/ingest/tasks.py` передаёт свой `TOURNAMENT_SLUG` в `provider.get_matches(...)` и `parsers.py` перестаёт держать собственную копию (используя её только как дефолт до тех пор, пока Major-находка выше не заставит провайдер уважать параметр), либо явный `from apps.ingest.tasks import TOURNAMENT_SLUG` в `parsers.py` (менее желательно — обратная зависимость ingest → provider).

## Что не выявило проблем (адверсарно перепроверено)

- `apps/models_base.py::localized_name` и все места её использования (`LocalizedNameModel.name`, `StandingZone.name`, `PlayerSerializer.get_name`) — единый фолбэк-порядок `kk → запрошенный язык → ru`, согласован между `apps/catalog`, `apps/standings`, `apps/matches` сериализаторами; ни одной подмены `name_kk` на русский текст не найдено.
- Бизнес-логика вынесена из вьюх во всех трёх справочных приложениях (`catalog`, `matches`, `standings`) — вьюхи делают только фильтрацию/сериализацию, календарная логика (`current_season`/`current_round`/`rounds_summary`) единственным источником живёт в `apps/matches/services.py`, и `StandingViewSet`/`ConfigView`/`MatchViewSet.rounds` берут её оттуда одинаково (проверено построчно, дублирования, которое чинили в этапе 4, не вернулось).
- Граница `apps/ingest/mappers.py` (DTO → модели) не пробита специфике источника: `upsert_*`/`apply_match_details`/`resolve_event_player` работают только через `apps/providers/dto.py` (`dataclass`, не Django-модели) — единственные найденные протечки source-specific типов ушли выше по стеку, в `apps/ingest/tasks.py` и `backfill_season.py` (см. Major выше), а не через саму границу мапперов.
- `ScoringRules`/коэффициенты начисления нигде не хардкожены — `apps/providers/capabilities.py` содержит только связь «правило требует таких-то данных источника», ни одного числа-коэффициента.
- `docs/openapi.yaml` в выборочной сверке (`ConfigView`, `PlayerSerializer`, `TeamSerializer`, `MatchEventSerializer`) соответствует текущим сериализаторам — расхождений не найдено.
- `CreatedAtCursorPagination` — не мёртвый код, подключён как `DEFAULT_PAGINATION_CLASS` в `config/settings/base.py`.
- Секреты (`TELEGRAM_ALERT_BOT_TOKEN/CHAT_ID`) — только через `.env`, в `.env.example` пустые плейсхолдеры, в коде не захардкожены.
- Кросс-стейдж дедуп upsert-паттерна (закрыт в этапе 3 через `_lookup`/`_apply_updates` в `mappers.py`) не разъехался — все шесть `upsert_*`/`_upsert_lineup_slot` используют общие хелперы.

## Вердикт

**Approve with comments.** 2 major (утечка специфики провайдера через границу генерик-слоя ingest — по ошибкам и по игнорируемому параметру турнира), 1 minor (дублирующая константа турнира). Оба major сегодня не проявляются как видимый баг (единственный турнир, единственный провайдер в проде), но оба — ровно те скрытые расхождения абстракций, которые перестают быть безопасными в момент появления `SotaProvider` или кубка КПЛ, то есть на следующих неделях плана. Рекомендую закрыть до мержа или явно зафиксировать как технический долг с датой ревизита (`SotaProvider` — уже отмечен в STAGES.md как открытый вопрос §5.3, эта находка расширяет его).

Проверено: полная диаграмма DataProvider/DTO/mappers/tasks поверх изменений всех 5 этапов,
локализация по всем трём справочным приложениям, отсутствие бизнес-логики во вьюхах, отсутствие
хардкода правил начисления, соответствие `docs/openapi.yaml` изменённым сериализаторам, отсутствие
утечки секретов. Не перезапускал `pytest`/`ruff`/`mypy` — числа из `pipeline.config.md`
(186 тестов, ruff/mypy 0) взяты из STAGES.md этапа 5 и не переверифицированы живым прогоном
(инструкция запрещать не запрещала, но не требовала повторно — контейнер не поднимался в рамках
этого ревью).
