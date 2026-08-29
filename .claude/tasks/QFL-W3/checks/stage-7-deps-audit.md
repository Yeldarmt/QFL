# Deps audit — QFL-W3, этап 7 «Экран Матч»

База сравнения: рабочее дерево vs `0786a44`.

## Область

`mobile/pubspec.yaml` / `mobile/pubspec.lock` — одна новая зависимость: `url_launcher: ^6.3.2`.
Новых бинарных ассетов этап не добавил (подтверждено `git diff --stat 0786a44` — новых файлов
в `assets/` нет).

## Проверка

1. **Эквивалент в репо.** Грепнул `mobile/lib` и `mobile/pubspec.yaml` на предмет
   webview/in-app-browser/share-пакетов (`webview_flutter`, `share_plus`,
   `flutter_web_browser` и т.п.) — ничего нет. `dio` — HTTP-клиент для API,
   не умеет открывать системный браузер/внешнее приложение. Эквивалента нет,
   пакет оправдан.
2. **Импортируется.** Единственный импорт — `mobile/lib/core/widgets/external_link_button.dart:4`.
   `launchUrl` вызывается там же (1 call site). Виджет `ExternalLinkButton`
   используется в `mobile/lib/features/matches/widgets/match_facts.dart` (билеты
   `ticketUrl`, протокол `protocolUrl`) и покрыт тестом
   `mobile/test/features/matches/match_screen_test.dart`. Не мёртвый код.
3. **Раздел манифеста.** Лежит в `dependencies`, верно — используется в рантайм-виджете,
   а не в build_runner/тестах.
4. **Версия / стиль монорепо.** Каталога версий или единого пина в проекте нет
   (`mobile/pubspec.yaml` — единственный манифест Flutter в репо, `melos.yaml`/
   `pubspec_overrides.yaml` отсутствуют). Диапазон `^6.3.2` в стиле соседних строк
   (`dio: ^5.11.0`, `shared_preferences: ^2.5.5`). Комментарий в pubspec.yaml
   объясняет решение (kickoff этапа 7) — соответствует конвенции файла (см. этапы 3–4).
5. **Свежесть.** `6.3.2` — это последняя версия пакета на pub.dev (проверено через
   `pub.dev/api/packages/url_launcher`), издана 2025-07-10, издатель `flutter.dev`
   (первая партия команды Flutter). ~13.5 месяцев без новой версии — это стабильность
   зрелого пакета из `flutter/packages`, а не заброшенность (issue tracker и репозиторий
   живые). Не находка.
6. **Вес / транзитивные пакеты.** В `pubspec.lock` добавились 6 федеративных
   реализаций-платформ (`url_launcher_android`, `_ios`, `_web`, `_linux`, `_macos`,
   `_windows`) — стандартная структура плагина, ожидаемая. В проекте есть только
   `mobile/android`, `mobile/ios`, `mobile/web` (linux/macos/windows-папок нет), так что
   `_linux`/`_macos`/`_windows` не попадают в реальную сборку ни на одной таргет-платформе.
   Замер веса зафиксирован в `.claude/tasks/QFL-W3/checks/stage-7-metrics.md`:
   `build/web/main.dart.js` вырос на +75 563 Б (+2,4 %) с этапа 6 к этапу 7, и в
   отчёте явно указано, что рост даёт экран матча и ARB-ключи, а не сам пакет
   (на web `url_launcher_web` — тонкая обёртка над `window.open`). Отдельный замер
   веса именно пакета не проводился, но качественная оценка (обёртка над платформенным
   API без сторонних либ) подтверждает вывод отчёта.
7. **Платформенные требования.**
   - iOS: используются только `https`-адреса (`ticketon.kz`, PDF на `kffleague.kz`).
     `LSApplicationQueriesSchemes` в `Info.plist` для `http(s)` не требуется — нужен
     только для кастомных схем/`canLaunchUrl` с нестандартными схемами. В `Info.plist`
     ничего не добавлено — корректно, менять не нужно.
   - Android: код вызывает `launchUrl(uri, mode: LaunchMode.externalApplication)`
     напрямую, без `canLaunchUrl`. Package-visibility ограничения Android 11+ (API 30)
     требуют `<queries>` в `AndroidManifest.xml` именно для `canLaunchUrl`/резолва
     интентов; прямой `ACTION_VIEW` через `startActivity` в текущем коде их не требует.
     `mobile/android/app/src/main/AndroidManifest.xml` не тронут — для нынешнего
     использования этого достаточно.
   - Web: `url_launcher_web` подключается автоматически федеративным механизмом,
     доп. настройки `mobile/web/index.html` не нужны.
   - Дублей фреймворка/линкованных пакетов нет — проект не линкует соседние репо.

## Находки

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---|---|---|---|
| 1 | `url_launcher` | Если позже в код добавят `canLaunchUrl()` (например, для превентивной проверки перед показом кнопки) — на Android 11+ он молча вернёт `false` без `<queries>`-декларации в `AndroidManifest.xml` для `https`/`http`-схем. Сейчас код это не использует, поэтому не блокирует. | Задел на будущее: при добавлении `canLaunchUrl` — добавить `<queries><intent><action android:name="android.intent.action.VIEW"/><data android:scheme="https"/></intent></queries>` в `mobile/android/app/src/main/AndroidManifest.xml`. | INFO |

Больше находок нет — зависимость оправдана, использована, версия и раздел манифеста
в порядке, платформенные требования для реально используемых платформ (Android/iOS/web)
закрыты.

## Итог

Добавлено зависимостей: 1 (`url_launcher`, прямая) + 6 транзитивных платформенных
реализаций (стандартно для федеративного плагина, `linux`/`macos`/`windows` не входят
в сборку проекта). Оправдано: 1 из 1. Дельта веса: +75 563 Б (+2,4 %) `main.dart.js`
на web с этапа 6 к этапу 7 — по замеру `stage-7-metrics.md` рост дают экран и ARB,
а не сам пакет (тонкая обёртка над `window.open`/платформенным intent). Блокирующих
находок нет; одна INFO-заметка на будущее по Android `<queries>`.
