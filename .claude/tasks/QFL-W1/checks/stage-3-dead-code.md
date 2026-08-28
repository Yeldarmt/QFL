# Dead code — QFL-W1, этап 3 (абстракция источника)

База: `git diff 75f3ec7` (tracked) + untracked. Tracked-диф — только `.claude/tasks/QFL-W1/STAGES.md`
(журнал) и `backend/apps/providers/apps.py` (+6 строк, 0 удалений — регистрация `check_data_provider`
в `ready()`). Всё остальное (`providers/base.py`, `capabilities.py`, `checks.py`, `factory.py`,
`mock.py`, `scraper.py`, `ingest/mappers.py`, тесты) — новые untracked-файлы.

**Вывод по методологии до разбора находок:** диф этапа — чистое добавление, ни одна строка кода
предыдущих этапов не удалена и не заменена. Файл, который задача только добавила, осиротеть не
может (SKILL.md). Поэтому раздел «удалить» пуст по построению — ниже разобраны именно те три
вопроса, которые прислал оркестратор, как «под вопросом»/«осознанно оставлено», не как находки
на удаление.

## Итог

**0 удалить / 3 под вопросом**

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | (пусто) | — | диф этапа ничего не удалил и не заменил — orphан образоваться не мог | git diff 75f3ec7 --stat: только STAGES.md и apps.py (+6/-0); весь остальной код — новые untracked-файлы | высокая |

## 1. backend/scripts/probe_source.py — не осиротел

`extract_flight`, `extract_json_after`, `cache_keys`, `extract_next_data` НЕ дублируются и не
заменяются слоем провайдеров: `ScraperProvider` (`backend/apps/providers/scraper.py`) в этом этапе —
чистая заглушка, все шесть методов `DataProvider` поднимают `NotImplementedError("реализуется на
неделе 2")`, RSC-парсинга в нём нет вообще. STAGES.md фиксирует это явно: «`ScraperProvider` в этом
этапе не пишется (неделя 2)» и «извлечение RSC-payload переезжает в `ScraperProvider`» — то есть
миграция логики запланирована на неделю 2, а не выполнена сейчас.
Как проверено: grep `extract_flight|extract_json_after|cache_keys|extract_next_data|probe_source` по
`backend/`, `docs/`, `.claude/` — совпадения только внутри самого `probe_source.py` и в отчётах
этапа 1 (упоминания в pro-review/deps-audit как инструмента аудита, не как источника переиспользуемого
кода). Скрипт сам документирует себя как «не рантайм-код» для повторного аудита.
Статус: осознанно оставлено (см. ниже), полностью совпадает с фиксацией оркестратора — переносить
пока нечего, дублирования нет.

## 2. Экспортируемые символы нового слоя — потребители

