# deps-audit — QFL-W7, этап 6 (пуши: приём, тихие часы)

База сравнения: `395efa2` (конец этапа 5) → рабочее дерево этапа 6.

## Область диффа

- `mobile/pubspec.yaml`: +3 рантайм-зависимости — `firebase_core: ^4.14.0`, `firebase_messaging: ^16.6.0`, `flutter_timezone: ^5.1.0`.
- `mobile/pubspec.lock`: +72 строки (транзитивные пакеты).
- `mobile/android/settings.gradle.kts` — объявление плагина `com.google.gms.google-services` 4.4.4 (`apply false`).
- `mobile/android/app/build.gradle.kts` — условное применение плагина: `if (file("google-services.json").exists())`.
- `mobile/ios/Runner.xcworkspace/xcshareddata/swiftpm/Package.resolved` — новый **неотслеживаемый** файл (SPM lock, 13 pin'ов, включая `firebase-ios-sdk` 12.18.0).
- Новых бинарных ассетов нет (`git status` / diff-stat по `android/app/src`, `ios/Runner`, `assets/` — только `Info.plist`, `Main.storyboard`, `Runner.entitlements`, всё текстовое конфигурирование push-capability).

## Проверка каждой зависимости

**`firebase_core` + `firebase_messaging`**
- Импортируются реально: единственная точка входа — `mobile/lib/core/push/firebase_push_messaging.dart` (`Firebase.initializeApp()`, `FirebaseMessaging.instance`, `onMessage`/`onMessageOpenedApp`/`getInitialMessage`/`onTokenRefresh`) — 1 файл, полное покрытие API канала.
- Версии — актуальный `latest` на pub.dev на момент проверки (проверено `curl https://pub.dev/api/packages/firebase_core` / `firebase_messaging`), даты релиза версий из комментария подтверждены точно через `/versions/<v>`: `firebase_core@4.14.0` → 2026-08-24, `firebase_messaging@16.6.0` → 2026-08-24. Комментарий в pubspec.yaml не соврал.
- Эквивалента в репо нет: до этапа 6 в проекте не было ни одного канала пушей и ни одной обёртки над платформенным push-SDK.
- Раздел манифеста верный (`dependencies`, не `dev_dependencies`) — обе используются в рантайме мобильного клиента, не только в сборке.
- Дублей CocoaPods/SPM нет: `ios/Podfile` в проекте отсутствует — iOS-нативные пакеты идут только через SPM, второго менеджера зависимостей, который тянул бы вторую копию Firebase iOS SDK, нет.
- `google-services.json` / `GoogleService-Info.plist` не коммитятся — уже в `.gitignore` (диф `.gitignore` этого этапа добавляет обе строки), согласовано с §11. Gradle-плагин применяется условно (`build.gradle.kts`) — сборка у тех, кому конфиг не выдан, не падает; это соответствует правилу «не коммитить секреты провайдера» и не ломает CI.

**`flutter_timezone`**
- Импортируется в `mobile/lib/core/push/device_environment.dart` (`FlutterTimezone.getLocalTimezone()`), с обработкой трёх исключений платформенного канала (`PlatformException`, `MissingPluginException`, `ArgumentError`) — обоснование в коде совпадает с обоснованием в pubspec-комментарии (пакет реально бросает `ArgumentError` в тестовом окружении, а не `PlatformException`, как и написано).
- Версия подтверждена: `flutter_timezone@5.1.0` — `latest` на pub.dev, дата релиза 2026-05-28 — совпадает с комментарием день в день.
- Эквивалента в репо нет: единственный существующий тайм-обработчик — `lib/core/time/league_time.dart` — резолвит **фиксированную** зону лиги (`/config/.timezone`, серверное значение), а не зону устройства; это разные задачи, не дублирование.
- Смежная, но не идентичная зависимость — версия приложения — сознательно решена БЕЗ пакета: `AppConfig.appVersion` — константа сборки, а `package_info_plus` явно отвергнут в комментарии `lib/core/config/app_config.dart` со ссылкой на §11 («не добавлять зависимость там, где хватает своего») и застрахован тестом `test/core/config/app_version_test.dart` (сверяет константу с `pubspec.yaml`). Обоснование честное и проверяемое — не находка.

## `pubspec.lock` — что приехало транзитивно

`_flutterfire_internals`, `equatable`, `firebase_core_platform_interface`, `firebase_core_web`, `firebase_messaging_platform_interface`, `firebase_messaging_web` — всё это стандартные прямые транзитивные зависимости `firebase_core`/`firebase_messaging` (platform-interface + web-реализация по стандартной схеме federated-плагинов FlutterFire). Дублей фреймворка нет, разъехавшихся версий одного пакета — нет.

## Вес

Из отчёта этапа (замер сделан с конфигурацией Firebase на месте — `google_app_id`/`gcm_defaultSenderId` в `resources.arsc` APK):
- `main.dart.js`: 3 896 873 → 3 963 390 Б (**+66 517, +1,7 %**).
- APK arm64: 23 375 947 → 23 778 063 Б (**+402 116, +1,7 %**).

Числа согласуются с базлайном W6/этапа 1 этой недели (`checks/stage-1-metrics-baseline.md`, `QFL-W6/checks/final-metrics-guard.md:97`) — база сравнения не подменена. Прогноз `FEATURE-MAP.md` (R12: «самая тяжёлая зависимость») не подтвердился — вклад втрое ниже, чем закладывалось на риск.

## Находка

**`Package.resolved` (SPM lock) не добавлен в git.** Файл `mobile/ios/Runner.xcworkspace/xcshareddata/swiftpm/Package.resolved` появился как побочный эффект первого `pod`-less разрешения Firebase iOS SDK через Swift Package Manager, но лежит в рабочем дереве непрослеженным (`git status` → `??`), и ни один паттерн `.gitignore` его не исключает (`git check-ignore` — пусто; `.swiftpm/` в корневом `.gitignore` не совпадает с путём внутри `xcworkspace`). Это ровно такой же lock-файл по назначению, как `pubspec.lock` (который проект дисциплинированно коммитит и от которого требует явного пина версий) — фиксирует 13 pin'ов, включая `firebase-ios-sdk` на `12.18.0`. Без коммита каждый следующий разработчик и CI разрешают SPM-графа заново и могут получить другую минорную/патч-версию Firebase iOS SDK, чем та, что тестировалась на этом этапе — расхождение версий одной и той же зависимости между машинами, тот самый риск, который каталоги версий в проекте как раз призваны исключать.

## Отчёт

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---------------|------------|-------------------------------|----------|
| 1 | `ios/Runner.xcworkspace/xcshareddata/swiftpm/Package.resolved` | Новый lock-файл SPM не закоммичен (untracked, не в `.gitignore`) — резолюция версий Firebase iOS SDK не зафиксирована для CI/других машин | `git add` и закоммитить вместе с этапом, как `pubspec.lock` | Medium |

**Итог:** добавлено 3 рантайм-зависимости, все 3 оправданы и реально используются (по 1 файлу-потребителю каждая); версии свежие (латест на pub.dev, даты релиза в комментарии подтверждены точно); эквивалентов в репо не найдено; раздел манифеста верный; дублей фреймворка/версий нет; новых бинарных ассетов нет; дельта веса — `main.dart.js` +66 517 Б (+1,7 %), APK arm64 +402 116 Б (+1,7 %), измерена и согласована с базлайном. Единственная находка — не архитектурная, а гигиеническая: SPM lock-файл не в git (Medium).
