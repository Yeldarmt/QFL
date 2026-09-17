# deps-audit — QFL-W8, этап 7

База сравнения: `git diff 57730be` (рабочее дерево, не закоммичено).

## Область

Тронут манифест `mobile/pubspec.yaml` (+5 строк) и `mobile/pubspec.lock` (+39 строк).
Новых бинарных файлов/ассетов в дифе нет.

## Новая зависимость

`integration_test` добавлен в `dev_dependencies` как `sdk: flutter` (не из pub.dev):

```yaml
dev_dependencies:
  ...
  integration_test:
    sdk: flutter
```

### 1. Раздел манифеста — верно

Лежит в `dev_dependencies`, не в `dependencies`. Используется только в
`mobile/integration_test/player_picker_flow_test.dart`,
`mobile/integration_test/support/picker_flow.dart` и
`mobile/test_driver/integration_test.dart` — все три новые, вне `mobile/lib/`.

Проверено `grep -rn "integration_test\|flutter_driver\|webdriver" mobile/lib/` —
0 совпадений: пакет не подключается из кода приложения ни прямо, ни
транзитивно через `main.dart`. Обычный `flutter build apk/ios` (релизный вход
— `mobile/lib/main.dart`) его не увидит; в бинарник он попадает только при
сборке отдельного instrumentation-таргета для самого прогона (`flutter test
integration_test/` / `flutter drive`), что и есть его назначение.

### 2. Импортируется — да, реально используется

- `player_picker_flow_test.dart`: `import 'package:integration_test/integration_test.dart'`,
  `IntegrationTestWidgetsFlutterBinding.ensureInitialized()`.
- `support/picker_flow.dart`: тот же импорт, использует биндинг для
  `convertFlutterSurfaceToImage()` / `takeScreenshot()`.
- `test_driver/integration_test.dart`: `import
  'package:integration_test/integration_test_driver_extended.dart'`, вызывает
  `integrationDriver(onScreenshot: ...)`.

Не «мёртвая» зависимость, переживших рефактор нет — три новых файла и есть
единственные потребители.

### 3. Оправданность (CLAUDE.md §11 — «не добавлять зависимость, если задача
решается 20 строками»)

Не решается: нужен on-device instrumentation-биндинг
(`IntegrationTestWidgetsFlutterBinding`), которого не даёт `flutter_test`
(host-раннер без доступа к платформенным каналам устройства) — а именно ради
живых платформенных каналов (`SharedPreferences`, secure storage) и живого
бэкенда возник этот прогон (см. комментарий в файле теста: виджет-тесты этого
не показывают). Это тонкая прослойка над возможностями SDK, а не
самостоятельная библиотека — переписать 20 строками нельзя.

### 4. Версия — подтверждено по `pubspec.lock`

```
integration_test:
  dependency: "direct dev"
  description: flutter
  source: sdk
  version: "0.0.0"
```

`source: sdk`, `version: "0.0.0"` — своей версии у пакета нет, он идёт версией
самого Flutter SDK и обновляется только вместе с ним. Заявление в комментарии
пакета («версия одна с SDK, обновлять отдельно нечем») подтверждается записью
в локфайле буквально. Вопрос о «дате последнего релиза» к такому пакету
неприменим — у него нет отдельного релизного цикла на pub.dev.

### 5. Транзитивный вес — на рантайм-бандл приложения не влияет

В `pubspec.lock` дифом пришли 6 новых записей:

| Пакет | source | Роль |
|---|---|---|
| `flutter_driver` | sdk | транзитивная зависимость `integration_test` (SDK) |
| `fuchsia_remote_debug_protocol` | sdk | транзитивная зависимость `flutter_driver` (SDK) |
| `process` | hosted, 5.0.6 | нужен `flutter_driver`/`webdriver`-цепочке для запуска процессов на хосте |
| `sync_http` | hosted, 0.3.1 | синхронный HTTP-клиент для драйвера (host-side) |
| `webdriver` | hosted, 3.2.0 | протокол WebDriver для `flutter drive` (host-side) |

Все шесть — транзитивные `dependency: transitive`, тянутся исключительно
цепочкой `integration_test → flutter_driver → webdriver/process/sync_http`,
которая используется `test_driver/integration_test.dart`
(`integration_test_driver_extended.dart`) для запуска прогона и сохранения
скриншотов **с хост-машины** (`flutter drive`), а не кодом, который попадает в
собранное приложение. Дважды проверено: ни один из шести не импортируется и не
упоминается в `mobile/lib/`. Дельта веса релизного APK/IPA — 0 (весь набор —
`dev_dependencies` + инструментальный таргет, не production-вход).

### 6. Эквивалент в репо — не найдено

`grep -rn "patrol\|flutter_driver\|integration_test" mobile/pubspec.yaml` —
до этого дифа on-device e2e-инструмента в проекте не было; второй библиотеки
того же назначения нет.

## Новые файлы этапа (не бинарные)

`mobile/integration_test/player_picker_flow_test.dart`,
`mobile/integration_test/support/picker_flow.dart`,
`mobile/test_driver/integration_test.dart` — все три текстовые `.dart`, не
входят в область деп-аудита по бинарникам, но подтверждают потребление пакета
(см. выше).

## Скриншоты прогона

`test_driver/integration_test.dart` пишет кадры в `build/screenshots/$name.png`
(относительно `mobile/`, т.е. `mobile/build/screenshots/`).

- `git status --porcelain` не показывает `mobile/build/**` — каталог не
  попадает в диф.
- `git check-ignore -v mobile/build` → `mobile/.gitignore:33:/build/` —
  каталог `mobile/build/` целиком под игнором (в нём же уже лежат
  `android/ios/ios-simctl/ios2` от предыдущих локальных прогонов — тоже не
  отслеживаются).

Подтверждено: новых бинарных файлов/ассетов этап не добавляет.

## Итог

Добавлена 1 прямая зависимость (`integration_test`, dev, sdk) + 5 транзитивных
записей в `pubspec.lock` (все sdk/host-side, 0 в релизный бандл). Все 6
оправданы. Дельта веса релизного APK/IPA — 0 (не входят в production-вход
`main.dart`, участвуют только в отдельном instrumentation-таргете). Находок
нет — раздел манифеста верный, версия соответствует заявлению (SDK-пин, без
отдельного релизного цикла), эквивалента в репо не было, новых бинарников нет,
скриншоты прогона под `.gitignore`.

Всё чисто.
