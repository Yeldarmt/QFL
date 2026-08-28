# pro-review — QFL-W1, этап 3 «абстракция источника — DataProvider»

База: `git diff 75f3ec7` + untracked. Файлы: `backend/apps/providers/{dto,base,capabilities,mock,scraper,factory,checks}.py`,
`apps/providers/apps.py` (diff), `backend/apps/ingest/mappers.py`, `backend/tests/test_providers.py`,
`backend/tests/test_ingest_mappers.py`.

Команды перепроверены независимо (не только со слов автора): `ruff check . && ruff format --check .` — чисто;
`mypy .` — `Success: no issues found in 52 source files`; `pytest` — `39 passed`; `manage.py check` — 0 issues;
`makemigrations --check --dry-run` — `No changes detected`. Совпадает с заявленным.

## Критерии приёмки этапа — проверены

- `QFL_DATA_PROVIDER=mock` → фабрика отдаёт `MockProvider` — да (`factory.py`, `test_factory_returns_mock_provider`).
- Неизвестное значение → громкая ошибка, не фолбэк — да, `ImproperlyConfigured` из фабрики + `manage.py check` (`providers.E001`) ловит на старте, не в рантайме.
- `has_saves=False` → правило неактивно и видно в возвращаемых правилах — да, `active_rule_codes`/`inactive_rule_codes`, покрыто тестом `test_rules_unsupported_by_source_are_inactive`.
- DTO строго `dataclass`, не модели Django — да, все DTO в `dto.py` — `@dataclass(frozen=True, slots=True)`.
- Прямой вызов метода ABC невозможен — да, `DataProvider()` кидает `TypeError` (проверено тестом и вручную).

## §11-проверка: коэффициенты в `capabilities.py`

Ни одного числового коэффициента начисления не найдено. `RULE_REQUIREMENTS` — только связка
`код правила → каким флагам `ProviderCapabilities` он требует`, значения — булевы `has_*`. Сама карта
не протекла бизнес-логикой начисления (суммы, множители, пороги очков) — только факт «источник может/не может
обеспечить данные для правила». Автор дополнительно закрыл это отдельным тестом
`test_capabilities_map_contains_no_scoring_values`. Претензий нет.

## Три решения агента — оценка

1. **6-й флаг `has_missed_penalties`.** Обоснованно: §5.1 ТЗ даёт ровно 5 флагов-пример, но
   `docs/data-audit.md` §4 (строка «Пенальти незабитые — нет») — реальный вердикт аудита, которым нельзя
   пренебречь, и выразить его существующими 5 флагами нельзя (это не про сейвы/автоголы/составы). Минимальное,
   точно процитированное расширение. Принимается.
2. **`source_key` отдельно от `code`.** Подтверждается `models_base.py:19` (докстринг `ExternalIdsModel`,
   написан ещё на этапе 2): «Ключ — код провайдера (`kff`, `sota`)» — то есть ключ `external_ids` уже задумывался
   как код ИСТОЧНИКА, а не код класса-реализации. `source_key="kff"` у `ScraperProvider` при `code="scraper"`
   корректно реализует этот стык. Единственная оговорка (не блокер): комментарий в `base.py:41-43` утверждает, что
   `SotaProvider` унаследует тот же `source_key="kff"`, потому что «парсер и официальный API КФФ читают одну и ту
   же базу лиги» — это непроверяемое сейчас предположение (SotaProvider появится в неделе 2/после переговоров
   с КФФ), стоит держать в голове как открытый вопрос, а не факт.
3. **Жёсткий порядок «состав → события» + `UnresolvedEventPlayerError`.** Реализовано верно: `apply_match_details`
   сначала прогоняет `dto.lineups`, потом `dto.events`; `resolve_event_player` падает `UnresolvedEventPlayerError`,
   если игрок не резолвится ни по `player_external_id`, ни по (клуб, номер) через состав. Оба сценария покрыты
   тестами (`test_event_resolves_by_number_when_source_omits_player_id`,
   `test_event_without_lineup_raises_instead_of_silent_skip`). Соответствует аудиту §5 (43% событий без `player_id`).

## Находки

🔴 Critical: 0
🟠 Major: 2
🟡 Minor: 1
⚪ Nit: 1

---

**[🟠 Major] `backend/apps/ingest/mappers.py:74` — тихая подмена `name_kk` на `name_ru` у клуба**
Проблема: `"name_kk": dto.name_kk or dto.name_ru` — если источник (или будущий `SotaProvider`, или ещё не
переведённый новый клуб) не отдал казахское название, `upsert_team` молча создаёт/обновляет `Team` с
`name_kk = name_ru`. Это ровно то, что явно запрещено докстрингом `LocalizedNameModel`
(`backend/apps/models_base.py:39-40`): «Подмена казахского русской формой запрещена: тогда непонятно, что ещё
требует перевода». Констрейнт `team_name_kk_required` требует непустого `name_kk` — без фолбэка `IntegrityError`
упал бы громко (соответствует §11 «падать громко»), с фолбэком ошибка скрывается навсегда, а расхождение
видно только глазами в админке (если вообще кто-то сравнит `name_kk` и `name_ru` построчно).
Проверено вручную в контейнере: `upsert_team(TeamDTO(external_id='TESTBUG1', name_ru='Тестовый ФК', city='Алматы'), 'testsrc')`
→ `team.name_kk == team.name_ru == 'Тестовый ФК'`, без единого предупреждения.
Фикс: убрать фолбэк, поднимать `IngestError` по аналогии с остальными валидациями в этом же файле (неизвестное
амплуа, неизвестный статус, неизвестный турнир):
```python
if not dto.name_kk:
    raise IngestError(f"Клуб {dto.external_id!r}: источник не дал казахское название — заполните вручную")
```

