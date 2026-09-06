# Dead code — QFL-W7, этап 9

База сравнения: `git diff 7cddb61` (7cddb61 = HEAD) → рабочее дерево (uncommitted, этап 9 ещё не закоммичен).

Диф этапа шире заявленного шва (аналитика/пуши), но по инструкции проверялись:
1) сироты от удаления `push_analytics.dart` / `pushAnalyticsProvider` / `RecordingPushAnalytics` / переезда `Firebase.initializeApp()`;
2) мёртвый код среди добавленного в `core/analytics/`, `core/firebase/`, `core/update/`, `core/monitoring/`, `test/support/fake_analytics.dart`.

## Итог

**0 удалить / 0 под вопросом.**

Осиротевших символов, файлов, ключей ARB и мёртвого кода среди добавленного не найдено.

## Проверено (сироты от замены)

| # | Что | Где было | Проверка | Результат |
|---|-----|----------|----------|-----------|
| 1 | `PushAnalytics` (interface) | `mobile/lib/core/push/push_analytics.dart` (удалён) | `grep -rn "PushAnalytics" mobile/ --include="*.dart"` — 0 совпадений во всём mobile/ | чисто |
| 2 | `SilentPushAnalytics` | там же | тот же grep | чисто |
| 3 | `pushAnalyticsProvider` | `push_providers.dart` (удалён вместе с импортом) | тот же grep | чисто |
| 4 | `RecordingPushAnalytics` | `test/support/fake_push.dart` (удалён) | тот же grep | чисто |
| 5 | `Firebase.initializeApp()` в `firebase_push_messaging.dart` | заменено на `ensureFirebaseApp()` | `grep -n "Firebase.initializeApp" mobile/lib` — единственный вызов теперь в `core/firebase/firebase_app.dart`, старый `kIsWeb`/`try-catch` блок в `firebase_push_messaging.dart` целиком заменён вызовом `ensureFirebaseApp()`, недостижимого хвоста после `if` не осталось (дочитан весь метод `configure()`) | чисто |

## Проверено (новое — `core/analytics/`, `core/firebase/`, `core/update/`, `core/monitoring/`, `fake_analytics.dart`)

| # | Символ | Проверка вызова из продуктового кода | Результат |
|---|--------|---------------------------------------|-----------|
| 1 | `Analytics` / `SilentAnalytics` | `SilentAnalytics` — заглушка на случай отсутствия провайдера в тестах; интерфейс `Analytics` реализован `FirebaseAnalyticsSender` (прод) и `FakeAnalytics` (тесты) | живое (интерфейс с ровно двумя реализациями, обе используются) |
| 2 | `analyticsProvider` | читается в `app.dart`, `session_providers.dart`, `settings_providers.dart`, `my_team_providers.dart`, `squad_draft_providers.dart`, `leagues_providers.dart`, `points_screen.dart`, `push_controller.dart`, `share_providers.dart` | живое |
| 3 | Все 15 фабрик `AnalyticsEvent.*` (`appOpen`, `onboardingCompleted`, `languageSelected`, `registrationCompleted`, `squadCreated`, `squadSaved`, `transferMade`, `captainChanged`, `chipUsed`, `leagueCreated`, `leagueJoined`, `inviteShared`, `pointsScreenOpened`, `pushReceived`, `pushOpened`) | у каждой найден вызов из lib-кода (не только из теста) — см. таблицу вызовов ниже | живое, все 15 подключены |
| 4 | `FirebaseAnalyticsSender` | единственная реализация `Analytics`, отдаваемая `analyticsProvider` в проде | живое |
| 5 | `ensureFirebaseApp()` | вызывается из `firebase_push_messaging.dart:24` и `firebase_analytics_sender.dart:29` — ровно тот общий шов, ради которого заведён `core/firebase/` | живое |
| 6 | `UpdateGate` | подключён в `app.dart` (`builder: (context, child) => UpdateGate(child: PushHost(...))`) | живое |
| 7 | `updateRequiredProvider`, `storeUrlProvider` | читаются из `UpdateGate`/`UpdateRequiredScreen` соответственно | живое |
| 8 | `UpdateRequiredScreen` | инстанцируется в `update_gate.dart` | живое |
| 9 | `isUpdateRequired` / `_parse` | вызывается из `update_providers.dart`, покрыт `test/core/update/version_compare_test.dart` | живое |
| 10 | `runWithSentry` | оборачивает `runApp(...)` в `main.dart` | живое |
| 11 | `scrubEvent` | подключён как `SentryFlutter.init(options.beforeSend = ...)` в `app_sentry.dart`, публичен ради `sentry_scrub_test.dart` (докстрока это объясняет) | живое |
| 12 | `isSecretKey`, `scrubSecrets`, `secretMask`, `secretKeys`, `secretKeyParts` | все используются внутри `scrubEvent`/`_scrubCrumb`/`_scrubStrings` в `app_sentry.dart` | живое |
| 13 | `FakeAnalytics` (`test/support/fake_analytics.dart`) | импортируется в 11 тестовых файлах (`session_test`, `push_host_test`, `push_controller_test`, `language_test`, `leagues_test`, `points_screen_test`, `player_pick_test`, `squad_edit_test`, `my_team_test`, `share_flow_test`, `transfers_and_chips_test`); `analyticsProvider` переопределяется в `app_harness.dart` (общий харнесс) и напрямую в двух тестах | живое |
| 14 | `ShareSurface`, `LeagueJoinSource` (enums в `analytics_event.dart`) | `ShareSurface` передаётся из `squad_share_button.dart`, `round_share_button.dart`, `league_card.dart`; `LeagueJoinSource` передаётся из `join_league_screen.dart` в `joinLeague(code, via: ...)` | живое |

