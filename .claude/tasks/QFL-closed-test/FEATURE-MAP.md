# Feature map: закрытый тест на устройствах и проигрыватель тура (QFL-closed-test)
Дата: 2026-10-07  Репо: backend/ + mobile/ (this repo); landing не участвует
База: 3d7e9ea (feature/QFL-closed-test)

## Ориентация

- **Суть:** проигрывателя тура (replay) в коде нет. Есть всё, что живой матч должен «кормить»: ingest
  с live-синком раз в 30 с, пуши о голе/старте/конце, заморозка по дедлайну, пересчёт очков раз
  в 5 мин, сверка с независимым расчётом. Источник для всего этого один — `DataProvider`. Значит,
  проигрыватель ложится новым провайдером, который отдаёт протокол матча, обрезанный по
  «виртуальной минуте». Ingest и движок очков при этом не меняются.
- **Данные для повтора:** в `season_2026.json` протоколы есть только у туров **1 и 2** (16 матчей,
  239 событий). Туры 23–26 записаны в календарь без протоколов. Тур 1 → трансферы → тур 2 —
  ровно то, что можно проиграть.
- **Точки входа:** `providers/factory.py:14` (реестр по `QFL_DATA_PROVIDER`) ·
  `ingest/tasks.py:209` (`sync_live_matches`) · `seed_mock.py:62` · `Makefile:56` (`seed-stand`) ·
  mobile `core/time/live_polling.dart:12` (опрос раз в 30 с).
- **Данные:** `providers/mock.py` · `providers/fixtures/loader.py` · `providers/stand_calendar.py` ·
  `ingest/mappers.py:526` (`apply_match_details`) · `fantasy/recalculation.py:485` (`derive_status`).
- **Флаги:** `QFL_DATA_PROVIDER` (mock|kff) · `QFL_MOCK_MEDIA_BASE_URL` + `QFL_*_ENABLED` (медиа
  стенда) · `QFL_APPLE_CLIENT_IDS` → `apple_sign_in_enabled` · `QFL_TELEGRAM_PLATFORMS=android`.
- **Осторожно:**
  - `seed_mock --fresh` и `seed_fantasy_rivals` отказываются работать без `DEBUG`, а на VPS стоит
    `config.settings.prod`.
  - Календарь сдвигается от ближайшего **несыгранного** матча, то есть от тура 23. Туры 1–2
    остаются в прошлом и `finished`, и `setup_fantasy_rounds` их не заводит.
  - `apply_match_details` событий не удаляет. VAR-отмена бывает только через `is_voided`, а
    выставить его негде: ни в ingest, ни в админке.
  - Кнопки Apple в клиенте нет вовсе. Вход по телефону на экране есть, а SMS-провайдера нет.
  - VPS: 1 ГБ RAM, `web` остановлен.

## Точки входа

| Контекст | Что | Файлы |
|---|---|---|
| backend | выбор источника | `backend/apps/providers/factory.py:14` — `PROVIDERS = {mock, kff}`; неизвестный код → `ImproperlyConfigured` (`:31`) |
| backend | контракт источника | `backend/apps/providers/base.py:63` — `DataProvider`; `get_live_match_details` (`:118`) по умолчанию = `get_match_details` |
| backend | загрузка стенда | `backend/apps/providers/management/commands/seed_mock.py:62` (`--fresh`, `--lead-days`; гард DEBUG `:111`) |
| backend | рецепт стенда | `Makefile:56` `seed-stand`: seed_mock --fresh → setup_fantasy_rounds → seed_fantasy_prices → seed_fantasy_rivals `--played-round 1 2` → phases → levels |
| backend | live-синк | `backend/apps/ingest/tasks.py:209` `sync_live_matches` (30 с), `:165` `sync_matches` (5 мин в день тура, окно ±3 ч `KICKOFF_WINDOW` `:56`) |
| backend | расписание | `backend/apps/ingest/management/commands/setup_ingest_schedule.py:24`; `backend/apps/fantasy/management/commands/setup_fantasy_schedule.py:31` (lock 1 мин, recalc 5 мин, напоминания 1 ч) |
| backend | ручные действия | `backend/apps/fantasy/admin.py:111` — `recalculate_rounds`, `finalize_rounds`; `:195`/`:237` — корректировки очков и их отмена |
| backend | ручная сверка | `backend/scripts/verify_fantasy_round.py` (`HAND_ANCHORS` туров 1–2), тест `backend/tests/test_fantasy_hand_anchor.py` |
| ops | боевой стек | `docker-compose.prod.yml` (postgres/redis/web/worker/beat/nginx/seaweedfs), `deploy/README.md`, `Makefile:119-153` `deploy-*` |
| mobile | матчи | `mobile/lib/features/matches/{matches_screen,match_screen,matches_providers}.dart`, `data/live_overlay.dart`, `widgets/match_timeline.dart` |
| mobile | опрос live | `mobile/lib/core/time/live_polling.dart:12` `liveRefreshInterval = 30 s`; тикеры в `matches_providers.dart:182,203`, `fantasy/round_points_providers.dart`, `club_battle_providers.dart` |
| mobile | вход | `mobile/lib/features/auth/sign_in_screen.dart` (телефон + Telegram `:123`), `telegram_auth.dart` |
| mobile | сборка | `mobile/lib/core/config/app_config.dart` (`QFL_API_BASE_URL` по умолчанию `http://localhost:8000`), `core/monitoring/app_sentry.dart` (`SENTRY_DSN` через dart-define) |

