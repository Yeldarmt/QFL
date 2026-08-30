# QFL-W3, этап 3 — аудит зависимостей и ассетов

База сравнения: `3bf5b78` + рабочее дерево. Диф манифеста: `mobile/pubspec.yaml`,
`mobile/pubspec.lock`; новые бинарные файлы: `mobile/assets/fonts/Inter-Variable.ttf`,
`mobile/assets/fonts/OFL.txt`.

## Итог

Всё чисто. 4 новые прямые зависимости — все 4 оправданы, все 4 импортируются в коде,
все 4 в правильном разделе манифеста (`dependencies`, не dev). Эквивалентов в репозитории
не найдено ни по одной. Новый ассет (шрифт) объявлен корректно и на него ссылается код.
Замечаний уровня blocker/major нет, ниже — два info-пункта без действий.

| # | Пакет / ассет | Что не так | Чем заменить / куда перенести | Severity |
|---|---|---|---|---|
| — | — | нарушений не найдено | — | — |

## Разбор по пакетам

**`flutter_riverpod: ^3.0.0`** (лок: 3.4.2, релиз 31 день назад, Flutter Favorite,
verified publisher, 2.9k likes, статус стабильный — не pre-release). Импортируется
в 12 файлах (`lib/main.dart`, `core/settings/*`, `core/api/*`, все экраны `features/*`).
Эквивалента (`provider`, `bloc`, `get`) в репозитории нет — грепнуто, ноль совпадений.
Решение «без codegen» (см. STAGES.md, kickoff этапа 3) обосновано: провайдеров единицы,
третья зависимость (`riverpod_generator`) и шаг `build_runner` не окупаются на этом объёме.
Раздел манифеста верный — `dependencies` (состояние читается в рантайме экранов).

**`go_router: ^18.0.0`** (лок: 18.0.0, релиз 4 дня назад, flutter.dev verified publisher,
Flutter Favorite, 5.77k likes, официально в режиме «feature-complete, только багфиксы» —
зрелый пакет, не экспериментальный). Импортируется в `core/router/app_router.dart`,
`core/router/app_shell.dart`, `features/profile/profile_screen.dart`. Других роутеров
(`Navigator.push` напрямую, `auto_route`) в коде нет. Раздел верный. Единственный
нюанс — залоченная версия опубликована 4 дня назад: риск «бага первой недели» есть,
но пакет maintained и caret (`^18.0.0`) уже разрешает патчи без правки манифеста;
блокирующим не считаю.

**`shared_preferences: ^2.5.5`** (релиз 5 месяцев назад, 10.6k likes, flutter.dev
verified publisher, Flutter Favorite). Используется в `lib/main.dart` (чтение до
первого кадра) и `core/settings/settings_store.dart` (хранение выбора языка), плюс
тесты (`settings_store_test.dart`, `config_provider_test.dart`, `app_harness.dart`).
Правило CLAUDE.md «не тянуть зависимость, если задача решается 20 строками» здесь не
нарушено: кроссплатформенное key-value хранилище, включающее web (`localStorage`) —
ручная реализация потребовала бы отдельного пути на каждой платформе, это уже не 20
строк. Раздел верный.

**`flutter_localizations` (SDK) + `intl: ^0.20.3`** — `flutter_localizations` даёт
делегаты Material/Cupertino (`lib/l10n/app_l10n.dart:5`), `intl` использует
сгенерированный `AppL10n` (`app_l10n.dart`, `app_l10n_kk/ru/en.dart`). Версия `intl`
зафиксирована транзитивно через SDK-зависимость `flutter_localizations` — то, что
`pubspec.lock` разрешился без конфликта на `0.20.3` (opsz: релиз 2 месяца назад, 6.1k
likes), подтверждает совместимость с Flutter SDK `^3.13.2` фактически, а не по
описанию. Ручного форматирования дат до `intl` в коде не было (только
`toIso8601String()` в сгенерированных моделях API — не конкурирует с `intl`).

Транзитивные добавления в `pubspec.lock` (`cupertino_ui`, `material_ui`, `listen`,
`ffi`, `coverage`, `cli_config`, `frontend_server_client`, `path_provider_linux`,
`node_preamble`) — это разделение Flutter SDK на пакеты и тестовый тулинг, приехавшее
вместе с `flutter_localizations`/`shared_preferences`/бампом SDK, не отдельный выбор
этапа; ни один не импортируется напрямую в `lib/`.

## Разбор по ассету — шрифт

- **Лицензия.** `mobile/assets/fonts/OFL.txt` — полный текст SIL OFL 1.1, авторство
  «The Inter Project Authors», рядом с бинарником. Требование §11 (только с открытой
  лицензией) выполнено.
- **Объявление `fonts:` для variable-шрифта.** Один файл, один `family: Inter`,
  `weight: 400` — это верный паттерн для variable-шрифта во Flutter: `weight` в
  манифесте задаёт лишь дефолтный инстанс для случаев без явной оси, а доступ к
  остальным весам идёт через `FontVariation('wght', …)` в рантайме. Код это делает
  правильно — `core/theme/app_typography.dart:32` проставляет `fontVariations` на
  каждый стиль, и `test/core/theme/app_font_test.dart` регрессит ровно это: что ось
  `wght` стиля совпадает с его `fontWeight`, а не молча падает на дефолтный инстанс.
  Без этого текста в комментарии pubspec.yaml и без теста «весь текст выйдет Regular»
  было бы неотличимо на глаз от рабочей реализации — здесь риск закрыт явно.
- **Один variable-файл против набора статических начертаний.** Обоснованно: 876 КБ
  против ~2.5 МБ (комментарий манифеста) / ~2 МБ (STAGES.md, решение kickoff) за то же
  визуальное покрытие. Оправдание не голословное — покрытие казахских глифов проверено
  до реализации по `cmap` (`fontTools`), а не после: 18 кодпоинтов, обе кассы Ә/ә Ғ/ғ
  Қ/қ Ң/ң Ө/ө Ұ/ұ Ү/ү Һ/һ І/і, тест `app_font_test.dart` держит регресс через
  `test/support/font_coverage.dart`.
- **Ссылается ли код.** Да — `AppTypography.fontFamily = 'Inter'`
  (`core/theme/app_typography.dart:12`) используется во всех текстовых стилях темы;
  других объявлений шрифта в `pubspec.yaml` нет, дублей не создано.

## Вес сборки

Число задачи (`stage-3-metrics.md`, `flutter build web --release`): `main.dart.js`
+1 131 597 байт (+72%), шрифт — отдельный ассет +876 576 байт. Причина роста JS
названа в самом отчёте этапа и подтверждается составом изменений: основной вклад —
`flutter_localizations` (Material-локализации не tree-shake'ятся по
`supportedLocales` в web-сборке — известное поведение Flutter, а не брак этапа),
остаток — `go_router` + `flutter_riverpod` + `shared_preferences` + виджеты пяти
экранов. Решение не оптимизировать сейчас, а мерить на реальном APK на этапе 8
(Android SDK на машине появится только тогда, per kickoff этапа 2) — обосновано:
web-число не едет в сторы, а APK так же грузит `flutter_localizations` иначе.
Оставляю как info, не blocker: пересчитать вес на этапе 8 по факту первого APK.

## Итоговая строка

Добавлено зависимостей: 4 прямых (+ 1 SDK-зависимость `flutter_localizations`) + 1
бинарный ассет. Оправдано: 4 из 4 плюс ассет. Дельта веса: +1.13 МБ JS (web,
объяснена), +876 КБ шрифт (ассет, отдельно от JS). Blocker/major: 0.
