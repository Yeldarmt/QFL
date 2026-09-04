# i18n-sweep — QFL-W7, этап 6 (пуши: разрешение, регистрация, показ в открытом приложении)

База сравнения: `git diff 395efa2` + неотслеживаемые `mobile/lib/core/push/`, `mobile/test/core/push/`.
Механизм: ARB `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, шаблон — казахский (`mobile/l10n.yaml`), генерация в каждой сборке, недостающий ключ — ошибка сборки (`untranslated-messages-file`), не тихий откат.

## Находок нет

Диф этапа добавляет ровно один пользовательский текст — кнопку «открыть» в SnackBar-уведомлении (`mobile/lib/core/push/push_host.dart:69`, `AppL10n.of(context).pushOpenAction`) — и он заведён корректно, во всех трёх локалях, без хардкода рядом.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | не найдено | — | — | — |

## Что смотрел

- Весь диф `git diff 395efa2 -- mobile/` (19 файлов) + untracked `core/push/*.dart` (8 файлов) и `test/core/push/*.dart` (3 файла) построчно на литералы в `Text`, `label`, `SnackBar`, исключений и т.п.
- `push_host.dart` — единственное место, показывающее текст пользователю (`Text(push.title)`, `Text(push.body)`, `SnackBarAction(label: ...)`). Заголовок/тело идут из `PushNotification.title/body` (готовый текст с бэкенда, exempt — см. ниже); label кнопки — `pushOpenAction` из ARB.
- Остальные новые файлы (`device_environment.dart`, `device_registry.dart`, `firebase_push_messaging.dart`, `push_analytics.dart`, `push_controller.dart`, `push_messaging.dart`, `push_notification.dart`, `push_providers.dart`) — пользовательских строк не рисуют: там либо DTO/абстракции, либо каталог событий по `event`/`category` (внутренние коды, не копия), либо комментарии (не выполняются).
- `mobile/lib/core/auth/protected_paths.dart` и `mobile/lib/core/config/app_config.dart` из дифа — правки без UI-текста (regexp путей, константа версии сборки).
- `Intl.*` / `toLocaleDateString` / ручная плюрализация — не встретились нигде в новом коде пуш-слоя.
- ARB-диффы всех трёх файлов — `git diff 395efa2 -- mobile/lib/l10n/arb/*.arb` — единственное изменение в каждом: добавлен `pushOpenAction` с `@pushOpenAction`-описанием, дословно одинаковым в kk/ru/en (описывает и причину, почему title/body тут не заводятся).
- Проверка на дубликат ключа: искал существующие ключи с текстом «Open»/«Открыть»/«Ашу» — единственное совпадение по значению — `fantasyRoundStatusUpcoming` = `"Open"` в en, но это статус тура («открыт для составов»), другая семантика и другой namespace; не дубликат `pushOpenAction`.
- Стиль казахской формулировки сверил с соседними `*Action`-ключами (`accountRequiredAction: "Кіру"`, `fantasyCreateTeamAction: "Команда құру"`, `leagueJoinAction: "Лигаға кіру"` и т.д.) — везде короткий глагол/отглагольное существительное без лишних слов. `"Ашу"` — тот же регистр и та же форма, к контексту (открыть экран из пуша) подходит лучше буквального перевода «открыть уведомление».

## Полнота трёх локалей

- kk (шаблон): `pushOpenAction` = «Ашу» — добавлен.
- ru: `pushOpenAction` = «Открыть» — добавлен.
- en: `pushOpenAction` = «Open» — добавлен.
- Ключ один, все три локали закрыты в одном дифе, `@pushOpenAction`-описание идентично во всех трёх файлах. `l10n.yaml` держит `untranslated-messages-file`, то есть пропуск любой локали был бы виден на сборке, а не только на ревью.

## Осознанно не переводится

- **Текст самих пушей (`title`/`body`)** — в ARB нет и не должно быть. Заголовок и тело формирует бэкенд на языке устройства и присылает готовыми (`backend/apps/devices/push_events.py`, решение 3 kickoff этапа 3, зафиксировано в докстринге `push_notification.dart:1-11` и в CLAUDE.md-периметре проекта). Смотрятся в `PushNotification.title/body` и рендерятся как есть — это не хардкод, а полезная нагрузка сообщения.
- **`event`/`category`/`link`/`topic` в `PushNotification`** — коды повода и категории тумблера, адрес и имя топика (`push_notification.dart:52-72`). Внутренние идентификаторы контракта, не копия — не флагуются по правилу skill'а.
- **Комментарии-докстринги во всех новых файлах** — по-русски, для разработчиков, не для пользователя (соответствует правилу проекта — комментарии и документация по-русски, §CLAUDE.md).

## Смежная проверка: язык устройства на бэкенд

- `device_registry.dart:deviceRegistration()` кладёт `language: LanguageEnum.fromJson(language.code)`, где `language` приходит из `push_controller.dart:_register()` как `ref.read(languageProvider)` — это `AppLanguage`, текущий язык интерфейса (`core/settings/settings_providers.dart:LanguageController`), персистентный, по умолчанию kk (§2.3), а не «сырой» язык ОС.
- **Переотправка при смене языка есть.** `PushController.build()` вешает `ref.listen(languageProvider, ...)` и по любому изменению зовёт `_register()` (`push_controller.dart:41-46`), комментарий прямо называет причину — иначе человек, переключившийся на русский, продолжал бы получать казахские пуши. Подтверждено тестом `push_controller_test.dart:128-132`: смена языка на `en` через `languageProvider.notifier.change` → следующий POST на `/devices/` уходит с `"language": "en"`.
- **Казахский не теряется, даже если язык устройства вне контракта.** Контракт (`LanguageEnum`) знает только `kk/ru/en` (+ `$unknown` для будущей совместимости назад), но на вход туда никогда не попадает произвольный код системы: `AppLanguage.code` может быть только `kk`/`ru`/`en` — сам enum `AppLanguage` перечисляет ровно эти три значения, а `AppLanguage.ofSystem()`/`fromCode()` сводят всё незнакомое (`kk-KZ`, `de`, что угодно ещё) к `fallback = AppLanguage.kk` ДО того, как код доедет до `LanguageEnum.fromJson` (`core/l10n/app_language.dart:26-47`). То есть точка потери казахского физически невозможна на этом пути: либо это один из трёх поддерживаемых языков, либо это уже казахский по фолбэку.
- Итог по смежной проверке: язык на бэкенд уезжает правильный, переотправка при смене работает и покрыта тестом, казахский как язык по умолчанию не теряется ни при каком языке системы. Находок нет.
