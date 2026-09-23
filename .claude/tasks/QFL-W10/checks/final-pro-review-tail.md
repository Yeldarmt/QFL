# QFL-W10 — pro-review хвоста ветки (`e90e6d0..HEAD`)

Ветка `feature/QFL-W10-fpl-squad-screen`, база `e90e6d0` (этап 6 принят) .. `HEAD` (`6d5dd53`).
Два коммита: `d765278` (сведение дублей по итогам ds-parity) и `6d5dd53` (только `PR.md` +
отметка в `STAGES.md`, кода нет). 16 файлов, +1237/-93.

Прочитаны целиком: `mobile/lib/core/theme/hex_color.dart`, `mobile/lib/core/widgets/
bench_order_mark.dart` (новый), `mobile/lib/core/widgets/club_monogram.dart`, `mobile/lib/
features/fantasy/widgets/opponent_label.dart` (новый), `player_panel_sheet.dart`,
`squad_field.dart`, `squad_rows.dart`, `test/features/fantasy/squad_assembly_test.dart` (новый);
плюс источник задачи `checks/final-ds-parity.md` (§«Что чинить перед PR»), `checks/
final-pro-review.md` (whole-branch finding про `AssemblyField`), `STAGES.md`, `PR.md` целиком.
Проверен радиус изменения `hex_color.dart`/`club_monogram.dart` по всем импортёрам (`grep -rl`).
Прогнан `dart format --set-exit-if-changed` по всем восьми тронутым dart-файлам.

## Находки

🟠 **Major** `mobile/lib/features/fantasy/fantasy_screen.dart:523` (`_SwapHint`, файл НЕ входит
в диф хвоста) — обязательный пункт 2.4 из `checks/final-ds-parity.md` не выполнен.
  Проблема: ds-parity §2.4 предписывал (с пометкой «Обязательно», с прямой ссылкой на прецедент
  `NoticeCard`, который заведён ровно против этого класса дефекта) покрасить `_SwapHint` той же
  ролью, что `DataAgeBanner`. `DataAgeBanner` красится в `surfaceContainerHighest`
  (`data_age_banner.dart:29`), `_SwapHint` как красился в `surfaceContainerHigh`, так и остался —
  строка не тронута этим коммитом (файл вообще отсутствует в `git show d765278 --stat`). Сегодня
  цвет совпадает визуально (обе роли смаплены на `AppColors.surfaceRaised`), но именно это и было
  предметом находки: третья роль палитры под одну и ту же поверхность переживёт первую же смену
  темы молча — три плашки на трёх экранах разъедутся без единой правки в виджетах. При этом ни
  журнал `STAGES.md` (запись 2026-09-23), ни `PR.md` не называют этот пункт пропущенным —
  журнал перечисляет ровно четыре сведённых дубля (2.1, 2.2, 2.3, 3.1), а `PR.md` в разделе
  «Проверки перед PR» пишет «пять мелких дублей сведены здесь же» — см. отдельную находку ниже.
  Сценарий отказа: администратор темы меняет `surfaceContainerHigh` (например, ради лучшего
  контраста таблицы), не трогая `surfaceContainerHighest` — плашка «идёт обмен» на экране состава
  расходится цветом с плашкой «данные от HH:MM» там же, без единой строки в `fantasy_screen.dart`.
  Фикс: `color: theme.colorScheme.surfaceContainerHigh` → `theme.colorScheme.surfaceContainerHighest`
  в `_SwapHint.build` (одна строка, как и предписывал ds-parity).

🟠 **Major** `mobile/lib/features/fantasy/widgets/squad_field.dart:811` (`_FilledSlot.build`) —
запасной цвет клуба сведён не во всех трёх местах, вопреки заявлению коммита.
  Проблема: ds-parity §2.3 называл ТРИ копии правила `hex ?? surfaceContainerHighest`:
  `club_monogram.dart:37`, `squad_rows.dart:146-148`, `squad_field.dart:810` (`_FilledSlot`).
  Коммит `d765278` завёл `clubColor(BuildContext, String? hex)` в `core/theme/hex_color.dart` и
  перевёл на неё первые два места — но НЕ `squad_field.dart:811`, где по-прежнему
  `this.kit ?? theme.colorScheme.surfaceContainerHighest`. Причина архитектурная и объяснимая
  (`_FilledSlot.kit` — уже распарсенный `Color?`, приходит из `SquadSlot.build:686` вместе с
  `trim`, а `clubColor` принимает hex-строку, не `Color`), но нигде не зафиксирована как
  сознательное решение — ни докстрингом на месте, ни в `STAGES.md`. При этом и `STAGES.md`
  («запасной цвет клуба — функцией `clubColor` вместо трёх `?? surfaceContainerHighest`»), и
  `PR.md` (дословно та же фраза) заявляют, что унифицированы все три места — на деле осталось
  правило #3, дублирующее логику `clubColor` вручную третий раз.
  Сценарий отказа: роль запасного цвета в теме меняется (например, на `outlineVariant` для
  лучшего контраста с формой) — правится только `clubColor`; `club_monogram.dart` и
  `squad_rows.dart` подхватывают правку, карточка места на поле («Моя команда», холст шеринга,
  экран сбора состава — все через `_FilledSlot`) продолжает красить свободное место старым
  `surfaceContainerHighest`. Ровно тот молчаливый разъезд монограммы и формы, от которого должен
  был защитить пункт 2.3.
  Фикс: либо прокинуть `hex`-строки (`kitPrimaryColorHex`) в `_FilledSlot` и звать `clubColor`
  там же, либо (дешевле) поднять в `hex_color.dart` вариант `Color clubColorOrDefault(BuildContext,
  Color? parsed)`, которым `SquadSlot.build` посчитает `kit`/`trim` один раз и передаст уже
  готовый `Color`. Второе не меняет сигнатуру `_FilledSlot`.

