# QFL-W11 — этап 1 «Экран трансферов» — pro-review

База сравнения: `git diff ae0c152` (mobile/) + 6 новых файлов, читанных напрямую.
Проверено: `flutter analyze` — 0 issues (подтверждено запуском); `flutter test` — 619 passed,
1 skipped (подтверждено запуском, включая целевые
`transfers_and_chips_test.dart`, `player_panel_test.dart`, `arb_completeness_test.dart`).

## Сводка
🔴 critical: 0
🟠 major: 0
🟡 minor: 2
⚪ nit: 1

## Находки

- 🟡 minor — `mobile/lib/features/fantasy/transfers_screen.dart:258-265` и
  `mobile/lib/features/fantasy/fantasy_screen.dart:363-369` — метод `_affordable` продублирован
  почти дословно (расчёт остатка бюджета без ушедшего игрока) в двух `ConsumerStatefulWidget`.
  Сам этап явно свёл в общее `HeaderFact` и `SquadViewSwitch`, но эту логику — денежную
  арифметику, а не вёрстку (§11: бизнес-логика не в виджетах) — пропустил. Фикс: вынести в
  `squad_summary_providers.dart` как чистую функцию/провайдер
  (например `Money? affordableWithout(WidgetRef ref, {int? without})`) и вызывать из обоих
  экранов.

- 🟡 minor — `mobile/lib/l10n/arb/app_ru.arb` (`transfersCostExplained`) и
  `mobile/lib/l10n/arb/app_kk.arb:1953` — новая строка подставляет число `{penalty}` в
  фиксированную словоформу («−{cost} очка» без плюрализации), хотя соседние ключи в том же
  файле для точно такого же случая (число очков) используют ICU-плюрализацию
  (`fantasyTransferCost`: `{cost,plural,one{...}few{...}many{...}other{...}}`,
  `fantasyTransfersMade` аналогично). Сегодня это не баг — `transferPenalty` всегда `4`, и «4
  очка» грамматически верно, — но конвенция та же самая, что уже сведена в этом же файле, и
  если правило начисления штрафа изменится (см. §11 — правила должны жить в БД, а не в коде;
  клиентский `transferPenalty` и так признанный дубль «для UX»), строка "1 очко"/"5 очков"
  прочитается неверно, а тест на грамматику этого не поймает. Фикс: заменить на
  `"{penalty,plural,one{−{penalty} очко}few{−{penalty} очка}many{−{penalty} очков}other{−{penalty} очков}}"`
  (и аналогично для kk/en, где формы вырожденные, но плейсхолдер должен остаться `int`).

- ⚪ nit — `mobile/lib/features/fantasy/data/transfer_diff.dart:63` — геттер `TransferDiff.isEmpty`
  нигде не используется (ни в `transfers_screen.dart`, ни в `transfer_confirm_sheet.dart`,
  ни в тестах). `flutter analyze` его не ловит, потому что это публичный API класса. Оставлен,
  видимо, «на будущее» — либо удалить, либо подключить (например, погасить кнопку «Далее» явно
  через него вместо отдельной проверки `diff != null`, если это то же самое условие).
  Отдельный `dead-code`-чекер по плану этапа это тоже найдёт — дублирую, чтобы не потерялось.

## Отдельно на заметку (не дефект, для user-review)
- Критерий приёмки STAGES.md, этап 1: «WHEN экран открыт на туре без правок … кнопка «Далее»
  **неактивна**». Реализация (`transfers_screen.dart:198-214`, комментарий «Кнопки нет вовсе, а
  не погашена») вместо этого **скрывает** кнопку целиком, когда `isDirty == false`, и гасит её
  (disabled), только когда есть правки, но схема их отклоняет (`problem != null`). Это осознанное
  и внутренне непротиворечивое решение (сформулировано в самом коде), тест
  `без правок подтверждать нечего, с правкой кнопка оживает` его закрепляет, но буквально
  расходится с формулировкой критерия («неактивна» ≠ «отсутствует»). Не блокирует ревью, но
  стоит явно свести на user-review/kickoff-журнале, чтобы формулировка AC не разошлась с кодом
  молча.

