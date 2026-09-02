# QFL-W6, этап 2 — deps-audit

База сравнения: `84a9908` (закоммиченный этап 1) → рабочее дерево (незакоммиченный `mobile/pubspec.yaml` + `mobile/pubspec.lock`).

## Диф манифеста

`mobile/pubspec.yaml`: добавлена ровно одна прямая зависимость в раздел `dependencies:`

```
flutter_secure_storage: ^10.3.1
```

`mobile/pubspec.lock`: `flutter_secure_storage 10.3.1` (`direct main`) + пять транзитивных пакетов федеративного плагина —
`flutter_secure_storage_darwin 0.3.2`, `flutter_secure_storage_linux 3.0.2`,
`flutter_secure_storage_platform_interface 2.0.3`, `flutter_secure_storage_web 2.1.1`,
`flutter_secure_storage_windows 4.2.2` — и далее по цепочке `_windows` два транзитивных пакета
чужого монорепо `win32 6.4.0` и `ffi_leak_tracker 0.1.2` (это deps самого `win32`, а не
`flutter_secure_storage`; для Android/iOS/web-таргетов проекта в бинарник не попадают —
подтверждается ниже измеренным весом).

## 1. Оправданность (§11: не решается ли 20 строками)

Обоснована. Задача — пережить перезапуск пары JWT с 90-дневным `refresh` (`config/settings/base.py`).
Хранение секрета в Keychain (iOS) и Android Keystore доступно только через платформенный канал —
своими силами это не 20 строк на два нативных SDK. Комментарий в `pubspec.yaml:32-41` и
`STAGES.md:123-128` совпадают дословно с фактами кода.

`mobile/lib/core/auth/token_store.dart` подтверждает мотивацию: явно противопоставлен
`SettingsStore` (обёртка над `shared_preferences`, `lib/core/settings/settings_store.dart`) — тот
не шифрует, комментарий в `token_store.dart:6-9` называет причину развода в лоб (SharedPreferences
на Android уезжает в бэкап открытым текстом).

## 2. Эквивалент в репо

Не найден. `shared_preferences: ^2.5.5` — единственное существующее локальное хранилище
(`lib/core/settings/settings_store.dart`, `lib/main.dart:16`), оно не шифрует и используется только
для языка — не эквивалент задаче (незашифрованное хранилище 90-дневного refresh-токена — это
регресс безопасности, а не альтернативная реализация). Других пакетов secure storage / hive /
sembast / keychain-обёрток в `pubspec.yaml` нет (grep по манифесту — 0 совпадений).

## 3. Импортируется ли

Да, не сирота. Единственная точка импорта пакета — `lib/core/auth/token_store.dart:2`.
Дальше `TokenStore` реально проведён по цепочке потребления:
`lib/main.dart:21` (`TokenStore.open()`) → `lib/core/auth/session_providers.dart:10`
(`tokenStoreProvider`) → `lib/core/api/api_client.dart:16,36` и
`lib/core/api/interceptors/auth_interceptor.dart:33` (интерсептор читает пару на каждом защищённом
запросе) — плюс тестовые обвязки (`test/support/app_harness.dart`,
`test/core/api/auth_interceptor_test.dart`, `test/core/auth/token_store_test.dart`,
`test/core/auth/session_test.dart`). Это не заведённый и забытый ключ.

## 4. Раздел манифеста

Верный. Пакет читается/пишется в рантайме на каждом запуске (`main.dart:21`) и на каждом защищённом
запросе (интерсептор) — прямая зависимость `dependencies:`, не `dev_dependencies:`. Диф это и
показывает (строка вставлена в блок `dependencies`, а не в блок `dev_dependencies` ниже по файлу).

## 5. Версия — каталог/пин монорепо

В `mobile/` нет каталога версий (не multi-package workspace, обычный Flutter-app), поэтому
применимо только «стиль манифеста» — caret-диапазон `^X.Y.Z`, как у всех соседей
(`flutter_riverpod: ^3.0.0`, `go_router: ^18.0.0`, `url_launcher: ^6.3.2`). Совпадает. Разъехавшихся
копий одного пакета нет — это единственное приложение, второй копии рантайма быть не может.

### Проверка факта про compileSdk (заявлено в решении kickoff, не принято на слово)

Скачаны оба архива с pub.dev API и сверены Android build.gradle:

| | `flutter_secure_storage` android/build.gradle | Flutter stock toolchain |
|---|---|---|
| 10.3.1 (2026-05-27) | `compileSdk = 36`, `minSdkVersion = 23` | `FlutterExtension.kt` (Flutter 3.47.2, установленный локально): `compileSdkVersion = 36` (дефолт) |
| 11.0.0 (2026-08-06) | `compileSdk = 37`, `minSdk = 24` | требует пин `compileSdk` выше дефолта тулчейна |

CHANGELOG 11.0.0 дословно: *«Raised `minSdk` to 24 and `compileSdk` to 37... The legacy AES-CBC
cipher path that supported API 21-22 has been removed»* и по каждому breaking-пункту шифров:
*«Upgrade to v10 first so existing data is migrated»*. Решение STAGES.md о переходе только через
v10 и о том, что мигрировать нечего (проект greenfield) — факт, а не предположение.

`160/160 pub points`, платформы `android/ios/web` (+ windows/linux/macos) подтверждены
`pub.dev/api/packages/flutter_secure_storage/score` — заявленное в решении kickoff тоже факт.

## 6. Транзитивный вес

Измерен командой (не предположение) и зафиксирован в `STAGES.md`:
- release APK arm64 на стоковом тулчейне: +134 612 Б к baseline этапа 1 (+0,61 %).
- `main.dart.js` (web): +37 069 Б (+1,15 %) — web-бэкенд плагина шифрует значение через WebCrypto
  перед записью в `localStorage`.

Транзитивные `win32`/`ffi_leak_tracker`/`flutter_secure_storage_windows`/`_linux` в резолве
`pubspec.lock` присутствуют неизбежно (федеративный плагин с поддержкой Windows/Linux, Pub
резолвит граф целиком независимо от таргетов сборки) — но в измеренный вес Android/web-бинарников
не попали, что и показывают цифры выше. Не находка, а фон, который стоит знать при следующем
измерении веса.

## 7. Дубли фреймворка

Не применимо — пакет не завязан на React/Vue/i18next-подобный рантайм, ветвления Riverpod/Flutter
не создаёт.

## Итог

Добавлено зависимостей: 1 (`flutter_secure_storage`), оправдана: 1 из 1. Раздел манифеста верный,
дублей в репо нет, импортируется и реально используется по всей цепочке (main → provider →
interceptor), версия соответствует стилю проекта, решение "10.x, не 11.x" подтверждено фактически
(compileSdk 36 vs 37, дата релиза, changelog). Вес измерен: APK arm64 +134 612 Б (+0,61 %),
web +37 069 Б (+1,15 %). Находок нет.