## Архитектура данных

**Фикстуры (`backend/apps/providers/fixtures/`)**
- `season_2026.json`: 16 клубов, 382 игрока, 48 матчей. Туры 1–2 — `finished` со счётом и
  протоколом (`match_details`, 16 шт.), туры 23–26 — `scheduled` без протоколов. Мета
  `finished_tours: [1, 2]`.
- Событий 239: substitution 128, yellow 68, goal 34, red 4, own_goal 2, penalty_goal 2,
  penalty_missed 1. Есть `minute` и `half` (1-й тайм — 46 событий, 2-й — 193), максимальная
  минута 99. Отдельных событий второй жёлтой и VAR в фикстуре нет.
- `loader.py:172` `load_fixtures()` под `lru_cache`. `FixtureData.standings()` (`:78`) считает
  таблицу из результатов матчей.

**Провайдер мок (`backend/apps/providers/mock.py`)**
- `MockProvider(matches=, details=, ...)` (`:34`): каждое поле подменяется отдельно, остальное
  берётся из фикстур. На этом шве и сделан `--fresh`.
- `get_match_details` для матча без протокола поднимает `ProviderPageMissingError` (`:81`).
- `get_live_match_details` не переопределён, поэтому live-синк получает полный протокол сразу.
  У мока нет понятия «идущий матч»: статус берётся из фикстуры как есть.
- `MOCK_CAPABILITIES` (`capabilities.py:105`) = KFF без сейвов. Те же активные правила, что у
  боевого источника.

**Сдвиг календаря (`backend/apps/providers/stand_calendar.py`)**
- `shift_delta` (`:26`) считается от ближайшего матча со статусом ≠ `finished`, то есть от тура
  23. `shift_matches`/`shift_details` двигают весь календарь одной дельтой. Статусы и счёт они
  **не трогают**.

**Ingest (`backend/apps/ingest/`)**
- `upsert_match_with_changes` (`mappers.py:244`) пишет `status/minute/half/live_phase/score`
  из DTO и возвращает `status_before`. По нему уходят пуши «матч начался/закончился»
  (`MatchChanges`, `:53`).
- `apply_match_details` (`mappers.py:526`): сначала состав, потом события через
  `update_or_create` по ключу `(match, event_type, minute, player)`. **Событие, которого нет в
  новом DTO, остаётся в базе.** Правка минуты даёт дубль (`matches/notifications.py:20-25`).
- `sync_live_matches` берёт матчи со статусом live/halftime (`matches/services.py:34`), то есть
  матч должен сначала стать `live` через `sync_matches`. Без live-матчей к источнику не ходит.
- `is_matchday()` (`tasks.py:70`) — есть ли матч с `kickoff_at` сегодня. От него зависит частота
  `sync_matches` и `sync_standings`.

**Матчи (`backend/apps/matches/`)**
- `Match.Status`: scheduled/live/halftime/finished/postponed/technical_defeat; поля
  `minute/half/live_phase` (`models.py:42-45`).
- `MatchEvent.is_voided/voided_reason` (`models.py:188-191`): отменённое событие помечается, а
  не удаляется. В счёт и в очки оно не идёт (`ingest/aggregation.py:73`,
  `monitoring/independent_scoring.py:130`), клиенту отдаётся (`matches/serializers.py:20`).
  **Кто ставит флаг:** никто. Ingest его не выставляет (`notifications.py:28`), админки
  `MatchEvent` нет (grep `admin.py` — пусто).
