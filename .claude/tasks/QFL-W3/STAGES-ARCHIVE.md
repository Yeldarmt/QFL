# QFL-W3 — полные записи закрытых этапов
Свёрнутые версии живут в `STAGES.md`; здесь — исходные блоки целиком.

### Этап 1: Контракт под сгенерированный клиент и dev-доступ к бэкенду  [status: done]  `logic-only`
Контекст: backend. Идёт первым, потому что клиент генерируется из схемы: чинить контракт
после генерации — значит генерировать дважды и дважды переписывать экраны.
Что есть (из FEATURE-MAP): 12 путей, OpenAPI 3.1, сверка схемы с сериализаторами в CI
(`.github/workflows/backend.yml:47-53`), 204 теста.
Что сделать:
- Пагинация: собственный класс схемы для `next`/`previous`, чтобы `null` был выражен
  средствами 3.1, а не игнорируемым `nullable` (`docs/openapi.yaml:736,741,755,760`).
- `season_stats` объявить в схеме `/players/{id}/` (`backend/apps/catalog/views.py:51-59`).
- Имена игроков: **отдельный список `players[]` в `MatchDetail`** — все участники матча
  (состав ∪ игроки событий) по одному разу; события и заявки остаются ссылками по id.
  Форма краткого игрока: `id`, `name`, `name_kk`, `name_en`, `first_name`, `last_name`,
  `position` — этого хватает, чтобы подписать таймлайн на любом языке офлайн (`name_ru`
  у игрока нет по решению недели 2: русская форма и есть `first_name + last_name`).
- `/standings/?season=` объявить через `@extend_schema` (`backend/apps/standings/views.py:25`).
- Снять фантомные `round`/`team`/`status` с `/matches/live/` и `/matches/rounds/`
  (`backend/apps/matches/views.py:26-33`).
- `Stadium.field_type`: пустая строка сериализуется как `null`, поле объявляется nullable
  enum — вместо `oneOf` с `BlankEnum` (`docs/openapi.yaml:918-921`). Флаг
  `ENUM_ADD_EXPLICIT_BLANK_NULL_CHOICE` сам по себе не годится: он убрал бы пустоту только
  из описания, а API продолжил бы отдавать `""` — сгенерированный клиент падал бы на
  разборе значения, которого схема не обещала.
- Dev-доступ: `10.0.2.2` в `ALLOWED_HOSTS` (Android-эмулятор) и **собственное dev-only
  CORS-middleware** (~20 строк, подключается только в `settings/dev.py`) — web-таргет
  включён, без CORS `flutter run -d chrome` не дойдёт до API. В прод CORS не идёт вовсе:
  мобильный клиент его не проверяет, лендинг по §6.1 к API не обращается.
- `make schema`, тесты на каждое изменение контракта.
Переиспользовать: `config/query_params.py`, `apps/matches/services.py`, `MockProvider` +
`make seed-mock` как данные для тестов.
Критерии приёмки:
- WHEN список матчей отдаёт последнюю страницу THEN схема описывает `next` как допускающий `null`
- WHEN клиент читает `/players/{id}/` по схеме THEN `season_stats` присутствует в описании ответа
- WHEN экрану матча нужны имена участников события THEN контракт даёт их без запроса на игрока
- WHEN событие ссылается на игрока, которого нет в заявке матча THEN он всё равно присутствует в `players[]`
- WHEN стадиону не известен тип поля THEN схема описывает поле как допускающее `null`, а API отдаёт `null`, а не пустую строку
- WHEN запрошена таблица за прошлый сезон THEN параметр `season` объявлен в схеме и работает
- WHEN сгенерирована схема THEN у `/matches/live/` и `/rounds/` нет параметров, которых они не читают
- WHEN приложение из Android-эмулятора обращается к `10.0.2.2:8000` THEN бэкенд отвечает, а не `400 DisallowedHost`
- WHEN Flutter web из браузера запрашивает `/api/v1/config/` THEN ответ не блокируется политикой CORS
- WHEN прогнан CI THEN `docs/openapi.yaml` совпадает с сериализаторами
Пайплайн:
- [x] kickoff — решения записаны в журнале (2026-08-28)
- [x] implement
- [x] figma-compare [skip: дизайн-источника нет]
- [x] devtools-verify [skip: бэкенд без UI]
- [x] pro-review — Approve (0 critical, 0 major, 1 minor), fix-loop 1 итерация
- [x] dead-code [skip: нет признака]
- [x] i18n-sweep [skip: нет нового пользовательского текста]
- [x] deps-audit [skip: нет признака — CORS решён своим middleware, манифест не тронут]
- [x] user-review
- [ ] commit: `QFL-W3: привести контракт в соответствие с ответами API`

