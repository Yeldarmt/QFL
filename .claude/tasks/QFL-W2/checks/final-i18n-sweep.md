# i18n sweep — QFL-W2, финальная проверка перед PR

База сравнения: `git diff 718d133cac0e9ffde0975d745b0f94e0362aec13` (87 файлов, +8674/-266,
вся ветка `feature/QFL-W2-reference-api`). Предыдущий прогон — этап 4,
`.claude/tasks/QFL-W2/checks/stage-4-i18n-sweep.md`, 3 находки. Ничего не запускалось против
живого источника (`kffleague.kz`), рабочее дерево не менялось.

Механизм проекта (pipeline.config.md → `i18n`, подтверждено кодом): бэкенд — явные поля
`name_kk/name_ru/name_en` на `LocalizedNameModel` (НЕ modeltranslation, НЕ gettext для
контентных названий), `LANGUAGE_CODE="kk"`, `LANGUAGES=[kk,ru,en]`, `TIME_ZONE="Asia/Almaty"`,
`USE_TZ=True` (`backend/config/settings/base.py:115-121`). Единая точка фолбэка —
`localized_name()` (`backend/apps/models_base.py:8-15`): язык запроса → фолбэк `name_ru`.
Мобильный ARB и локализация лендинга — вне области этого этапа (появятся на W3/W7).

## Проверка трёх находок этапа 4 (закрытие)

Все три подтверждены закрытыми — в коде и тестами:

1. **`PlayerSerializer.get_name` игнорировал язык запроса.** Сейчас
   `backend/apps/catalog/serializers.py:150` — `return localized_name(obj.name_kk, obj.full_name, obj.name_en)`,
   докстринг метода прямо описывает прежний баг и фикс. Тест
   `test_player_name_follows_language` (`backend/tests/test_api_reference.py:220`).
2. **`Tournament` не сериализовался нигде.** Добавлен `TournamentSerializer`
   (`backend/apps/catalog/serializers.py:19-27`), отдаётся через `/config/`
   (`backend/config/api_views.py:14-58`, поле `tournament`). Тест
   `test_config_exposes_tournament_name` (`backend/tests/test_api_reference.py:240`).
3. **`TeamViewSet` сортировал клубов по `order_by("name_ru")` независимо от языка.**
   Сейчас `backend/apps/catalog/views.py:17-22,29` — `_name_field()` по `get_language()`
   с фолбэком на `name_ru`. Тест `test_teams_sorted_by_requested_language`
   (`backend/tests/test_api_reference.py:268`).

Ни в одной из трёх находок регресса не обнаружено.

## Новые находки на остальной части ветки

Ничего не найдено. Отдельно проверены новые файлы, не входившие в диф этапа 4
(`ingest/aggregation.py`, `ingest/alerts.py`, `ingest/tasks.py`, `providers/kff/{client,parsers,provider,rsc}.py`,
`standings/management/commands/setup_standing_zones.py`, миграция `0004_default_standing_zones.py`,
`scripts/{build_mock_fixtures,verify_round,audit_event_types}.py`) на тот же класс бага
(язык, зашитый вместо вычисленного) и на остальные пункты методологии — не нашли ничего,
что попадает на экран пользователя мимо `name_kk/name_ru/name_en` + `localized_name()`.

| # | Находка | file:line | Класс | Предлагаемый фикс |
|---|---------|-----------|-------|--------------------|
| — | находок нет | — | — | — |

## Что смотрел целенаправленно (класс «русский текст вместо локализованного»)

- Грепом `get_.*_display\(\)` по `backend/apps` и `backend/config` — 0 совпадений в коде
  сериализаторов/вьюх; единственное использование `get_event_type_display()` осталось
  там же, где было на этапе 4 — `MatchEvent.__str__` (`backend/apps/matches/models.py:186`),
  это админка/консоль, не API-ответ. Новый код `EventType.SECOND_YELLOW = "second_yellow", "Вторая жёлтая"`
  (`backend/apps/matches/models.py:142`, добавлен этим этапом по находке в `docs/data-audit.md`)
  сериализуется кодом `second_yellow`, как и остальные типы событий — подпись не утекает.
- Грепом `name_ru` по всему `backend/apps` (кроме `tests/`/`migrations/`) — каждое
  использование учтено: три поля модели в `Meta.fields` сериализаторов (это и есть контракт
  «все три языка в ответе»), докстринг про отсутствие `name_ru` у `Player`,
  `_name_field()`/`NAME_FIELDS` (язык-зависимая сортировка, п.3 выше, уже фикс), и вычисление
  `name`/`__str__` внутри `LocalizedNameModel`/`StandingZone` через `localized_name()`
  (не хардкод — фолбэк единой функции).
- `Team.name`/`Stadium.name`/`Tournament.name` вычисляются в одном месте —
  `LocalizedNameModel.name` (`backend/apps/models_base.py:63-65`), `StandingZone.name` —
  своим `@property` той же логикой (`backend/apps/standings/models.py:100-107`, наследовать
  абстрактную модель нельзя из-за обязательности полей — задокументировано). Дублирования
  логики фолбэка нет нигде, кроме этих двух мест.
- `apps/ingest/mappers.py::upsert_team` — казахское название клуба (`name_kk`) требуется
  при СОЗДАНИИ клуба (`IngestError`, если источник его не дал — `mappers.py:90-99`) и не
  затирается пустым значением при обновлении благодаря `_apply_updates()`
  (`mappers.py:47-56`, пропускает пустые входящие значения, если текущее уже не пусто).
  Комментарий прямо фиксирует, почему: «казахские названия клубов источник отдаёт только в
  списке матчей» — на странице клуба и в деталях матча их нет. Подмена русской формой явно
  запрещена комментарием и не происходит нигде в `upsert_team`/`upsert_player`/`upsert_stadium`.
  `providers/kff/parsers.py::team_from_center` (единственная точка, где источник даёт три
  языка) действительно читает `name_kz` в `name_kk` — не путает поля.
