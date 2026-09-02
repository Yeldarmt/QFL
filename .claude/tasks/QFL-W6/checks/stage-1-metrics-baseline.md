# QFL-W6, этап 1 — metrics-baseline

Замер 2026-09-01 на `feature/QFL-W6-fantasy-flutter` = `bcfbea2`, до единого изменения в коде.
Отправная точка для `metrics-guard` в финальных проверках недели.

## Чем меряем

`flutter clean` → `flutter pub get` → `dart run build_runner build --delete-conflicting-outputs`
→ `flutter build web --release` и `flutter build apk --release --target-platform android-arm64`.

Web — тот же рецепт, что на неделе 3 (`QFL-W3/checks/stage-2-metrics-baseline.md`), чтобы числа
были сопоставимы. APK добавлен решением kickoff этого этапа: на неделе 3 Android SDK и Xcode на
машине не стояли и замер был невозможен, сейчас `flutter doctor` чист (Android SDK 36, Xcode 26.6).

## Числа

| Метрика | Байт | Неделя 3 (конец) | Дельта |
|---|---:|---:|---:|
| `main.dart.js` | 3 211 410 | 3 212 034 | **−624 (−0,02 %)** |
| `build/web` без `canvaskit/` | 6 672 722 | ~6 800 000 | ≈ −130 000 |
| `build/web` целиком | 44 524 134 | ~42 600 000 | +1,9 МБ (canvaskit версии SDK) |
| `app-release.apk`, arm64 | 22 125 695 | — (не мерилось) | — |

**Основная метрика — `main.dart.js`**: код приложения, растёт от экранов. `canvaskit` (36+ МБ) от
нашего кода не зависит и в общем размере забивает любой реальный рост.

Окружение: Flutter 3.47.2 (stable, 2026-08-26), Dart 3.13.2, macOS 26.5.2 arm64.

## Главное наблюдение: неделя 5 не стоила клиенту ничего

Неделя 5 добавила в `lib/api/` весь фэнтези-контракт — 37 моделей и 16 методов клиента, — а
`main.dart.js` при этом **уменьшился на 624 байта**. Это не погрешность и не ошибка замера:
сгенерированный код, который никто не импортирует, tree-shaking выбрасывает целиком. Модели
`MyTeam`, `Squad`, `PlayerPrice`, `RoundPoints`, `League` и вся ветка `auth/` сегодня в бандл не
попадают, потому что ни один экран их не читает.

Практический вывод для `metrics-guard` в конце недели: **рост будет двойным** — и от новых
экранов, и от того, что уже написанный слой данных наконец втянется в сборку. Приписывать весь
прирост коду недели 6 нельзя; часть его — отложенная цена контракта недели 5. Если понадобится
разделить, промежуточный замер после этапа 2 (сессия втягивает `auth/`-модели, экранов ещё нет)
даст цену контракта отдельно от цены интерфейса.

## Что содержит замеренная сборка

Пять экранов недели 3 (матчи, тур, матч, таблица/клубы, клуб, игрок, профиль) плюс две заглушки
`ComingSoonView`, тема, Inter одним variable-файлом (876 КБ), ARB на 129 ключей в трёх локалях,
Drift-кеш с WASM для web, Dio с языковым интерцептором. Фэнтези — ноль.

## Известные предупреждения сборки (не находки этапа)

1. `Expected to find fonts for (MaterialIcons, packages/cupertino_icons/CupertinoIcons), but found
   (MaterialIcons)` — воспроизводится и после `flutter clean`, тянется с недели 3. Причина
   разобрана в `QFL-W3/checks/stage-2-metrics-baseline.md`: tree-shaking иконок обходит все классы
   `IconData` из SDK, включая `CupertinoIcons`, шрифт к которому даёт отдельный пакет.
2. `--wasm-dry-run` предупреждения web-сборки — информационные, к размеру отношения не имеют.

## Как повторить замер в конце недели

```
cd mobile
flutter clean && flutter pub get
dart run build_runner build --delete-conflicting-outputs
flutter build web --release
stat -f "%z" build/web/main.dart.js
flutter build apk --release --target-platform android-arm64
ls -l build/app/outputs/flutter-apk/app-release.apk
```
