# QFL-W3 · этап 3 — pro-review

Область: `git diff 3bf5b78 -- mobile/ Makefile .github/` + untracked (`git status --short --untracked-files=all mobile/`).
Сгенерированное (`lib/api/**`, `lib/l10n/app_l10n*.dart`, `*.g.dart`, `*.freezed.dart`) не ревьюилось.

Прогнано: `flutter analyze` (0 issues), `flutter test` (76 passed, 1 skipped — live/backend_smoke_test, требует поднятый бэкенд).

## Находки

⚪ Nit: `mobile/lib/core/settings/settings_providers.dart:12` — комментарий-ошибка в throw-сообщении
  Проблема: `'settingsStoreProvider переопределяется в main() — см. bootstrap()'`, но функции/файла `bootstrap()` в кодовой базе нет (`main()` в `lib/main.dart` — обычная inline-функция). Собьёт с толку того, кто пойдёт искать `bootstrap()` по этому сообщению.
  Фикс: заменить на `'см. main() в lib/main.dart'` или завести `bootstrap()`, если такой рефакторинг планировался.

⚪ Nit: `mobile/lib/features/profile/profile_screen.dart:73` — разделитель `'$title · $season'` собран строкой вне ARB
  Проблема: формально это пользовательская строка (символ `·`) вне ARB, что при буквальном чтении конвенции «ни одной строки вне ARB» — придирка. Смягчающее: `·` не требует перевода (уже входит в font-coverage тест `test/core/theme/app_font_test.dart`), это разделитель, а не текст.
  Фикс: по желанию вынести как параметризованный ARB-ключ (`'{title} · {season}'`), но блокером не считаю.

Больше замечаний не нашлось после адверсариальной проверки (сверял дедуп с инвентарём этапов 1–2 — `api_client.dart`, `api_call.dart`, `api_exception.dart`, `language_interceptor.dart`, `app_config.dart`, `app_language.dart` переиспользованы без дублирования; `retry_policy.dart`/`api_providers.dart`/`config_provider.dart` — новая, оправданная обвязка поверх них).

## Проверка критериев приёмки (по коду и живым тестам)

- Первый запуск на устройстве с русской системой → казахский интерфейс + предложение сменить: `app.dart` берёт `locale` из `languageProvider` (не из системы), `LanguageController.build()` фолбэк на `AppLanguage.fallback` = kk; `LanguagePromptHost` показывает шторку постфреймом, если `languagePromptSeen == false`. Подтверждено тестами `test/features/language_test.dart` («первый запуск на русской системе даёт казахский интерфейс», «первый запуск предлагает сменить язык», «второй запуск предложение не повторяет») — все проходят.
- Переключение языка без перезапуска + переживает перезапуск: `MaterialApp.router` слушает `languageProvider` (rebuild всего дерева), `SettingsStore.setLanguage` пишет в `SharedPreferences`. Тесты «переключение меняет интерфейс без перезапуска» и «выбор переживает перезапуск» проходят (второе — через `restartApp()`, пересоздающий `QflApp` на том же сторе).
- Подпись статуса/амплуа из ARB по коду, неизвестный код → фолбэк, не ключ и не пустота: `core/l10n/enum_labels.dart` — явные `switch` без сборки ключа из значения, `$unknown` → `l10n.unknownCode`. Тест `enum_labels_test.dart` отдельно проверяет непустоту, что подпись не похожа на ARB-ключ (regex), и что `$unknown` даёт именно `unknownCode` на всех трёх языках.
- Любой таб нижней навигации → адресуемый роут, переживающий возврат назад: `StatefulShellRoute.indexedStack` в `app_router.dart`, отдельный стек на таб. `app_router_test.dart` покрывает адресуемость всех 5 табов, сохранение вложенного экрана при переключении табов и `BackButton`, повторный тап → корень таба.

Дополнительно замечено (не баг, для контекста): ARB-полнота (состав ключей, описания, отсутствие скопированных строк kk→ru/en) проверяется тестом `arb_completeness_test.dart`, а не только глазами — все проходят.

## Вердикт

**Approve.** Оба замечания — ⚪ nit, не блокируют мердж. `flutter analyze` чист, полный прогон тестов зелёный (кроме заведомо skip-теста без бэкенда), критерии приёмки этапа подтверждены и кодом, и тестами напрямую. Дедуп с этапами 1–2 соблюдён, бизнес-логики в виджетах нет, хардкода цветов/отступов/строк вне системы не найдено.

Проверено: полное чтение всех новых/изменённых файлов (theme, l10n, settings, router, widgets, api/config providers, feature-экраны, ARB kk/ru/en, все тесты), `flutter analyze`, `flutter test`, диф `Makefile`/`.github/workflows/mobile.yml`/`.gitignore`/`pubspec.yaml`/`pubspec.lock` (транзитивные зависимости ожидаемые, ничего постороннего).