- Пуши: `matches/notifications.py:120` `notify_match_changes_many`. Гол клуба — с ключом по
  счёту, старт, конец, составы — «по моим матчам».

**Фэнтези (`backend/apps/fantasy/`)**
- `schedule.round_deadline` (`schedule.py:67`): дедлайн = первый **ещё не начавшийся** матч тура
  минус `DEADLINE_LEAD`. Когда у тура все матчи в прошлом, дедлайна нет и тур не заводится.
- `lock_due_rounds` (`schedule.py:128`) двигает дедлайн вслед за календарём и замораживает
  составы.
- `derive_status` (`recalculation.py:485`): live → provisional по матчам; `final` ставит только
  человек (admin `finalize_rounds`). `postponed_gap()` (`:46`) = `QFL_FANTASY_POSTPONED_GAP_DAYS`.
- Пересчёт идемпотентен (`recalculate_round`, `:82`), корректировки — `adjustments.py`,
  `apply_adjustments` (`recalculation.py:129`).
- Трансферы, фишки, мини-лиги, битва клубов, уровни: `transfers.py`, `leagues.py`, `battle.py`,
  `levels.py` есть. Для теста отдельной работы не требуют.

**Мониторинг (`backend/apps/monitoring/`)**
- `independent_scoring.py`: независимый расчёт очков; `fantasy_audit.py` — сверка движка с ним
  раз в 15 мин, алерт в Telegram. `queue.py` — зонд задержки Celery.

**Окружение стенда**
- `.env.prod.example`: `QFL_DATA_PROVIDER=mock`, медиа-рубильники `false`,
  `QFL_MOCK_MEDIA_BASE_URL=` пуст, `QFL_SMS_PROVIDER=console` (prod-гард не пускает),
  `QFL_APPLE_CLIENT_IDS=` пуст, `QFL_TELEGRAM_PLATFORMS=android`.
- Prod-хранилище — S3 (SeaweedFS, `config/settings/prod.py:48`). Медиа стенда локально лежит в
  `backend/media/mock/` вне git (`stand_media.py:10-44`), в бакет VPS его надо положить
  отдельно.

**Мобильный клиент**
- Адрес API зашивается при сборке: `--dart-define=QFL_API_BASE_URL`. Исключений ATS/cleartext в
  `Info.plist`/`AndroidManifest` нет (grep пусто), то есть на устройстве нужен HTTPS.
  Альтернатива — добавить исключение для IP в сборку теста.
- Sentry включается через `--dart-define=SENTRY_DSN=… SENTRY_ENVIRONMENT=…`, при пустом DSN тихо
  выключен.
- Firebase-конфиги (`android/app/google-services.json`, `ios/Runner/GoogleService-Info.plist`)
  лежат на диске и в git не отслеживаются. iOS-конфиг выпущен под `kz.qfl.qfl`.

## Матрица платформ

| Аспект | backend | Android | iOS |
|---|---|---|---|
| Идущий матч | статус/минута/события из провайдера | опрос 30 с, оверлей live | так же |
| Вход | `auth/apple/`, telegram, телефон — все есть (`accounts/urls.py:28`) | телефон + Telegram (`QFL_TELEGRAM_PLATFORMS`) | **только телефон**: кнопки Apple нет (`sign_in_screen.dart:27`), пакета `sign_in_with_apple` нет в `pubspec.yaml` |
| Идентификатор | — | `applicationId kz.qfl.qfl` (`android/app/build.gradle.kts:32`), release подписан debug-ключом (`:49`) | `kz.qfl.qfl` (`project.pbxproj:393,575,598`), `DEVELOPMENT_TEAM` не задан, `aps-environment=development` |
| Пуши | FCM (`QFL_PUSH_PROVIDER=fcm`) | google-services.json под `kz.qfl.qfl` | нужен APNs-ключ Team ID друга + Firebase-приложение под `kz.qfl.qfl.beta` |
| Sentry | `config/sentry.py` | dart-define | dart-define |

## Webview-бриджи
Нет — нативное Flutter-приложение.

## Зоны риска

1. **Туры 1–2 «уже сыграны» в фикстуре.** Чтобы их проиграть, стенд должен загрузить их как
   `scheduled`: без счёта, без событий, с будущим `kickoff_at`. Текущий `--fresh` такого не умеет
   (`stand_calendar.py:35-42` якорится на тур 23). Если загрузить по рецепту `seed-stand`,
   `seed_fantasy_rivals --played-round 1 2` разыграет эти туры заранее.
