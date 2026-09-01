# i18n-sweep — QFL-W5, этап 1 «Мост доменных ошибок и каркас /api/v1/fantasy/»

База сравнения: рабочее дерево (untracked + modified) против `main` (81dd720) —
`git status` + `git diff main -- backend/ docs/`.

Механизм проекта (`.claude/pipeline.config.md#i18n`): backend не переводит текст сам —
он отдаёт машинный код (`ApiError.code`) и явные поля `name_kk/name_ru/name_en`
(+ вычисленное `name` по `Accept-Language`, LANGUAGE_CODE=kk). Подпись для пользователя
собирает Flutter-клиент из ARB (`mobile/lib/l10n/`) — на этом этапе ARB не трогается.

## Результат: находок нет

Прошёл диф по всем пяти пунктам задания — класс дефекта «отказ без машинного кода,
где русская строка — единственное объяснение пользователю» не встретился. Смотрел:

- `backend/config/exceptions.py` — `qfl_exception_handler`, `DomainError`, `API_ERROR`
- `backend/config/schema.py` — `ENUM_NAME_OVERRIDES`
- `backend/apps/fantasy/errors.py`, `models.py` (RoundLockedError), `lineup.py`
  (FormationError), `transfers.py` (ChipError)
- `backend/apps/fantasy/serializers.py`, `series.py`, `views.py`, `urls.py`
- `backend/apps/catalog/serializers.py` — образец для сверки сериализатора серии
- `backend/apps/matches/views.py`, `standings/views.py`, `config/query_params.py`
- `backend/config/settings/base.py` (LANGUAGE_CODE, LocaleMiddleware, EXCEPTION_HANDLER)
- `docs/openapi.yaml` — компонент `ApiError`, новые пути и enum'ы
- `backend/tests/test_api_errors.py`, `test_fantasy_series_api.py`, `urls_errors.py`,
  `test_api_contract.py`, `conftest.py`
- `mobile/lib/api/models/api_error.dart`, `fantasy_series.dart` и связанные генераты —
  только сверка, что сгенерированный клиент не потерял разметку «detail — не для показа»

## По пунктам задания

**1. Отказ без машинного кода.** Не найден. Каждый путь к клиенту проходит через
`qfl_exception_handler` (`backend/config/exceptions.py:91-107`), который либо берёт код у
`DomainError.default_code`/явного `code=`, либо у `ErrorDetail.code` ответа DRF, либо
падает на `FALLBACK_CODE = "error"` (`config/exceptions.py:38,128`) — пустого code не
бывает никогда. Русский текст везде уходит только в `detail`, который по всей цепочке
задокументирован как «для разработчика и админки, пользователю не показывается»:
докстрока `DomainError`/`API_ERROR` (`config/exceptions.py:1-24,78-81`), описание поля в
`docs/openapi.yaml:349-351`, тот же комментарий в сгенерированном
`mobile/lib/api/models/api_error.dart:17`. Это соответствует «Что НЕ флагать» из
методологии (текст ошибки, который видит только разработчик) — не хардкод.

Один нюанс не про хардкод, а про грануляцию кода — отмечаю отдельно, не как находку:
`ChipError` без явного `code=` в `backend/apps/fantasy/transfers.py:133,135,152`
(неизвестная фишка / wildcard недоступен серии / в туре уже другая фишка) все три падают
на один и тот же `default_code = "chip_unavailable"` (`transfers.py:59-62`), в отличие от
«уже сыграна в этой серии», которому явно присвоен свой `chip_spent`
(`transfers.py:142`). Клиент увидит один код на три разных по сути отказа. Машинный код
при этом уникален и стабилен — формально пункту 2 это не противоречит; это вопрос
удобства ARB-подписей на неделе 6, а не i18n-хардкод этого этапа. Оставляю на усмотрение
kickoff недели 6, помечать ли под находку не стал.

**2. Уникальность и стабильность новых кодов.** Полный список новых кодов не
пересекается:
`round_locked`, `formation_invalid`, `chip_unavailable`, `chip_spent`, `fantasy_error`
(база), `invalid_parameter`, `series_not_started`, плюс сквозной `not_found` из DRF
(проверен тестом `test_not_found_uses_the_same_envelope`) и `FALLBACK_CODE="error"`.
Коды присвоены классами (`default_code`) или явным `code=` в точке броска — то есть
это часть кода, а не отдельная строка конфигурации, которую можно молча поменять; тест
`test_domain_refusal_without_own_code_falls_back_to_base` в `test_api_errors.py:59-65`
специально сторожит, что наследник без своего кода не потеряет код базового класса
(было бы регрессией контракта). Дубликатов между приложениями (`config/query_params.py`
vs `apps/fantasy/errors.py`) нет.

