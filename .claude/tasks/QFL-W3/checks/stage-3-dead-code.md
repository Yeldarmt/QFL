# Dead code — QFL-W3, этап 3 (каркас Flutter, тема, ARB, навигация)

База сравнения: `git diff 3bf5b78 -- mobile/` + untracked-файлы этапа 3
(`git status --short --untracked-files=all -- mobile/`).

Итог: **1 удалить / 1 под вопросом** (пограничный случай, решение оставлено оркестратору),
плюс 2 пункта осознанно оставлены.

## Находки

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `AppLanguage.ofSystem()` | `mobile/lib/core/l10n/app_language.dart:30` | Написан этапом 2 «в расчёте на этап 3» как источник подсказки, какой язык предложить альтернативой казахскому (см. `STAGES.md`: «`ofSystem()` остаётся, но как источник подсказки „какой язык предложить“»). Этап 3 реализовал предложение языка (`language_prompt.dart` + `LanguageSelector`) без подсветки/сортировки по системному языку — просто список всех трёх языков через `SegmentedButton`. В итоге метод не используется НИГДЕ, включая собственный тест: `app_language_test.dart` (стадия 2) проверяет только `fromCode`/`fallback`/`values`, вызова `ofSystem()` в нём нет | `grep -rn "ofSystem" --include="*.dart" .` по всему `mobile/` → единственное совпадение — само объявление. Проверены оба кандидата на скрытое использование: `LanguageController.build()` (`settings_providers.dart:23-25`) берёт `AppLanguage.fallback`, `LanguageSelector` (`language_selector.dart`) перебирает `AppLanguage.values` без обращения к системной локали. `PlatformDispatcher` больше нигде в `lib/` не импортируется | Высокая |

## Под вопросом

- **`lib/core/l10n/enum_labels.dart`** (расширения `MatchStatusLabel`, `PlayerPositionLabel`, `MatchEventLabel`, `FieldTypeLabel`, `TournamentKindLabel`, метод `.label(l10n)`) — используются только в собственном тесте `test/core/l10n/enum_labels_test.dart`; ни один экран этапа 3 (`fantasy_screen.dart`, `matches_screen.dart`, `standings_screen.dart`, `leagues_screen.dart`) не вызывает `.label()` — все они пока `ComingSoonView`-заглушки. Похоже на тот же паттерн, что `ClubMonogram` (задел под будущий экран), и инвентаризация `STAGES.md` прямо относит «Подписи статусов, амплуа, типов событий — ARB на клиенте» к этапу 3, а сами подписи явно понадобятся экранам «Матчи»/«Матч»/«Таблица» (этапы 4–5, где реально показываются статус матча, амплуа игрока, тип события). В отличие от `ClubMonogram`, для `enum_labels.dart` в `STAGES.md` нет отдельного именного решения «заводим сейчас, потому что нужно экрану N» — обоснование выводится из табличного скоупа недели, а не из прямой цитаты. Не хватило: явного письменного решения по этому конкретному файлу (как для монограммы) — поэтому не перевожу в «осознанно оставлено» без подтверждения оркестратором/пользователем. Проверено: `grep -rn "MatchStatusLabel\|PlayerPositionLabel\|MatchEventLabel\|FieldTypeLabel\|TournamentKindLabel\|\.label(" --include="*.dart"` — все совпадения внутри `enum_labels.dart` и `enum_labels_test.dart`.

## Осознанно оставлено

- **`ClubMonogram` и `parseHexColor`** (`mobile/lib/core/widgets/club_monogram.dart`) — не используются продакшн-кодом сейчас (только `test/core/widgets/club_monogram_test.dart`), но это **не мёртвый код**: в `STAGES.md` (запись от 2026-08-29, kickoff этапа 3, находка №2) явно зафиксировано решение завести виджет в `core/` уже на этом этапе, потому что он нужен экрану «Матчи» этапа 4, а заводить его задним числом означало бы править уже написанный экран. Обоснован и фолбэк на цвет темы: `Team.primary_color` объявлен в схеме, но пуст у всех 16 клубов в `season_2026.json`. Оставляю как есть.
- **Ключи ARB `languageBanner*` и тумблер `QFL_LANGUAGE_PROMPT`** — упомянуты в задаче как удалённые этим этапом (проигравший вариант «плашка сверху» первого запуска). Подтверждаю, что от них не осталось следов: `grep -rni "banner\|languagePromptStyle\|QFL_LANGUAGE_PROMPT"` по всему `mobile/` (код, ARB, `pubspec.yaml`, `analysis_options.yaml`) — 0 совпадений. `STAGES.md` фиксирует итог явно: «плашка, тумблер и три ключа ARB удалены в тот же заход, 42 ключа в каждой локали вместо 45» — текущий `app_kk.arb` содержит ровно 42 ключа, все читаются кодом (см. ниже). Удаление полное, хвостов нет.

## Что ещё проверено (чисто)

- **Все 42 ключа `app_kk.arb`** имеют хотя бы один вызов `l10n.<ключ>`/`AppL10n.of(context).<ключ>` вне сгенерированных `lib/l10n/app_l10n*.dart` — построчно сверено скриптом по всем `lib/**/*.dart` и `test/**/*.dart`. Пропусков нет.
- **`lib/main.dart`** — старый инлайн-класс `QflApp` (со `Scaffold(body: SizedBox.shrink())`) заменён на импорт из нового `lib/app.dart`; `grep -rn "class QflApp"` — единственное определение, в `app.dart`. Дубликата не осталось.
- **`retryNetworkFailures`** (`core/api/retry_policy.dart`) и **`apiProvider`** (`core/api/api_providers.dart`) — оба используются в `core/config/config_provider.dart` (`retry: retryNetworkFailures`, `ref.watch(apiProvider)`). Не мёртвый код, несмотря на то что похожи по форме на «задел».
- **Ассет шрифта** `assets/fonts/Inter-Variable.ttf` — подключён в `pubspec.yaml` (`flutter.fonts`) и используется через `AppTypography.fontFamily` в `app_theme.dart`. Ссылка живая.
- **Роутинг**: все пять веток `go_router` (`fantasy`, `matches`, `standings`, `leagues`, `profile` + вложенный `glyphProbe`) ведут на реально существующие и импортированные экраны в `app_router.dart`; недостижимых маршрутов нет.
- **`.gitignore`/`analysis_options.yaml`** — правки только добавляют исключения под сгенерированный `gen-l10n`-вывод, старых записей не трогают, орфанов нет.

## Не проверялось / вне области

- Пре-существующий код стадии 2 (`api/`, `core/api/api_client.dart`, `test/live/backend_smoke_test.dart` и т.п.) — не менялся этим этапом (`git diff 3bf5b78` по этим путям пуст), в скоуп чекера не входит.