## Проверено адверсариально (подтверждено чтением кода и/или прогоном)
- Второго пути записи состава нет: `squadDraftProvider.notifier.save()` вызывается только из
  `fantasy_screen.dart:401` и `transfers_screen.dart:284`; на `transfers_screen.dart` запись
  идёт только после `showTransferConfirm` → `true`.
- Второй формулы штрафа нет: `TransferDiff.of` берёт готовый `TransferPreview` и не считает
  цену сам (`transfer_diff.dart:44`, `transfer_confirm_sheet.dart` использует `diff.preview`).
  `transferPenalty`/расчёт цены — не новый код этого этапа (переиспользован как есть).
  `TransfersHeader` и `TeamHeader` берут число трансферов/цену из одного и того же
  `TransferPreview`/`freeTransfers`, второй формулы нет.
- Замена с «Моей команды» действительно убрана целиком: `fantasy_screen.dart` — `_replace` и
  параметр `preview`/`onReplace` у `TeamHeader`/`PlayerPanelActions` удалены; кнопка теперь
  `PlayerPanelActions.squad(..., onTransfers: () => context.push(AppRoutes.fantasyTransfers))`.
  `showPlayerPicker` не удалён и остаётся входом сбора состава (`_onAssemblySlot` в
  `fantasy_screen.dart`) — по решению kickoff.
  `PlayerPanelActions` теперь два именованных конструктора (`.squad`/`.transfers`) с
  непересекающимися наборами колбэков (`null` вместо неиспользуемых) — читается однозначно,
  тест `player_panel_test.dart` проверяет отсутствие кнопки «Ауыстыру» на «Моей команде» и
  переход на трансферы.
- Блока фишек в шапке трансферов нет: `TransfersHeader` не содержит `showChipsSheet`/чипов
  вовсе, лист фишек остаётся только на «Моей команде».
  Wildcard: тест `Wildcard в туре обнуляет цену трансферов` подтверждает нулевую цену при двух
  заменах и одном бесплатном.
  «Add Player» не заведена: у `_Board` нет пути добавления игрока в свободное место, только
  `_replace` (замена существующего).
  «Add Player»/сбор состава: при несобранном составе (`draft == null`) экран показывает
  `StatusView` с кнопкой на «Мою команду», а не форму сбора — сбор туда не переехал.
- Цена на карточке места и в строке списка — из одного и того же `PriceCatalog` (`SquadField`/
  `SquadSlot`/`SquadRows`/`_SquadRow`), с `Semantics`+`ExcludeSemantics` для скринридера в обоих
  местах, дефолт `PriceCatalog.empty` — «Моя команда» цену не запрашивает (не передаёт `prices`)
  и её не показывает, что подтверждено тестом `карточка места показывает цену игрока`.
  Дедуп подтверждён: `HeaderFact` вынесен из `TeamHeader`, `SquadViewSwitch` — из
  `fantasy_screen.dart` (`_ViewModeSwitch` удалён), оба используются на обоих экранах.
- `flutter analyze` — 0 замечаний (запущено заново). `flutter test` (весь набор) —
  619 passed, 1 skipped, совпадает с заявленным в STAGES.md.
- ARB: kk/ru/en синхронны по составу ключей (`arb_completeness_test.dart` зелёный),
  осиротевший `fantasyTransferSummary` вычищен во всех трёх локалях одновременно.
- Хардкода строк/цветов/отступов в шести новых файлах не найдено (grep по `Text('`,
  `Color(0x`, числовым `EdgeInsets`).

## Вердикт
**Approve with comments.**

Что проверено: диф этапа 1 (`git diff ae0c152` по `mobile/` + 6 новых файлов, все прочитаны
целиком), соответствие пяти решениям kickoff и десяти критериям приёмки STAGES.md, дедуп с
`reuse_baseline` (`HeaderFact`, `SquadViewSwitch`, отсутствие второго пути записи и второй
формулы цены), конвенции CLAUDE.md (бизнес-логика вне виджетов, ARB, тема), реальный прогон
`flutter analyze` и `flutter test` (полный набор, 619/1). Не проверялось: dead-code (отдельный
шаг пайплайна, `TransferDiff.isEmpty` вынесен отдельной строкой на всякий случай),
i18n-sweep как отдельный формальный проход, рантайм на эмуляторе (design_source: none, экран
закрывается user-review).