**3. Сериализатор серии соответствует образцу справочника.** Сверил
`FantasySeriesSerializer`/`FantasyRoundShortSerializer`
(`backend/apps/fantasy/serializers.py`) с `apps/catalog/serializers.py` построчно:
- три языковых поля (`name_kk/name_ru/name_en`) плюс read-only `name` — есть
  (`serializers.py:41-43`, `models.py` через `LocalizedNameModel.name` — та же функция
  `localized_name()`, что и в `models_base.py`, никакой второй копии фолбэка).
- `status` отдаётся полем модели (код enum), не через `get_status_display()` — есть.
- docstring модуля прямо ссылается на образец и оба правила (`serializers.py:1-6`).

Тест `test_series_carries_all_three_languages` (`tests/test_fantasy_series_api.py:63-72`)
подтверждает поведение на живом ответе: `name` вычисляется по `Accept-Language`, а
`name_kk`/`name_en` присутствуют в теле независимо от языка запроса — офлайн-переключение
языка (§3.4) не сломано.

**4. `get_*_display()` / русские подписи enum наружу.** Не найдено ни в новых
сериализаторах, ни во вьюхах. `FantasyRoundStatusEnum`/`FantasySeriesStatusEnum` в
`docs/openapi.yaml` несут русские подписи только в служебном `description` схемы (то же
место, где у `Match.Status` и `MatchEvent` они были и раньше) — это документация для
разработчика в Swagger, а не значение, которое летит в теле ответа; тело отдаёт код
(`upcoming`, `active` и т.д.). Проверено на реальном ответе тестами
`test_current_round_is_nearest_open_by_deadline_not_by_number` и
`test_frozen_rounds_are_not_current` — сравнение идёт с `FantasyRound.Status.UPCOMING`,
то есть с кодом.

**5. Казахский по умолчанию, скрытые ru-допущения.** `LANGUAGE_CODE = "kk"` и
`LocaleMiddleware` не менялись этим этапом и не переопределены новым кодом
(`config/settings/base.py:57,122`). Единственный жёстко русский фолбэк —
`FALLBACK_NAME_FIELD = "name_ru"` в `apps/models_base.py:16` — существовал до этой
недели и переиспользован без изменений через `LocalizedNameModel.name`; новых мест,
где код неявно предполагает русский (например, дефолт языка при отсутствии заголовка,
сообщение без учёта локали и т.п.), в дифе нет. `ApiError.detail` — русский текст, но он
эксплицитно вне контракта локализации (пункт 1) и не является реализацией
интерфейса по умолчанию.

## Сводка по языкам

Полей локализации в этом этапе три: `name_kk`, `name_ru`, `name_en` у `FantasySeries` —
все три добавлены синхронно (единая модель `LocalizedNameModel`, не текстовые ключи
словаря), расхождений между языками нет. Отдельного ARB-словаря backend не ведёт —
нечего сверять по списку языков kk/ru/en на этом уровне.

## Осознанно не переводится

- `ApiError.detail` — русский текст для разработчика/админки/логов, пользователю не
  показывается по дизайну (§3.1: интерфейс kk по умолчанию). Задокументировано в трёх
  местах синхронно: `config/exceptions.py`, `docs/openapi.yaml`, сгенерированный
  `mobile/lib/api/models/api_error.dart`.
- Docstring-описания enum в OpenAPI (`* 'upcoming' - Впереди` и т.п.) — служебная
  документация Swagger/схемы для разработчика, не элемент ответа API.
- `Chip.WILDCARD = ("wildcard", "Wildcard")` и подобные вторые аргументы
  `TextChoices` — используются только `__str__`/админкой, наружу в API не сериализуются
  (`get_*_display()` нигде не вызван).

## Долг недели 6 (ARB-подписи новых кодов — ожидаемое состояние, не находка)

Клиентских ключей для этих кодов в `mobile/lib/l10n/` пока нет и не должно быть на этом
этапе:
- `round_locked`
- `formation_invalid`
- `chip_unavailable`
- `chip_spent`
- `fantasy_error` (fallback-код базового класса — стоит решить, нужна ли ему отдельная
  подпись или общий «неизвестная ошибка»)
- `invalid_parameter`
- `series_not_started`
- сквозные DRF-коды в новом конверте: `not_found`, а также штатные `throttled`,
  `authentication_failed`, `permission_denied`, `error` (fallback) — раньше форма ответа
  была другой, теперь клиент разбирает единый конверт и всем им тоже понадобится подпись.

Отдельно на заметку (не блокер, не находка): `chip_unavailable` сейчас покрывает три
разных по смыслу отказа (неизвестная фишка / wildcard недоступен серии / в туре уже
другая фишка) — см. пункт 1. Если недели 6 понадобится разная подпись на каждый случай,
это потребует сначала разнести код в `backend/apps/fantasy/transfers.py`, а не только
добавить ARB-ключ.