### Этап 2: Проект Flutter и генерация Dart-клиента (`make gen-api`)  [status: done]  коммит `264b28d`
Контекст: mobile. Фундамент: без него ни один экран не собирается.
Что есть (из FEATURE-MAP): `mobile/README.md` с командой создания; `make gen-api` — заглушка
(`Makefile:61-62`); Flutter SDK не установлен.
Что сделать:
- Установить SDK, `flutter create --org kz.qfl --platforms=ios,android,web --project-name qfl`
  (web включён решением пользователя — на нём работает `devtools-verify`).
- `analysis_options.yaml` на `very_good_analysis`, `flutter analyze` — 0.
- Реализовать `make gen-api`: `make schema` → `swagger_parser` → Dart-модели и Retrofit-клиент.
  Генератор выбран пользователем: `swagger_parser` 1.44.1 (pub.dev, 2026-08-02) — заявляет
  OpenAPI 3.1, генерирует Retrofit + `freezed`/`json_serializable`, то есть ровно стек §6.1,
  и не требует JRE (на машине только stub java). Первым делом на kickoff — пробная генерация
  на живом `docs/openapi.yaml`: заявленная поддержка 3.1 проверяется на нашей схеме, а не
  принимается на слово (`type: [x, 'null']`, `oneOf` с `null`, `allOf` + `readOnly`).
  План Б, если не переварит: постпроцессор схемы внутри `make gen-api` (см. решения).
- Слой Dio: базовый URL через `--dart-define`, интерцептор `Accept-Language`, таймауты,
  типизированные ошибки сети.
- CI: workflow `mobile.yml` — `flutter analyze`, `flutter test` и **шаг перегенерации
  клиента с проверкой пустого дифа** (правило CLAUDE.md сейчас не подкреплено ничем).
- `metrics-baseline`: зафиксировать размер `flutter build web --release` пустого приложения —
  финальному `metrics-guard` иначе не с чем сравнивать (греенфилд, main-ветки с Flutter нет).
  Web, а не APK: Android SDK на машине нет (решение kickoff от 2026-08-28).
Переиспользовать: `docs/openapi.yaml` как единственный источник моделей; `make schema` и
шаг сверки схемы из `backend.yml` как образец для аналогичного шага по клиенту.
Критерии приёмки:
- WHEN выполнена `make gen-api` THEN схема выгружена и Dart-клиент перегенерирован одной командой
- WHEN сериализатор изменён без перегенерации клиента THEN CI падает с внятной ошибкой
- WHEN клиент запрашивает `/config/` у локального бэкенда THEN ответ разбирается в типизированную модель
- WHEN список матчей дочитан до конца THEN `next == null` разбирается без исключения
- WHEN запрос уходит на бэкенд THEN он несёт `Accept-Language` текущего языка приложения
- WHEN прогнан `flutter analyze` THEN 0 предупреждений при `very_good_analysis`
Пайплайн:
- [x] kickoff — 2026-08-28: toolchain, план Б, коммит клиента, базовый URL (см. решения)
- [x] implement — 2026-08-29
- [x] figma-compare [skip: дизайн-источника нет]
- [x] devtools-verify [skip: экранов ещё нет]
- [x] pro-review — Request changes → Approve после 1 итерации (`checks/stage-2-pro-review.md`)
- [x] dead-code [skip: нет признака]
- [x] i18n-sweep [skip: пользовательского текста ещё нет]
- [x] deps-audit — 14/14 зависимостей оправданы (`checks/stage-2-deps-audit.md`)
- [x] metrics-baseline — `checks/stage-2-metrics-baseline.md`
- [ ] user-review
- [ ] commit: `QFL-W3: проект Flutter и генерация Dart-клиента из OpenAPI`
