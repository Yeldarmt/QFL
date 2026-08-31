# pro-review — QFL-W5, этап 1 «Мост доменных ошибок и каркас /api/v1/fantasy/»

**Проверено:** `backend/config/{exceptions,schema}.py`, `backend/apps/fantasy/{errors,series,serializers,views,urls}.py`,
`backend/apps/fantasy/{models,lineup,transfers}.py` (диф), `backend/apps/{matches,standings}/views.py` (диф),
`backend/config/{api_urls,query_params,settings/base}.py` (диф), `backend/tests/{test_api_errors,test_fantasy_series_api,
urls_errors,conftest,test_api_contract,test_api_reference}.py`, `docs/openapi.yaml`. Прочитаны целиком, не только хунки.
Сверено с CLAUDE.md (§11: бизнес-логика вне вьюх, комментарии по-русски, OpenAPI как источник правды) и с критериями
приёмки/решениями kickoff из `.claude/tasks/QFL-W5/STAGES.md`. Каждая ветка `qfl_exception_handler` (`_code_of`,
`_detail_of`, `_fields_of`, `_first_message`) прослежена вручную через реальные DRF-механизмы (`ValidationError.__init__`
заворачивает нелистовой/несловарный `detail` в список; `Http404`/`PermissionDenied` DRF подменяет внутри своего
`exception_handler`) и сверена с тестами `test_api_errors.py`/`test_fantasy_series_api.py` — расхождений с ожидаемым
поведением не найдено. `mobile/lib/api/**` не рассматривался (сгенерированный код).

## Находки

🔴 Critical: 0
🟠 Major: 0
🟡 Minor: 2
⚪ Nit: 1

- 🟡 minor — `backend/config/exceptions.py:141-167` (`_detail_of`/`_fields_of`): список-форма
  `rest_framework.exceptions.ValidationError` (например, будущий `raise serializers.ValidationError(["сообщение 1",
  "сообщение 2"])` без привязки к полю) молча теряет все сообщения кроме первого — `_detail_of` берёт `data[0]`, а
  `_fields_of` возвращает `None` для нештучного (не-dict) `data`, так что 2-е и далее сообщения нигде не появляются в
  ответе. В этом дифе не воспроизводится (единственная вьюха этапа — `GET`), но контракт вводится именно сейчас, а
  стадия 2 (`set_squad`) — первый вероятный источник многосообщенческих non-field-ошибок. Фикс: до появления такого
  вызова в стадии 2 либо явно запретить конвенцией список-форму (только dict/`non_field_errors`), либо собрать все
  сообщения списка в `fields: {"non_field_errors": [...]}`.
- 🟡 minor — `backend/config/exceptions.py:156-167` (`_fields_of`): если значение под именем поля само не список
  (вложенный сериализатор/список объектов — DRF отдаёт список словарей по индексам), `_as_list` заворачивает его в
  одноэлементный список и `str()` превращает в текст питоновского словаря/списка `ErrorDetail`, а не в нормальную
  разбивку. Тоже не воспроизводится сегодня (нет вложенных/writable-сериализаторов), но стоит держать в уме при
  реализации `set_squad` в этапе 2 — там валидация состава (starters/bench) вероятно даст именно такую форму ошибок.
- ⚪ nit — `.claude/tasks/QFL-W5/STAGES.md` (план этапа 1) утверждает, что функция «текущего тура» «живёт функцией в
  `fantasy/schedule.py`», а по факту она в `apps/fantasy/series.py` (что даже логичнее по содержанию файла).
  Расхождение плана и реализации чисто в журнале задачи, кода не касается.

## Что подтверждено адверсарно (без находок)

- Мост `DomainError → 400` и обратная непрозрачность для не-доменных исключений (`KeyError`/`IntegrityError` остаются
  500) — код и тесты согласованы, включая точный путь `Http404`/`NotFound` (код читается из уже собранного
  `response.data`, а не из `exc`, как и задокументировано).
- `FantasyError`/`RoundLockedError`/`FormationError`/`ChipError`: `default_code` корректно не затирается
  `Django.ValidationError.__init__`, множественные коды у одного класса (`chip_spent`) работают.
- `query_params.InvalidParameterError` даёт тот же конверт `{code: invalid_parameter, detail, fields}`, что и ошибки
  фэнтези — единый контракт выдержан.
- `apps/fantasy/series.py`: `current_series`/`current_round` детерминированы (явный `order_by`, `deadline_at` не
  nullable — NULL-ordering не проблема), N+1 отсутствует (2 запроса + 1 в `wildcard_available`, совпадает с
  зафиксированным бюджетом «3 с активной серией»).
- `ENUM_NAME_OVERRIDES` реально закрепляет имена (`StatusEnum` не переехал в `Status6ddEnum`), проверено по
  `docs/openapi.yaml` и профильному тесту схемы.
- `current_round: null` в OAS 3.1 выражено как `oneOf [$ref, {type: null}]`, а не устаревшим `nullable: true` —
  сгенерированный Dart-клиент не сломается на пустом туре.
- Никакой бизнес-логики во вьюхе (`SeriesCurrentView` — только выборка через `series_selectors` + сериализация);
  ошибка 404 собирается через `raise NotFound(...)`, а не вручную — форма конверта не задублирована.
- Дублирования с `apps/matches/services.py`/`config/query_params.py`/`config/api_views.py` (`inline_serializer` для
  `fields`) не найдено — паттерны переиспользованы, а не скопированы.
- Комментарии и докстроки — по-русски, машинные коды не текстовые строки на русском (клиент подписывает через ARB) —
  соответствует §11 и §6.1.

## Вердикт

**Approve.** Оба minor-замечания — не баги в этом дифе, а риски контракта, которые стоит держать в уме при реализации
`set_squad` в этапе 2 (список-форма и вложенные ошибки валидации); блокировать стадию 1 не за что.

## Что починено после ревью

1. `config/exceptions.py` — `_fields_of` теперь кладёт список-форму под `non_field_errors`
   (`api_settings.NON_FIELD_ERRORS_KEY`), сообщения больше не теряются.
2. `config/exceptions.py` — новый `_messages()` рекурсивно схлопывает вложенные ветки (`{"starters": {1: [...]}}` от
   ListField) в плоский список строк под именем поля верхнего уровня; питоновский repr в тело ответа больше не
   попадает. Осознанная потеря — позиция элемента, при сохранении всех сообщений.
3. Правка вскрыла регрессию: доменный отказ стал дублировать сообщение в `fields` (DRF заворачивает текстовое
   сообщение `ValidationError` в список). Закрыто — `fields: null` для доменных отказов, они говорят о состоянии, а
   не о поле.

Тесты на все три случая: `tests/test_api_errors.py::test_non_field_messages_survive_in_full`,
`::test_nested_field_errors_are_flattened_to_strings`, `::test_domain_refusal_is_not_a_field_error`. Прогон бэкенда
365 passed.

Nit про `schedule.py` в STAGES.md исправлен.