### Вызовы `AnalyticsEvent.*` из lib (не тестов)

`appOpen` → `app.dart`; `onboardingCompleted`/`languageSelected` → `settings_providers.dart`; `registrationCompleted` → `session_providers.dart`; `squadCreated`/`chipUsed` → `my_team_providers.dart`; `squadSaved`/`transferMade`/`captainChanged` → `squad_draft_providers.dart`; `leagueCreated`/`leagueJoined` → `leagues_providers.dart`; `inviteShared` → `share_service.dart`; `pointsScreenOpened` → `points_screen.dart`; `pushReceived`/`pushOpened` → `push_controller.dart`.

## Сопутствующие изменения (проверены на согласованность, не дали сирот)

- `.env.example`, `backend/config/settings/base.py`, `backend/config/api_views.py`, `docs/openapi.yaml`, `mobile/lib/api/models/config.dart` — новые поля `store_url_ios`/`store_url_android` добавлены синхронно бэкенд↔контракт↔клиент, покрыты `backend/tests/test_api_reference.py`.
- `share_service.dart`/`share_providers.dart`/`round_share_button.dart`/`squad_share_button.dart`/`league_card.dart`/`join_league_screen.dart`/`leagues_providers.dart` — сигнатуры `shareImage`/`shareText`/`joinLeague` расширены обязательными `surface`/`via`; все call site обновлены, недостающих аргументов нет.
- `mobile/lib/l10n/arb/app_{ru,kk,en}.arb` — 3 новых ключа (`updateRequiredTitle`, `updateRequiredBody`, `updateRequiredAction`) все используются в `update_required_screen.dart`; ключи удалённого `push_analytics.dart` там и не были (файл не рисовал строк — см. `checks/stage-6-i18n-sweep.md:18`).
- `pubspec.yaml` — новые зависимости `firebase_analytics`, `sentry_flutter` используются (`firebase_analytics_sender.dart`, `app_sentry.dart`, плюс тесты) — не в счёт этого отчёта (это зона `deps-audit`), но проверено попутно.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- Упоминания `push_analytics.dart` / `PushAnalytics` / `SilentPushAnalytics` в `.claude/tasks/QFL-W7/STAGES.md` (журнал этапов 6 и 9) и в `.claude/tasks/QFL-W7/checks/stage-6-i18n-sweep.md` — это исторические записи о прошлых этапах, не код; удалять их значило бы стирать журнал принятых решений.
- `SilentAnalytics` в `core/analytics/analytics.dart` — не вызывается из прод-провайдера напрямую (`analyticsProvider` отдаёт `FirebaseAnalyticsSender`), но это симметричный аналог `SilentPushAnalytics`-заглушки для будущих сборок/окружений без Firebase (доктрока называет три поверхности: сборка без `google-services.json`, web, тесты) — часть публичного контракта модуля, а не мёртвый код.
- `attachViewHierarchy` в `app_sentry.dart` упомянут только в комментарии (не включается сознательно) — это документирующий комментарий о том, чего НЕТ в коде, не мёртвый код.
