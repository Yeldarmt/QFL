# QFL-W3 · Этап 1 — pro-review

База: `git diff 874c8c3` (12 файлов, +550/-123, весь диф — этап 1). Контекст: backend.

## Сводка по severity
- 🔴 Critical: 0
- 🟠 Major: 0
- 🟡 Minor: 1
- ⚪ Nit: 0

## Находки

[🟡 Minor] backend/config/middleware.py:35-36, backend/tests/test_dev_access.py:43-44 — неверное обоснование short-circuit'а preflight.
  Проблема: комментарий и докстрока теста утверждают, что не-перехваченный `OPTIONS` дошёл бы до вьюхи и Django ответил бы `405`. Проверено вживую (`curl -X OPTIONS /api/v1/config/` и `/api/v1/matches/` без short-circuit'а в middleware, плюс прямой вызов `ConfigView.as_view()(options_request)`): DRF `APIView`/`ViewSet` по умолчанию сами реализуют `options()` и отвечают `200` с метаданными, а не `405`. Код работает правильно (заголовки CORS всё равно проставляются в блоке `if allowed:` независимо от пути), но объяснение в комментарии и в тесте вводит в заблуждение будущего читателя о том, почему решение принято именно так.
  Фикс: поправить формулировку — реальная причина short-circuit'а не "иначе будет 405", а "не пускать preflight в бизнес-логику вьюхи/лишний DB-хит и не тратить `cache_page` на служебный запрос"; или явно написать "DRF отвечает `200` с метаданными, а не ошибкой, но CORS-заголовки нужны до того, как запрос доберётся до обработки".

## Что проверено
- Прочитаны целиком все изменённые/новые файлы: `config/pagination.py`, `config/middleware.py`, `config/settings/dev.py`, `apps/catalog/{serializers,views}.py`, `apps/matches/{serializers,services,views}.py`, `apps/standings/{serializers,views}.py`, `tests/{test_api_contract.py, test_dev_access.py, test_api_reference.py}`, `docs/openapi.yaml`, `.env.example`.
- Сверены все 8 критериев приёмки этапа из STAGES.md с кодом, схемой и тестами — расхождений не найдено:
  - `next`/`previous` пагинации — `type: [string, null]` без `nullable`, оба компонента (`PaginatedMatchListList`, `PaginatedPlayerList`).
  - `/players/{id}/` — `season_stats` объявлены в `PlayerWithSeasonStats`, статистика переехала из ручной сборки во вьюхе в `Prefetch`+сериализатор с сохранением сортировки "свежий сезон первым" (отдельный regression-тест).
  - `MatchDetail.players[]` — `PlayerShortSerializer`, участники = заявки ∪ игроки событий (`match_participants`, `related_name` на моделях сверены — `lineups`/`events`/`assists`/`related_events` совпадают), покрыто тестом на игрока-события вне заявки.
  - `/standings/?season=` объявлен через `@extend_schema_view`.
  - Фантомные параметры сняты с `/matches/live/` и `/matches/rounds/`; заодно у `status` появился `enum` (закрытый список), у `rounds` — недостающий `season`.
  - `Stadium.field_type` — `BlankAsNullChoiceField`, схема `oneOf [FieldTypeEnum, NullEnum]` вместо `BlankEnum`, `field_type` не в `required`.
  - `10.0.2.2` в `ALLOWED_HOSTS` (dev default), `DevCorsMiddleware` — ~35 строк, только в `settings/dev.py`, whitelist по `DJANGO_DEV_CORS_ORIGINS`, `Vary: Origin` дополняется (не затирает `Accept-Language` от `LocaleMiddleware`), `prod.py` middleware не содержит.
- Радиус изменения: `grep` по всем новым/переиспользуемым символам (`PlayerShortSerializer`, `match_participants`, `BlankAsNullChoiceField`, `PlayerWithSeasonStatsSerializer`, `DevCorsMiddleware`) — все использования внутри этапа, сирот и незамеченных импортёров нет.
- Дедуп: `PlayerNameMixin` убирает дублирование `get_name` между `PlayerSerializer`/`PlayerShortSerializer` (было раньше в одной копии — теперь общее); `config/query_params.py` переиспользован как есть, не продублирован.
- Команды через контейнер (реальный прогон, не с чужих слов):
  - `ruff check . && ruff format --check .` → 0 (совпадает с baseline).
  - `mypy .` → `Success: no issues found in 98 source files` (совпадает с baseline 0/98).
  - `pytest` → `228 passed in 81.93s` (совпадает с заявленным baseline).
  - `python manage.py spectacular --file ... --fail-on-warn` → без предупреждений; сгенерированная схема побайтово совпадает с закоммиченным `docs/openapi.yaml` (то же сравнение, что делает CI-гейт `backend.yml:54-58`).
- Живая проверка через поднятый dev-сервер: `OPTIONS`-preflight с разрешённым/неразрешённым Origin, `GET /players/{id}/` (season_stats присутствует как массив), `GET /standings/?season=2020` (фильтрация работает), `curl -i OPTIONS` с реальными CORS-заголовками в ответе.
- Не проверялось (вне области этапа/не требовалось): landing и mobile контексты не тронуты; нагрузочное поведение `match_participants` на матчах с большим числом событий (структурно N+1 не создаёт — один запрос на retrieve).

## Вердикт
**Approve.** Диф точно закрывает все 8 критериев приёмки этапа 1, приведён к реальному поведению API (проверено живыми запросами, не только модульными тестами), архитектурно чист (сервисный слой, никакой бизнес-логики во вьюхах, дедуп через миксин), схема бит-в-бит совпадает с тем, что проверяет CI-гейт. Единственное замечание — неточный комментарий/докстрока про `405`, не блокирует мердж, можно поправить попутно или в фикс-луп.
