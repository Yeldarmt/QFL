# QFL-W3 — этап 2: pro-review

База сравнения: `e93c79b` (коммит этапа 1) .. рабочее дерево.
Скилл `pro-review` в репо отсутствует → рубрика A (`CLAUDE.md`) + B (senior best-practices).

## Сводка
🔴 critical: 1 · 🟠 major: 0 · 🟡 minor: 1 · ⚪ nit: 0

## Находки

### 🔴 critical — `make gen-api` / CI падают на чистом окружении: не создаётся `mobile/build/`
Файлы: `mobile/tool/normalize_openapi.dart:67`, `Makefile:66-70` (`gen-api-only`),
`.github/workflows/mobile.yml:29-30`.

Постпроцессор пишет `build/openapi.normalized.yaml`, но директория `mobile/build/`
не создаётся ни `flutter pub get`, ни самим скриптом, а в `.gitignore` она
исключена (`/build/`) — на свежем клоне или чистом CI-раннере её не существует.

Подтверждено эмпирически: локальный `mobile/build/` (оставшийся от прежних
`flutter test`) временно убран, прогнана ровно та же команда, что в `Makefile`/CI:

```
$ dart run tool/normalize_openapi.dart ../docs/openapi.yaml build/openapi.normalized.yaml
Unhandled exception:
PathNotFoundException: Cannot open file, path = 'build/openapi.normalized.yaml'
  (OS Error: No such file or directory, errno = 2)
```

После восстановления `mobile/build/` та же команда отрабатывает нормально —
то есть баг воспроизводится не «иногда», а на любом окружении без случайно
накопленного `build/`.

Что ломается:
- Критерий приёмки «`make gen-api` одной командой выгружает схему и
  перегенерирует клиент» — не выполняется на чистом клоне.
- Критерий «изменён сериализатор без перегенерации → CI падает с внятной
  ошибкой» — CI-джоб `mobile.yml` падает раньше этой проверки, с сырым Dart
  stacktrace вместо `::error::Dart-клиент устарел`, и падает так при ЛЮБОМ
  прогоне на чистом раннере (GitHub Actions runner — гарантированно чистый),
  а не только при рассинхроне схемы.

Фикс: в `normalize_openapi.dart` перед `File(args[1]).writeAsStringSync(...)`
добавить `File(args[1]).parent.createSync(recursive: true);`. Правка в одном
месте чинит и `make gen-api`, и CI, вместо `mkdir -p` в обоих call-site.

### 🟡 minor — хардкод строки вне ARB в `mobile/lib/main.dart:17`
`MaterialApp(title: 'QFL', ...)`. CLAUDE.md требует «ни одной пользовательской
строки вне ARB», но ARB появляется только на этапе 3, а `title` виден лишь в
OS task switcher / web-таб, не на экране — не блокирует этап. Перенести в ARB
вместе с остальными строками на этапе 3, а не оставлять хардкодом навсегда.

## Что проверено
Все рукописные файлы этапа прочитаны целиком: `normalize_openapi.dart`,
`core/api/**` (api_client, api_call, api_exception, language_interceptor),
`core/config/app_config.dart`, `core/l10n/app_language.dart`, `main.dart`,
весь `test/**`, `Makefile`, `.github/workflows/mobile.yml`, `pubspec.yaml`,
`analysis_options.yaml`, `swagger_parser.yaml`, `dart_test.yaml`, `.gitignore`,
`README.md`. Реально прогнаны: `flutter analyze` (0 issues), генерация клиента
(`normalize_openapi.dart` → `swagger_parser`) — дважды, включая эмуляцию
чистого окружения без `build/`. Критерии приёмки (типизированный `/config/`,
`next == null`, `Accept-Language`, неизвестный enum → `$unknown`) сверены с
юнит- и live-тестами. Дублирования логики с бэкендом (этап 1) не найдено.

## Вердикт
**Request changes** — единственная critical-находка блокирует заявленный
критерий приёмки «`make gen-api` одной командой» на любом окружении без
ранее накопленного `mobile/build/`, включая CI. После точечного фикса
(создание родительской директории в скрипте) остальная реализация — solid,
хорошо документирована; minor можно перенести в этап 3.