2. **Гард DEBUG** (`seed_mock.py:120`, `seed_fantasy_rivals.py:357`): на VPS под
   `settings.prod` сдвиг календаря и соперники запрещены. Нужно решение: отдельный флаг стенда
   или запуск команд с dev-настройками. Риск — открыть сдвиг календаря для боя.
3. **События не удаляются** (`mappers.py:568-614`). Проигрыватель, который отдаёт события
   нарастающим итогом, с этим совместим. Сценарий «отменённый VAR» — нет: ни ingest, ни
   админка не умеют ставить `is_voided`. Нужен либо инструмент (admin-action / команда), либо
   решение заказчика, иначе этот пункт сценария не проверить.
4. **Статус матча ведёт провайдер.** Если `get_matches` проигрывателя не отдаст `live`,
   `sync_live_matches` матч не увидит (`tasks.py:217`). Окно `sync_matches` ±3 ч и шаг 5 мин
   задают задержку старта до 5 мин. На ускоренном времени её стоит учесть или дёргать
   синк чаще.
5. **Ускорение и пересчёт.** Пересчёт идёт раз в 5 мин, `postponed_gap` считается в днях,
   дедлайн — `DEADLINE_LEAD` от старта. При множителе ×N виртуальные 90 минут проходят за
   90/N реальных, и частоты beat могут не успевать за матчем. Пуши и сверка при этом
   отработают с запаздыванием.
6. **Минута матча.** В DTO есть `minute/half/live_phase`, в фикстуре у матча их нет. Минуту,
   перерыв и добавленное время (максимальная минута события 99) проигрыватель должен вычислять
   сам.
7. **VPS e2-micro 1 ГБ:** `web` остановлен, `manage.py` гоняется с `--skip-checks` из-за
   заглушки SMS (память `test-vps-gcp`). Нагрузку тура (live 30 с + пересчёт) стоит прогнать
   на стенде без тестеров.
8. **Вход на iOS не реализован в клиенте.** Решение 2026-10-06 «Sign in with Apple на iOS»
   требует клиентской работы: пакет, entitlement `com.apple.developer.applesignin`, кнопка по
   `apple_sign_in_enabled`. Плюс `QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta` на сервере. Поле номера
   на экране без SMS-провайдера — тупик для тестера. Варианты: тестовые коды
   (`QFL_SMS_TEST_CODES_PROD`) или скрыть поле.
9. **HTTPS:** без домена `qflkz.eu.org` iOS ATS и Android 9+ не пустят на `http://IP`. Это
   разрешается исключением в тестовой сборке либо ждёт этапа с Cloudflare.
10. **Медиа (§11):** на стенде показывать можно, но стенд не должен стать публичным.
    `seed-mock-media` затирает собранное вручную (память `stand-media-keep`).

## Кандидаты на переиспользование

- `DataProvider` + `factory.PROVIDERS`: проигрыватель регистрируется третьим кодом (например
  `replay`), ingest и пересчёт не меняются. Шов для подмены данных — конструктор `MockProvider`.
- `load_fixtures()`: протоколы туров 1–2 (составы, события с минутами) — сырьё для повтора.
- `stand_calendar.shift_matches/shift_details`: та же механика «весь календарь одной дельтой»,
  ей нужен другой якорь (тур 1).
- `apply_match_details` / `upsert_match_with_changes` + `MatchChanges`: пуши «начался / гол /
  закончился» сработают сами, если провайдер отдаёт нарастающий протокол.
- `sync_live_matches`, `lock_fantasy_round`, `recalculate_active_rounds`: расписание уже в БД,
  при ускорении меняются только интервалы.
- Admin `finalize_rounds`, `FantasyPointsAdjustment` + `cancel_adjustments`: фиксация `final` и
  ручная корректировка из сценария.
- `scripts/verify_fantasy_round.py` (`HAND_ANCHORS` туров 1–2) и `monitoring/fantasy_audit.py`:
  ручная и автоматическая сверка очков после прогона. Якорь стоит ровно на проигрываемых турах.
- Mobile: `LiveRefreshTicker`/`pollLiveMatches`, `applyLiveOverlay`, `match_timeline.dart`
  (`is_voided` уже приходит в контракте). Клиент ничего не знает о повторе, менять его под
  проигрыватель не нужно.
- `.claude/tasks/QFL-W8/TEST-PLAN.md`: рецепт входа без SMS и сброса лимитов для прогонов на
  устройствах.
