# Deps audit — QFL-W8, финальный прогон по всей ветке

База сравнения: `git diff d6d44cf...HEAD` (9 коммитов, 94 файла, +8263/-202).

## Область

Манифесты, тронутые за всю задачу (проверено `git diff --name-only` по всем расширениям
`*.lock`, `pubspec*`, `package.json`, `requirements*`, `Podfile`, `build.gradle`, `go.mod`,
`Cargo.toml`):

- `mobile/pubspec.yaml`
- `mobile/pubspec.lock`
- `mobile/.gitignore` (не манифест зависимостей, но в задаче упомянут — см. ниже)

`backend/requirements/*.txt`, `landing/package.json`, `landing/yarn.lock` — **не менялись** нигде
в диапазоне d6d44cf...HEAD. Проверено прямым диффом (`git diff d6d44cf...HEAD -- backend/requirements* landing/package.json landing/yarn.lock` — пусто), а не по журналу этапов.

Новых бинарных файлов (изображения/шрифты/видео) в диапазоне — 0. Проверено по
`git diff --name-status` с фильтром по расширениям и по пути `assets/` — оба пустые.

## Новые зависимости

### 1. `integration_test` (mobile/pubspec.yaml, dev_dependencies)

- Добавлен этапом 7 как `sdk: flutter`, не из pub.dev — своего релизного цикла и версии нет,
  версионируется вместе с Flutter SDK. Раздел манифеста правильный: `dev_dependencies`.
- Независимая проверка импортов (не пересказ stage-7-deps-audit.md): `grep -rn "integration_test\|flutter_driver" mobile/lib/ mobile/test/` — пусто. Импорты `package:integration_test/...`
  и `package:flutter_driver/...` есть только в `mobile/integration_test/player_picker_flow_test.dart`,
  `mobile/integration_test/support/picker_flow.dart` и `mobile/test_driver/integration_test.dart` —
  все три вне `mobile/lib/`, то есть вне графа компиляции релизной сборки.
  Непрямых подключений (analysis_options.yaml, build.yaml, конфиги генераторов) — не найдено.
- Вывод: находка stage-7 подтверждена независимо, не задним числом.

### 2. Транзитивные пакеты в `mobile/pubspec.lock` (+39 строк, 6 новых записей)

Все шесть приехали исключительно вслед за `integration_test`, ни один не добавлен вручную:

| Пакет | dependency | source | Попадает в релизный бандл? |
|---|---|---|---|
| `flutter_driver` | transitive | sdk (flutter) | Нет — не импортируется из `lib/` |
| `fuchsia_remote_debug_protocol` | transitive | sdk (flutter) | Нет — не импортируется из `lib/` |
| `integration_test` | direct dev | sdk (flutter) | Нет — dev-раздел, не импортируется из `lib/` |
| `process` | transitive | hosted, 5.0.6 | Нет — не импортируется из `lib/` |
| `sync_http` | transitive | hosted, 0.3.1 | Нет — не импортируется из `lib/` |
| `webdriver` | transitive | hosted, 3.2.0 | Нет — не импортируется из `lib/` |

Ни один пакет не отмечен `direct main` и ни один не встречается в графе импортов приложения
(`mobile/lib/`). Flutter компилирует релизный бинарник только из кода, достижимого от точки входа
приложения — код, живущий исключительно в `integration_test/` и `test_driver/`, в этот граф не
попадает независимо от того, что он перечислен в едином `pubspec.lock`. Риска раздутия релизного
бандла нет.

### 3. Каталог версий монорепо

В `mobile/pubspec.yaml` нет единого пина/каталога версий (в отличие от backend
`requirements/*.txt`) — версии пакетов задаются каждым напрямую. Для `integration_test` версия
вообще не применима (`sdk: flutter`), разъехавшихся копий одного и того же пакета между
контекстами монорепо не обнаружено — только mobile использует pub.

### 4. Спарклайн формы игрока (этап 6) — пакета графиков нет

`mobile/lib/features/fantasy/widgets/form_sparkline.dart` — собственный `CustomPainter`, что и
заявлено в докстринге файла (`§11 не даёт брать зависимость под задачу, которая решается сорока
строками`). Проверено: в `mobile/pubspec.yaml` и `mobile/pubspec.lock` нет `fl_chart`,
`charts_flutter`, `syncfusion_flutter_charts`, `mp_chart`, `graphic` — ни в прямом, ни в
транзитивном виде. Находка stage-6 подтверждена.

## Новые ассеты

Логотипов клубов, фото игроков, шрифтов, картинок — 0 новых файлов за всю задачу
(`git diff d6d44cf...HEAD --name-status` по расширениям png/jpg/jpeg/svg/gif/webp/ttf/otf/woff/mp4/mov
и по пути `assets/` — оба пустые). §11 не нарушено.

## `mobile/.gitignore` (+4 строки)

Не зависимость — правило игнора для локального SPM-кеша Xcode
(`ios/Runner.xcodeproj/.../xcshareddata/swiftpm/`), с пометкой «решение заказчика 2026-09-17» в
диффе. Вне области deps-audit, упомянуто для полноты.

## Итог

Зависимостей добавлено: 1 прямая (`integration_test`, dev, sdk) + 6 транзитивных записей в
локфайле, все оправданы (пришли строго за одним драйвером рантайм-прогона, объявленным в
DoD недели). Все 7 — вне релизного графа компиляции (`mobile/lib/`), вес релизного бандла не
меняется. Раздел манифеста верный (dev_dependencies). Второго пакета графиков под спарклайн не
появилось — подтверждено. Новых ассетов (лого/фото/шрифты) — 0. Backend requirements и landing
манифесты веткой не тронуты — подтверждено прямым диффом. Находки: 0.
