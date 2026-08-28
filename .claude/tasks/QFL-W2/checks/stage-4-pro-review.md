# pro-review — QFL-W2, этап 4 «Эндпоинты справочной части §6.3»

База: `git diff f8d7310` (коммит этапа 3) + untracked. Logic-only (backend), design-чекеры skip.
Команды (перепроверено): ruff check/format, mypy (30 файлов области), `manage.py check`,
`makemigrations --check --dry-run`, `spectacular --validate --fail-on-warn`, `pytest` (176 passed) —
все зелёные, подтверждено самостоятельным прогоном в контейнере `web`.

## Находки

🔴 Critical: 0
🟠 Major: 3
🟡 Minor: 1
⚪ Nit: 0

### 🟠 Major

1. `backend/apps/matches/views.py:98-107`, `backend/config/api_views.py:65-86`,
   `backend/apps/standings/views.py:19-22` — домен-логика «текущий сезон / текущий тур»
   продублирована и разошлась по трём местам.
   Проблема: `MatchViewSet` (module-level `_current_season`/`_current_round`) и
   `ConfigView._current_season`/`_current_round` реализуют один и тот же алгоритм
   независимыми запросами; `StandingViewSet.get_queryset` реализует третий вариант
   «последний сезон» — но через `Standing.objects.order_by("-season")`, а не `Match`,
   как в двух других местах. `sync_matches` и `sync_standings`
   (`apps/ingest/tasks.py`) — независимые Celery-задачи; на границе сезона (новые
   матчи засинкались, строки таблицы для нового сезона ещё нет) `/standings/` молча
   покажет прошлый сезон, пока `/matches/` и `/config/` уже показывают новый.
   Это и нарушение §11/CLAUDE.md («никакой бизнес-логики во вьюхах — сервисы»), и
   реальный риск рассинхрона данных.
   Фикс: вынести `current_season()`/`current_round(season)` в
   `apps/matches/services.py`, `ConfigView` и `StandingViewSet` должны использовать ту
   же функцию (единый источник сезона), а не пересобирать запрос заново.

2. `backend/apps/catalog/serializers.py:50,70` (`TeamShortSerializer`, `TeamSerializer`)
   — `logo_url` отдаётся безусловно, флаг `club_logos_enabled` (`config/api_views.py:46`,
   `QFL_CLUB_LOGOS_ENABLED`) нигде не гасит само поле — это чисто советующий флаг для
   клиента.
   Проблема: смысл флага — не показывать логотипы клубов перед публикацией в сторах
   без релиза (договорённость с КФФ, §5.2). Но `/api/v1/teams/`, `/matches/{id}/`,
   `/standings/` при выключенном флаге всё равно отдают настоящий `logo_url` в JSON —
   он виден любому, кто дёрнет API напрямую (curl/network inspector), независимо от
   того, рисует ли его клиентское приложение. Смягчение неполное: одного флага в
   `/config/` недостаточно, нужно гасить поле на бэкенде. Тестов на этот случай нет
   (`grep` по `club_logos_enabled`/`QFL_CLUB_LOGOS` — используется только в
   settings/`ConfigView`).
   Фикс: `logo_url = serializers.SerializerMethodField()`, возвращать `obj.logo_url`
   только если `settings.QFL_CLUB_LOGOS_ENABLED`, иначе `""`/`None`; добавить тест
   `club_logos_enabled=False → logo_url пуст`.

3. `backend/apps/standings/migrations/0004_default_standing_zones.py:11,13,30` —
   миграция импортирует `DEFAULT_ZONES` из
   `apps.standings.management.commands.setup_standing_zones` (живой код приложения),
   вместо того чтобы держать собственный неизменный снимок данных.
   Проблема: миграции обязаны быть самодостаточны и воспроизводимы — иначе будущая
   правка `DEFAULT_ZONES` в команде (новый формат сезона, другой набор зон) незаметно
   меняет, что делает УЖЕ ЗАКОММИЧЕННАЯ историческая миграция при прогоне на чистой
   базе (новая машина разработчика, CI, восстановление после сбоя) — при этом сезон в
   самой миграции захардкожен как `2026` (строка 30), независимо от того, для какого
   сезона писалась новая версия константы. Классический анти-паттерн Django-миграций.
   Фикс: скопировать кортеж зон буквально в миграцию (осознанное дублирование —
   стандартная практика для data-миграций), не импортировать из `management/commands/`.

### 🟡 Minor

4. `backend/apps/catalog/views.py:22` — `TeamViewSet.get_queryset` сортирует
   `.order_by("name_ru")`: жёстко зашитый язык в ключе сортировки списка клубов,
   непоследовательно с kk-дефолтом проекта (§3.1) и с принципом, ради которого вынесена
   `localized_name()`. Данные не искажаются (только порядок списка), поэтому не выше
   minor. Фикс: сортировать по языко-независимому ключу (например, позиции в текущей
   таблице/дате основания) либо явно принять как техдолг.

## Проверено отдельно (адверсариально, не баг)

- **Кеш `/matches/live/` и `Accept-Language`.** Эмпирически подтверждено прогоном
  через pytest-клиент внутри контейнера: `Vary: Accept, Accept-Language` присутствует
  на ответе, и три последовательных запроса (ru → kk → ru) после `cache.clear()`
  возвращают корректно различающиеся `home_team.name` для каждого языка — кеш не
  путает языки, несмотря на то что `cache_page` формально оборачивает только метод
  `live()`. Тест `test_live_cache_does_not_mix_languages` реальный, не даёт ложного
  зелёного.
- **Пагинация vs `order_by` в `MatchViewSet`.** Опасение из промпта не подтвердилось:
  в текущем коде (`apps/matches/views.py:41-43`) `get_queryset()` безусловно
  устанавливает `.order_by("kickoff_at", "pk")`, совпадающий с `ordering` в
  `KickoffCursorPagination`; на `retrieve` сортировка queryset для пагинации
  значения не имеет (объект достаётся по pk), на `/live/` пагинация явно отключена
  (`pagination_class=None`) и вьюха строит собственный `order_by`. Конфликта нет.
- **`localized_name`/хардкод языка в ответах.** Кроме находки 4 (сортировка), других
  мест с зашитым языком в дифе не найдено — все сериализаторы отдают `name_kk`,
  `name_ru`, `name_en` отдельными полями плюс вычисленный `name` через
  `localized_name()`/property; `source="name_ru"` в дифе не встречается.
- OpenAPI (`docs/openapi.yaml`), `makemigrations --check`, `manage.py check`, ruff,
  mypy — перепрогнаны, зелёные, совпадает с заявленным.

## Вердикт

**Request changes.** Три Major: дублирующаяся и расходящаяся логика текущего
сезона/тура (реальный риск рассинхрона `/standings/` с `/matches/` и `/config/` на
границе сезона), логотипы клубов не гасятся на бэкенде при выключенном
`club_logos_enabled` (флаг фактически декоративный), и антипаттерн миграции,
импортирующей изменяемый код приложения. Всё остальное — контракты, i18n, кеш,
пагинация, тесты, lint/type/schema — в порядке, кеш-по-языку и пагинация отдельно
перепроверены и подтверждены рабочими.