- `setup_standing_zones.py` (команда) и `0004_default_standing_zones.py` (снимок-миграция)
  — обе таблицы `DEFAULT_ZONES`/`ZONES` заполнены на всех 3 языках для всех 4 зон; расхождение
  между командой и миграцией — намеренный снимок, задокументировано в докстринге миграции
  («расхождение между ними нормально и намеренно»), не находка.
- Даты/время: `kickoff_at` — `DateTimeField`, ISO-8601 с офсетом, `USE_TZ=True`,
  `TIME_ZONE="Asia/Almaty"`; новый код `ingest/tasks.py` использует `timezone.now()` /
  `timezone.localdate()` (aware, через Django) — не `datetime.now()` напрямую. Единственный
  ручной `datetime.strptime` — `providers/kff/parsers.py:67` парсит `%Y-%m-%d` (числовой
  формат без имён месяцев), локале-независим, дальше комбинируется с `ZoneInfo("Asia/Almaty")`
  (`parsers.py:72`) — не «формат без локали» в смысле методологии (нет `Intl`/`toLocaleString`
  без аргумента локали, весь код — Python/Django backend, не JS).
- Склейка/плюрализация пользовательской копии на бэкенде — не найдено (тот же вывод, что
  на этапе 4): подпись и плюрализация — зона клиента (ARB, W3), бэкенд отдаёт коды и числа.
- Ошибки API (`IngestError`/`CommandError`/исключения в `mappers.py`, `tasks.py`) —
  разработческие/операционные тексты (управленческие команды, Celery-задачи, консоль),
  не ответы конечному пользователю приложения; DRF standard validation errors не
  переопределены нигде в дифе.
- Telegram-алерты (`apps/ingest/alerts.py`, `AlertKind.*` — `"источник недоступен"` и т.п.)
  — уходят в чат оператора/разработчика (§11 ТЗ: «алерт в Telegram при пустых данных»), не
  пользователю приложения. Не флагуется по правилу «сообщения, которые видит только
  разработчик».

## Сводка по языкам

Не ARB-словари — полнота меряется по `name_kk/name_ru/name_en` в моделях/фикстурах:

- **kk**: без изменений с этапа 4 по покрытию контракта — есть у `Tournament`, `Stadium`,
  `Team`, `StandingZone`, задействован во всех вычисляемых `name` и в сортировке.
  Новых полей/сущностей, требующих `name_kk`, эта часть ветки не добавила (новые файлы —
  ingest-пайплайн, kff-провайдер, скрипты аудита, они данные перекладывают, а не порождают
  новые локализуемые поля). `DEFAULT_ZONES`/`ZONES` (4 зоны) заполнены на kk полностью,
  включая новую миграцию-снимок.
- **ru**: основной язык источника, покрытие максимальное; новый тип события
  `second_yellow` получил русскую подпись только для `get_*_display()` в `__str__` —
  в API не участвует.
- **en**: покрытие не изменилось с этапа 4 — есть у тех же сущностей, что и kk; для
  `Player.name_en` фикс #1 из этапа 4 теперь реально использует поле при вычислении `name`.

## Осознанно не переводится / вне зоны этой проверки

- `Player.name_kk` — источник не отдаёт казахские имена игроков вовсе; вопрос открыт
  с заказчиком, зафиксирован в `.claude/tasks/QFL-W2/DESIGN-QUESTIONS.md` (вопрос 3),
  реализация ждёт W3. Не находка.
- `Player.country_name` — локализованный справочник стран по `country_code` отложен на
  W3; поле явно помечено в модели как не для показа пользователю. Не находка.
- Комментарии, докстринги, `help_text`/`verbose_name`, описания `@extend_schema`,
  сообщения в консоль management-команд (`seed_mock`, `setup_standing_zones`), логи и
  Telegram-алерты — по-русски согласно конвенции репозитория (`CLAUDE.md`: «комментарии
  и документация — по-русски») и адресованы разработчикам/операторам, не конечным
  пользователям приложения.
- Мобильный ARB (`mobile/lib/l10n/`) и локализация лендинга — вне этой ветки, появятся
  на W3/W7 соответственно (зафиксировано в `pipeline.config.md`).

## Что смотрел (список для протокола)

Полный диф ветки (87 файлов) прочитан целиком; построчно перепроверены: `apps/models_base.py`,
`apps/catalog/{models,serializers,views}.py`, `apps/matches/{models,serializers,views,services}.py`,
`apps/standings/{models,serializers,views}.py`, `apps/ingest/{mappers,aggregation,alerts,tasks}.py`,
`apps/providers/{base,capabilities,dto,factory,mock}.py`, `apps/providers/kff/{client,parsers,provider,rsc}.py`,
`apps/standings/management/commands/setup_standing_zones.py`,
`standings/migrations/0004_default_standing_zones.py`, `config/{api_views,api_urls,pagination,settings/base}.py`,
`scripts/{build_mock_fixtures,verify_round,audit_event_types,probe_source}.py`,
`backend/tests/test_api_reference.py` (все 21 тест-функция), `docs/data-audit.md` (диф),
`.claude/tasks/QFL-W2/DESIGN-QUESTIONS.md`. Живых проверок (`make up`/`curl`) в этом прогоне
не делал — этап 4 уже подтвердил механизм вживую (`Accept-Language`, кеш, `Vary`), а
изменений в этой логике на остальной части ветки нет; статического чтения достаточно для
подтверждения отсутствия регресса и новых находок.
