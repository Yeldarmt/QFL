# deps-audit — QFL-closed-test, этап 4

База: HEAD `80a545f` (этап не закоммичен). Отчёт агента сохранён оркестратором: агенту запись `.md` запрещена правилом среды.

## Итог
Прямых зависимостей +1 (`sign_in_with_apple ^8.2.0`), транзитивных +2 (`sign_in_with_apple_platform_interface 2.0.0`, `sign_in_with_apple_web 3.0.0`). Оправдано 1/1. Вес не замерен.

## Проверено
- Использование: `lib/features/auth/apple_auth.dart`, `lib/features/auth/sign_in_screen.dart` (`SignInWithAppleButton`), `test/features/auth/sign_in_apple_test.dart`. Раздел `dependencies` верный.
- Эквивалента в репо нет (`telegram_login` — другой провайдер). Довод «не 20 строк» (Swift-делегат AuthenticationServices, презентация, ошибки) подтверждён.
- pub.dev: 8.2.0 от 2026-08-27, не discontinued; 8.0.0 — 2026-05-04, 8.1.0 — 2026-06-01. Издатель aboutyou.com (verified), MIT.
- Android: плагин minSdk 24 / compileSdk 36 / JVM 17; проект `flutter.minSdkVersion` 24, `compileSdkVersion` 36 (Flutter 3.47.2), jvmTarget 17 — совместимо. Манифест плагина пуст.
- iOS: плагин через SwiftPM (iOS 13.0), проект 15.0. В `Podfile.lock` его нет — ожидаемо.
- `Podfile.lock` — только Flutter и telegram_login, абсолютных путей нет. `Beta.local.xcconfig` в `.gitignore`, `.example` — не секрет.

## Находки
1. [medium] `Podfile.lock` + CocoaPods-интеграция в `project.pbxproj` и `contents.xcworkspacedata` коммитить вместе, иначе сборка telegram_login не воспроизводима. **Оркестратор:** повторный `pod install` — лок и pbxproj побайтно не изменились (md5 до/после); коммитятся этапом, `Pods/` в `.gitignore`.
2. [medium] Переименование `XCLocalSwiftPackageReference` в pbxproj. **Оркестратор:** меняется только комментарий-метка, `relativePath` прежний (`Flutter/ephemeral/Packages/FlutterGeneratedPluginSwiftPackage`); это перезапись xcodeproj-писателем CocoaPods, откат вернётся при следующем `pod install` — оставлено.
3. [low] Вес не замерен — `flutter build apk --target-platform android-arm64 --analyze-size` против базлайна 28 045 396 Б перед PR.
4. [low] Android-код плагина едет в APK без использования (кнопка только на iOS) — отметить в описании PR.
5. [info → починено] Podfile без строки `platform`: `pod install` предупреждал «Automatically assigning platform iOS 15.0». **Оркестратор:** раскомментирован `platform :ios, '15.0'` (`mobile/ios/Podfile:2`), предупреждение ушло. Остаётся одно штатное для шаблона Flutter: Profile использует `Flutter/Release.xcconfig` с `Pods-Runner.release.xcconfig`, CocoaPods просит profile-вариант — содержимое отличается только именем конфигурации, сборки не затрагивает.