**[🟠 Major] `backend/apps/ingest/mappers.py:139-158` — `upsert_match` затирает `stadium` на `None` при повторной синхронизации без стадиона**
Проблема: `stadium` включён в `fields` безусловно (`"stadium": stadium`), в отличие от `upsert_team`, где то же
поле добавляется в `fields` только `if stadium is not None:` (строки 84-85) — то есть в файле уже есть
осознанный паттерн «не затирать существующую связь, если DTO её не принёс», и `upsert_match` ему не следует.
Сценарий: первый апдейт матча приходит с `stadium_external_id`, стадион проставляется; следующий (например,
лёгкий live-апдейт счёта/минуты, где `stadium_external_id` не передан) молча обнуляет `match.stadium`.
Воспроизведено вручную в контейнере: после первого `upsert_match` с `stadium_external_id='SBUG2'` —
`match.stadium == Арена`; после второго вызова с `stadium_external_id=None` (тот же `external_id` матча) —
`match.stadium is None`. Не покрыто тестами (текущий `test_apply_match_details_is_idempotent` гоняет один и тот
же `dto` трижды, а не разные снимки).
Фикс: применить тот же паттерн, что в `upsert_team` — добавлять `"stadium"` в `fields` только когда
`dto.stadium_external_id` присутствует (или `stadium is not None`), либо явно резолвить через
`_lookup(Stadium, ...) or match.stadium если dto.stadium_external_id is None`.

---

**[🟡 Minor] `backend/apps/providers/capabilities.py:23-53` — в `RuleCode`/`RULE_REQUIREMENTS` нет отдельного кода для «Сейвы (1 очко за 3 сейва)»**
ТЗ §4.2 отдельно (вне таблицы 11 правил) описывает 12-е, опциональное правило: «Сейвы вратаря — включать только
если источник надёжно отдаёт сейвы», и именно на него — по формулировке §5.1 — рассчитан флаг `has_saves`
(«Если `has_saves=False` — правило про сейвы выключено»). В коде `has_saves` требуется только для
`PENALTY_SAVED` («Отражённый пенальти»), а самого правила «сейвы» как кода вообще нет — критерий приёмки этапа
всё равно выполняется (совпадение: `PENALTY_SAVED` тоже зависит от `has_saves`, поэтому тест на `has_saves=False`
проходит), но при переносе в `ScoringRules` на неделе 4 12-е правило придётся добавлять новым кодом — сейчас
об этом нет ни TODO, ни упоминания в докстринге `RuleCode`. Не блокер (правила из ScoringRules ещё не пишутся),
но стоит зафиксировать перед неделей 4, чтобы не потерять при переносе.
Фикс: добавить `RuleCode.SAVES = "saves"` с `RULE_REQUIREMENTS[RuleCode.SAVES] = ("has_saves",)` либо явный
комментарий-TODO с точной ссылкой на строку ТЗ.

**[⚪ Nit] `backend/apps/providers/base.py:41-44` — комментарий про `SotaProvider.source_key` выдаёт гипотезу за факт**
«парсер и официальный API КФФ читают одну и ту же базу лиги, поэтому... сопоставление сохраняется» — разумное
предположение, но не проверено (`SotaProvider` не существует, интеграция с КФФ не согласована, §5.3/§12 — открытый
вопрос). Стоит смягчить формулировку («предполагается, что...») или перенести в `DESIGN-QUESTIONS.md`, чтобы не
читалось как подтверждённый факт архитектуры.

---

## Вердикт

**Approve with comments.** Абстракция и фабрика реализованы точно по контракту §5.1, критерии приёмки этапа
выполнены и подтверждены тестами (24/24 новых зелёные, 39 всего), §11-проверка на утечку коэффициентов в
`capabilities.py` — чисто, три оценённых решения агента обоснованы и согласуются с докстрингами
предыдущих этапов. Два Major — реальные, воспроизведённые вручную баги тихой потери данных
(`name_kk` → `name_ru` в обход явного запрета в `models_base.py`; `stadium` обнуляется при частичном ресинке
матча) — оба узколокальные, чинятся в `mappers.py` за несколько строк, тестами пока не пойманы. Не блокируют
архитектуру этапа, но должны быть закрыты до мержа: следующая неделя (аудит §7 SotaProvider, week4 ScoringRules) будет
строить поверх этого модуля, и тихая порча справочных данных здесь дороже исправить позже, чем сейчас.

Что проверено: все 8 изменённых/новых файлов прочитаны целиком; независимый прогон `ruff`/`mypy`/`pytest`/
`manage.py check`/`makemigrations --check` в контейнере `web` (совпадает с заявленным); адверсариальная
проверка (Django shell в контейнере) двух найденных багов; сверка `RuleCode`/`RULE_REQUIREMENTS` на утечку
коэффициентов начисления против §11; сверка трёх решений агента с ТЗ §5.1, `docs/data-audit.md` (§4, §6, §7) и
докстрингами моделей этапов 1-2 (`models_base.py`, `catalog/models.py`, `matches/models.py`).