| Символ | Потребитель сейчас | Комментарий |
|---|---|---|
| `DataProvider` (ABC) | `MockProvider`, `ScraperProvider`, `factory.py`, тесты (`test_data_provider_cannot_be_instantiated`) | есть |
| `ProviderCapabilities` | `MockProvider.capabilities`, `ScraperProvider.capabilities`, тесты | есть |
| `active_rule_codes` | `inactive_rule_codes` (внутри), тесты (`test_rules_unsupported_by_source_are_inactive`, `test_all_rules_active_...`) | тестовый потребитель есть, продовый — `ScoringRules` на неделе 4 (STAGES.md) |
| `inactive_rule_codes` | тесты | тот же кейс: продовый потребитель не в этой неделе |
| `RULE_REQUIREMENTS` / `RuleCode` | `capabilities.py` (сама карта), тесты | есть |
| `PlayerStatsDTO` | сигнатура `DataProvider.get_player_stats`, `MockProvider.__init__`/`get_player_stats`, `ScraperProvider.get_player_stats` | заготовка под фикстуры этапа 4 и агрегацию `PlayerSeasonStats` недели 2 — не мёртвый код, тип уже часть контракта ABC |
| `MOCK_CAPABILITIES` | `MockProvider.capabilities`, тесты | есть |
| `KFF_SCRAPER_CAPABILITIES` | `ScraperProvider.capabilities`, тесты | есть |
| `sync_squad` | **нет** — ни продового вызова, ни теста | докстринг сам говорит «точка входа для задач ingest недели 2» — заготовка под Celery-таску week 2, не текущего этапа |
| `resolve_event_player` | `apply_match_details` (внутри `mappers.py`), покрыт тестом `test_event_resolves_by_number_when_source_omits_player_id` через публичную `apply_match_details` | есть |
| `ProviderError` (базовый) | **нет** — не импортируется, не перехватывается нигде за пределами `base.py` | базовый класс иерархии, от которого наследуются используемые `NotSupportedByProviderError`; потребитель — код week 2 (`ScraperProvider`/Celery-таски), который будет ловить `except ProviderError` |
| `NotSupportedByProviderError` | `ScraperProvider.get_player_stats` (raise), тест `test_scraper_reports_missing_season_stats_instead_of_empty_list` | есть |
| `ProviderUnavailableError` | **нет** — не поднимается, не импортируется, не тестируется | зарезервирован под реальные HTTP-вызовы `ScraperProvider` недели 2 (сейчас там `NotImplementedError`-заглушки, ошибок сети ещё нет) |

Как проверено: `grep -rn` по `backend/` для каждого символа (см. вывод команд выше в сессии) —
`sync_squad`, `ProviderError`, `ProviderUnavailableError` дали ровно одно совпадение (собственное
определение), остальные — минимум один внешний потребитель (продовый или тестовый).

Под вопросом: `sync_squad`, `ProviderError`, `ProviderUnavailableError` — ноль потребителей на
сегодня. В рамках *этого* тикета (QFL-W1, неделя 1) потребителя не появится: `sync_squad` явно
адресован Celery-таскам ingest недели 2 (`apps/<app>/tasks.py` пока не существует ни для `ingest`,
ни для `providers` — проверено `find ... -name tasks.py`, пусто), `ProviderUnavailableError` —
реальным HTTP-вызовам `ScraperProvider` той же недели 2, `ProviderError` — их общему перехвату.
Это не мёртвый код (не были осиротевшими — добавлены с нуля и являются частью контракта, который
уже частично используется через сиблингов-исключений), но и не «используется сейчас» — держится
на будущее, как и было предупреждено в задаче. Удалять не рекомендую: это объявленная неделей 2
часть контракта `DataProvider`, а не забытый черновик.

## 3. Поля моделей этапа 2, не заполняемые мапером этапа 3

| Поле | DTO даёт? | Мапер заполняет? | Вывод |
|---|---|---|---|
| `Match.protocol_url` | `MatchDTO.protocol_url` есть | да — `upsert_match` пишет `"protocol_url": dto.protocol_url` | **заполняется**, пример из промпта неточен для текущего кода |
| `Player.name_kk` | нет поля в `PlayerDTO` | нет, с явным комментарием в `mappers.py`: «name_kk не заполняем: казахских имён игроков источник не отдаёт, а подмена русской формой сделала бы невидимым то, что ещё требует перевода (решение этапа 2)» | зафиксированное решение, ждёт ручного заполнения (STAGES.md: «Ожидают подтверждения») — не осиротело |
| `Player.name_en` | **нет поля в `PlayerDTO` вообще** | не заполняется, и в отличие от `name_kk` — без комментария в `mappers.py` | аудит (`docs/data-audit.md:107`) фиксирует только кириллическую форму имени игрока у источника, английской формы у источника тоже нет — решение по сути то же, что для `name_kk`, но не задокументировано отдельно. Не дефект этого этапа (поле появилось в этапе 2), но стоит зафиксировать явно рядом с `name_kk`, иначе выглядит как забытое |
| `Team.city_kk`, `Stadium.city_kk` | **нет поля `city_kk` ни в `TeamDTO`, ни в `StadiumDTO`** — только `city` (одна форма) | не заполняется, без комментария | аудит не упоминает казахскую форму города как отдельное поле источника (только `city`/«город»). STAGES.md журнал этапа 2 объясняет только *дублирование* `city`/`city_kk` между Team и Stadium («это разные города разных сущностей»), но не даёт решения по источнику для `_kk`-варианта. Ждёт источника/ручного заполнения, как `name_kk`, но решение нигде явно не зафиксировано |
| `Stadium.address` | нет поля в `StadiumDTO` | не заполняется | не упомянуто в аудите как доступное поле — ждёт источника (SOTA/КФФ, неделя 2+), не осиротело |

