# Deps audit — QFL-W12, этап 6 «Вход через Telegram»

База сравнения: рабочее дерево vs `cac94c8`.

## Область диффа

Манифест: `mobile/pubspec.yaml` + `mobile/pubspec.lock`. Плюс нативная обвязка без
Dart-зависимостей: `mobile/android/app/src/main/AndroidManifest.xml` (intent-filter на
`qfl://telegram-login`), `mobile/ios/Podfile` (новый — CocoaPods-boilerplate из-за
`use_frameworks!`, нужен, т.к. плагин с нативным кодом появился впервые в проекте; сам
Podfile ничего не декларирует сверх стандартного `flutter_install_all_ios_pods`),
`mobile/ios/Flutter/{Debug,Release}.xcconfig` (подключение Pods-конфигов — тоже
CocoaPods-boilerplate, не решение о зависимости).

Единственная новая запись в манифесте: `telegram_login: ^1.2.1` в `dependencies`
(`mobile/pubspec.yaml:105`). В `pubspec.lock` она единственная новая строка
(`dependency: "direct main"`, sha256 `53cef4…`) — никаких новых транзитивных Dart-пакетов
лок не принёс: `equatable` и `plugin_platform_interface`, которые тянет сам плагин, уже
были в лок-файле как transitive (проверено — `mobile/pubspec.lock:268` и `:799`,
версии совместимы, апгрейда нет). Раскладку и пакетный менеджер брал из
`.claude/pipeline.config.md` (pub, mobile — единственный Flutter-воркспейс, каталога
версий в монорепо для pub нет — правило неприменимо).

## Перепроверенные факты (все подтвердились)

- pub.dev, живой листинг: версия 1.2.1, публикация ~5 месяцев назад (согласуется с
  заявленным 2026-04-27 относительно текущей даты 2026-09-26), издатель `khode.io`
  (verified publisher), лицензия MIT, 150 pub points, 2.26k загрузок/30 дней, 5 лайков.
- `~/.pub-cache/hosted/pub.dev/telegram_login-1.2.1/android/build.gradle.kts`: `minSdk = 24`,
  `dependencies { implementation("io.khode:telegram-login-sdk:1.0.0") }` — нативный Maven-
  артефакт от того же издателя, подтверждено напрямую из кэша пакета, не по памяти.
- `~/.pub-cache/.../ios/telegram_login.podspec`: `s.platform = :ios, '15.0'`,
  `s.framework = 'AuthenticationServices'` — ASWebAuthenticationSession, системный
  фреймворк, сторонних pod-зависимостей нет.
- Проектный минимум действительно совпадает с требованиями пакета:
  `mobile/android/app/build.gradle.kts` не переопределяет `minSdk`, берёт
  `flutter.minSdkVersion`, а у Flutter 3.47.2 (`FlutterExtension.kt:26`) это `24` —
  ровно как требует плагин, потолок проекта не поднимается. iOS:
  `project.pbxproj` уже держит `IPHONEOS_DEPLOYMENT_TARGET = 15.0` на всех конфигурациях —
  тоже без изменений.

## Эквивалент в репо

Не найден. `url_launcher` (1 call-site, `mobile/lib/core/widgets/external_link_button.dart`)
— это открытие внешней ссылки без обратного канала, не OAuth-поток с получением токена.
Apple Sign-In на мобильном пока не реализован нативно: в `mobile/lib` есть только
сгенерированные DTO-модели `api/models/apple_sign_in.dart` под будущий контракт, кнопки
и провайдера входа через Apple нет (`sign_in_screen.dart` явно объясняет, что кнопки
Apple нет до Apple Developer ID, гейт `accounts.W001`). Второй библиотеки дат/строк/форм
или второго OAuth-плагина рядом нет.

## Импортируется

Да, прямо: `mobile/lib/features/auth/telegram_auth.dart:3`
(`import 'package:telegram_login/telegram_login.dart'`), единственный call-site, за
интерфейсом `TelegramAuth`/`PluginTelegramAuth`. Используется тестами через двойник
(`mobile/test/features/auth/sign_in_telegram_test.dart`), в проде — из
`telegramAuthProvider`. Косвенных путей проверять не пришлось — импорт прямой и живой.

## Раздел манифеста

Верный: `dependencies`, не `dev_dependencies` — пакет используется в рантайме экрана
входа, не только в сборке/тестах.

## Секрет бота

Отдельно проверил довод «самодельный поток положил бы секрет бота в клиент»: в
`mobile/lib/features/auth/telegram_auth.dart` `TelegramLoginConfiguration` получает
только `clientId`, `redirectUri`, `scopes` — секрета там нет. Само обоснование живёт
в `backend/apps/accounts/telegram.py:9-13` (серверу секрет не нужен — токен уже подписан
Telegram, аудит текста самого решения — вне области deps-audit, это код, не зависимость).

## Находки

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---|---|---|---|
| 1 | `telegram_login: ^1.2.1` в `mobile/pubspec.yaml` | Единственная запись без объясняющего комментария — во всех предыдущих неделях (`share_plus`, `firebase_analytics`, `sentry_flutter`, `flutter_secure_storage`, `flutter_timezone`, …) над списком `dependencies` есть блок с версией/датой/издателем/обоснованием по §11; для `telegram_login` такого блока нет, обоснование существует только в чате/STAGES, не в манифесте | Добавить абзац в `mobile/pubspec.yaml` перед `dependencies:` по образцу существующих — версия 1.2.1 (2026-04-27, khode.io, MIT), нативный SDK на Android/iOS, довод про Basic-авторизацию секретом бота | Low |
| 2 | `io.khode:telegram-login-sdk:1.0.0` (транзитивный Android, через плагин) | Издатель тот же, что публикует Flutter-обёртку, пакет заявлен как переиздание протокола Telegram Login на Maven Central под собственным namespace `io.khode`, а не `org.telegram`/официальным — не смог независимо подтвердить происхождение (Maven Central отдал 403 на прямой запрос), при 5 лайках и одном мейнтейнере это тонкая точка отказа для входного канала аутентификации | Не блокирует — само по себе не находка деps-audit (пакет использован по назначению, раздел верный), но стоит зафиксировать как риск сопровождения для pro-review/DoD: при обновлении/снятии пакета с pub.dev понадобится план отхода | Info |
| 3 | Вес сборки после добавления нативного Android SDK не переизмерен | Release-сборка Android сейчас падает по независимой причине (`GeneratedPluginRegistrant`/`integration_test` — известно, не находка этого этапа), поэтому `flutter build apk --analyze-size` в этом проходе не выполним | Переизмерить `assets`/`res`-дельту, когда release-сборка Android будет чинена (не в рамках этого этапа) | Info |

## Итог

Добавлена 1 зависимость (`telegram_login: ^1.2.1`), оправдана по существу (нативный
OAuth-поток с системным фреймворком на iOS и подтверждённым Maven-SDK на Android,
эквивалента в репо нет, импортируется, раздел манифеста верный, minSdk/iOS-таргет
проекта не поднимает); один процедурный пробел — отсутствует обычный для этого
pubspec.yaml объясняющий комментарий над зависимостью (severity Low); дельта веса
бандла не измерена в этом проходе (Android release-сборка недоступна по независимой
причине).