🟡 **Minor** `.claude/tasks/QFL-W10/PR.md` (раздел «Проверки перед PR») — количественное
расхождение между текстом и кодом ветки.
  Проблема: «`ds-parity` — пять мелких дублей сведены здесь же, остальное в бэклоге выше» — из
  пяти пунктов чек-листа `checks/final-ds-parity.md` («Что чинить перед PR») полностью выполнены
  три (2.1 `BenchOrderMark`, 2.2 `OpponentLabel`, 3.1 `Semantics(header: true)`), 2.3 выполнен на
  2/3 (см. находку выше), 2.4 не выполнен вовсе (см. находку выше). Это единственный текст,
  который увидит ревьюер по инструкции задачи, и он переоценивает объём сделанного.
  Фикс: поправить формулировку на «четыре из пяти» и явно назвать `_SwapHint` как перенесённый в
  бэклог (или, лучше, просто доделать 2.4 — это одна строка, дешевле правки текста).

🟡 **Minor** `mobile/lib/core/widgets/bench_order_mark.dart` + два места вызова
(`squad_field.dart:858-863`, `squad_rows.dart:249-254`) — семантическая обёртка не переехала в
виджет, как предписывал рецепт миграции.
  Проблема: ds-parity §2.1 отдельно оговаривал: «Семантическая обёртка уезжает внутрь виджета и
  перестаёт копироваться» — по образцу `Armband`, у которого `Semantics(label: full, child:
  ExcludeSemantics(...))` целиком лежит внутри `armband.dart`. `BenchOrderMark` эту обвязку
  внутрь не взял: оба call-site по-прежнему вручную оборачивают `Semantics(label:
  l10n.fantasyBenchOrderSemantics(n)) → ExcludeSemantics` вокруг виджета — то есть ровно та
  дословная копия, которую пункт 2.1 называл проблемой («скопирована дословно в оба файла»),
  осталась скопированной, просто теперь вокруг общего виджета вместо приватного класса.
  Сегодня обе копии идентичны и корректны — функционального дефекта нет, — но риск, ради которого
  заводился `OpponentLabel` («забыть связку на четвёртом месте — скринридер прочитает по
  буквам»), для `BenchOrderMark` не снят: третий потребитель может повторить копию без обёртки
  и не сломать ни один текущий тест.
  Фикс: перенести `Semantics(label: ..., child: ExcludeSemantics(...))` внутрь
  `BenchOrderMark.build`, добавив параметр `String Function(int order)? semanticsLabel` или сразу
  `AppL10n`-зависимость (как у `OpponentLabel`, который берёт `l10n` из `context` сам).

⚪ **Nit** `mobile/lib/core/widgets/club_monogram.dart:36-37`, `mobile/lib/core/theme/
hex_color.dart:33-34`, `mobile/lib/features/fantasy/widgets/squad_rows.dart:198` — три из восьми
тронутых dart-файлов не прогнаны через `dart format` (проверено `dart format --output=none
--set-exit-if-changed`, все три меняются на чисто косметический перенос строк). Не влияет на
`flutter analyze` (baseline 0 не нарушен, команда `lint` в `pipeline.config.md` — только
`flutter analyze`), но расходится с остальным отформатированным кодом репозитория.
  Фикс: `dart format mobile/lib` перед коммитом.

## Что подтверждено без замечаний

- `OpponentLabel` (`features/fantasy/widgets/opponent_label.dart`) — образцовая миграция:
  семантика (`Semantics` + `ExcludeSemantics`) полностью внутри виджета, различия мест показа
  (кегль через `style`, `textAlign`/`maxLines`/`overflow` через `isTight`) сохранены дословно по
  всем трём call-site (`squad_field.dart` — `isTight: true` + `labelSmall`, `squad_rows.dart` —
  дефолты, `player_panel_sheet.dart` — `bodyMedium` без `isTight`). Поведение нигде не изменилось
  там, где менять не собирались.