Ни одно из этих полей не «осиротело» в смысле скилла (это не удалённый/заменённый код — поля
добавлены этапом 2 и остаются как есть, мапер этапа 3 их не трогал и не удалял). Это открытые
пробелы наполнения, а не dead code; включаю их сюда только потому, что оркестратор явно попросил
свериться. Рекомендация процессу (не в этот отчёт как «удалить»): для `Player.name_en` и
`*.city_kk` стоит либо добавить такой же явный комментарий-решение, как у `Player.name_kk`, либо
завести пункт в STAGES.md «Ожидают подтверждения», чтобы не выглядело забытым к моменту недели 4.

## 4. Ассеты, локали, файлы

Ничего не удалялось и не заменялось (диф — чистое добавление, см. `git diff --stat` выше). Локалей
и ассетов этот этап не касается (backend-only, `logic-only` по `pipeline.config.md`). Нечего
проверять по этому пункту.

## Под вопросом

- `sync_squad` (`backend/apps/ingest/mappers.py:333`) — ноль потребителей сегодня, докстринг явно
  адресует Celery-таскам ingest недели 2; в скоупе этого тикета потребитель не появится.
- `ProviderError` (`backend/apps/providers/base.py:21`) — ноль потребителей (не импортируется, не
  перехватывается); базовый класс для будущего `except ProviderError` в коде недели 2.
- `ProviderUnavailableError` (`backend/apps/providers/base.py:33`) — ноль потребителей; ждёт
  реальных HTTP-вызовов `ScraperProvider` недели 2 (сейчас там только `NotImplementedError`-заглушки).
- `Player.name_en`, `Team.city_kk`, `Stadium.city_kk` — не заполняются мапером и не имеют явного
  решения-комментария (в отличие от `Player.name_kk`); не дефект этого этапа, но не зафиксировано.

## Осознанно оставлено

- `backend/scripts/probe_source.py` целиком (`extract_flight`, `extract_json_after`, `cache_keys`,
  `extract_next_data`, `fetch`, `assert_allowed` и т.д.) — зафиксированное решение этапа 1
  («не рантайм-код», инструмент повторного аудита), не дублируется слоем провайдеров: RSC-парсинг
  в `ScraperProvider` появится только на неделе 2, сейчас там заглушки без парсинга.
- `PlayerStatsDTO`, `MOCK_CAPABILITIES` — заготовки под фикстуры этапа 4 и агрегацию
  `PlayerSeasonStats` недели 2, уже часть контракта `DataProvider`/`MockProvider` (используются
  в сигнатурах и атрибутах), не мёртвый код.
- `MockProvider` целиком — по kickoff-решению этапа 3 намеренная заготовка без реальных фикстур
  (фикстуры — этап 4), нужна как проверяемый ответ фабрики уже сейчас (тест
  `test_factory_returns_mock_provider`).
- `ScraperProvider` целиком — по kickoff-решению этапа 3 намеренно не реализуется в этом этапе
  (неделя 2 по ТЗ §10), сейчас несёт только `ProviderCapabilities` по вердикту аудита и заглушки
  методов.
- `active_rule_codes`/`inactive_rule_codes` без продового вызывающего кода сейчас — по kickoff-
  решению этапа 3 реализованы как чистая функция уже здесь, продовый потребитель (`ScoringRules`)
  приходит неделей 4; тестовое покрытие есть.