- `Semantics(header: true)` у `player_panel_sheet.dart:227` (`_Head`) — сделано ровно так, как
  предписывал ds-parity §3.1, без конфликта с окружающим `MergeSemantics`/`Semantics(value: ...)`
  у цены рядом (`:249`) — независимые узлы, не пересекаются.
- Радиус общего кода: `clubColor` — новая функция, только дописана в `hex_color.dart`; остальные
  четыре импортёра файла (`team_emblem.dart`, `team_emblem_sheet.dart`, `standings_table.dart`,
  `zone_legend.dart`) её не зовут и не затронуты. `club_monogram.dart` — единственный импортёр
  вне фэнтези, и его правка чисто эквивалентна прежнему выражению (тот же fallback-цвет).
  Экраны вне фэнтези не задеты.
- Явная нестыковка кегля знака автозамены (17pt в списке против 11pt на поле, находка ds-parity
  2.1) исчезла намеренно и корректно: `BenchOrderMark` красит цифру `labelSmall` в обоих режимах
  — это и есть унификация, которую просил чекер, а не регрессия. Явный `copyWith(color:
  onSurfaceVariant)` избыточен (тот же цвет уже задан в `labelSmall` через `AppColors.
  textSecondary`, на который смаплен и `colorScheme.onSurfaceVariant`), но не меняет картинку.
- `squad_assembly_test.dart` (`testWidgets('на месте линии стоит форма клуба, а не фото
  игрока')`) реально закрепляет решение STAGES.md: оба провайдера-рубильника (`playerPhotosEnabled
  Provider`, `clubKitImagesEnabledProvider`) выставлены в `true` — то есть тест бьёт худший
  случай (фото включено, но всё равно не должно показываться), а не полагается на дефолтный
  выключенный флаг. `expect(find.byType(ClubKit), findsWidgets)` +
  `expect(find.byType(PlayerAvatar), findsNothing)` — откат на `PlayerAvatar` в `AssemblyField`
  или удаление `ClubKit` из карточки сбора уронят тест. Соответствует whole-branch-finding из
  `checks/final-pro-review.md` (вариант «а»: оставить форму, зафиксировать тестом).
- `2.5` (`NoticeCard.line`) и `3.5` (перенос `PositionRow`) — не сделаны, но это пункты
  «Желательно», не «Обязательно перед PR» (ds-parity сам их так и маркирует); отсутствие не
  расходится с журналом — `STAGES.md`/`PR.md` их и не заявляют выполненными.
- Конвенции CLAUDE.md: новых пользовательских строк вне ARB нет (`BenchOrderMark`,
  `OpponentLabel` строк не заводят сами), цвета/отступы — токенами или ролями темы, бизнес-логики
  во виджетах не добавлено, комментарии по-русски.
- `6d5dd53` (`PR.md` + `STAGES.md`) кода не содержит, ревью как код не проводилось.

## Проверено (диф хвоста)
`git diff e90e6d0...HEAD` построчно по каждому изменённому/новому dart-файлу (не только хунки);
сверка с прескрипциями `checks/final-ds-parity.md` §«Что чинить перед PR» (2.1–2.5, 3.1) один к
одному; сверка `STAGES.md` и `PR.md` на предмет расхождений с фактическим кодом; grep-радиус
`hex_color.dart`/`club_monogram.dart` по всему `mobile/lib`; `dart format --set-exit-if-changed`
по восьми тронутым файлам; чтение `squad_assembly_test.dart` и проверка, что он падает при
возврате `PlayerAvatar` (по составу assert'ов, без реального прогона регрессии). Не входило:
повторный прогон `flutter analyze`/`flutter test`/backend-команд (баз given as green on HEAD и не
менялись этим дифом), security-review/i18n-sweep/dead-code/deps-audit (не в фокусе хвоста, диф
их зоны не затрагивает).

## Вердикт
**Request changes.** Обе Major-находки — это не новые баги, а обязательные пункты собственного
чек-листа задачи (`ds-parity` §2.3, §2.4), которые коммит `d765278` заявил выполненными (в
`STAGES.md` и `PR.md`), но выполнил частично или не выполнил вовсе. Дефекта в рантайме сегодня
нет (цвета совпадают случайно), но именно это и есть предмет находок: скрытая хрупкость,
которую и должен был устранить сам дедуп-проход. Фикс обоих — по одной-две строки в
`fantasy_screen.dart` и `squad_field.dart`, плюс поправка формулировки в `PR.md`. Minor-находки
(семантика `BenchOrderMark`, `dart format`) можно оставить на усмотрение автора.
