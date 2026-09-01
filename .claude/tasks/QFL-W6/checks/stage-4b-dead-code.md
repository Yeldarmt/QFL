# Dead code — QFL-W6, этап 4b «Правка состава»

База сравнения: `git diff ca85677` + untracked (`unsaved_changes.dart`, `squad_draft.dart`,
`squad_problem_label.dart`, `squad_draft_providers.dart`, `squad_selection_bar.dart`,
`test/features/fantasy/{squad_draft_test,squad_edit_test}.dart`).

**Итог: 0 удалить / 0 под вопросом.**

## Находки

Ничего осиротевшего не найдено. Ниже — что именно смотрел и как проверял.

### Переписанный `widgets/squad_field.dart`
- Старый `_Notice({icon, locked})` → новый `_Notice({icon, text, isAlert})`: старый параметр
  `locked` нигде за пределами этого приватного класса не использовался (класс приватный, файл
  один) — не орфан, просто заменённая сигнатура.
- `l10n.fantasyRoundLocked` и `l10n.fantasyInherited`, которые раньше читались *внутри*
  `_Notice`, теперь передаются строкой снаружи (`_Notice(text: l10n.fantasyRoundLocked)`
  в `squad_field.dart:91`) — ключи не потеряли читателя, просто сместилась точка вызова.
  Проверено: `grep -rn "l10n\.fantasyRoundLocked" lib` → 2 хита (squad_field.dart и
  преэкзистентный `deadline_countdown.dart`, вне этого дифа); `fantasyInherited` → 1 хит,
  тот же squad_field.dart.
- Новые `SquadSlot`-параметры (`isCaptain`, `isViceCaptain`, `benchOrder`, `isSelected`) —
  все передаются из `_playerSlot()` внутри того же файла. Проверено чтением полного дифа
  файла: других конструкторов `SquadSlot(...)` в дереве нет (`grep -rn "SquadSlot(" mobile/lib`
  — только сам файл).
- `_SlotBuilder` / `_EditableSlot` — оба используются (`_PositionRow.slotOf`,
  `_BenchRow.slotOf`); `_EditableSlot` собирается только когда `editing != null`.
- `player.isCaptain` / `player.isViceCaptain` (поля сгенерированной модели `SquadPlayer`),
  которые раньше читались прямо в `SquadSlot`, теперь используются в `squad_layout.dart:72-73`
  (`_armband`) и `squad_draft.dart:87-88` — поля модели не осиротели, переехал только
  наблюдатель. Проверено: `grep -rn "\.isCaptain\b\|\.isViceCaptain\b" lib` (исключая
  сгенерированный `*.freezed.dart`) — используются также в `features/matches/widgets/
  match_lineups.dart:119` (независимый экран, не тронут этим дифом).

### `data/squad_layout.dart` (+2 поля, +хелпер)
- `captainId` / `viceCaptainId` — читаются в `squad_field.dart` (`layout.captainId`,
  `layout.viceCaptainId`) и пишутся также из `SquadDraft.layout` (`squad_draft.dart`).
- Приватный `_armband()` — используется дважды в этом же файле (`captainId:`, `viceCaptainId:`
  в `SquadLayout.of`).

### `widgets/team_header.dart` (+3 параметра)
- `isDirty` / `isSaving` / `onSave` — все передаются из `fantasy_screen.dart` при
  конструировании `TeamHeader(...)`. Проверено чтением диффа `fantasy_screen.dart`.

### `core/router/app_shell.dart` → `ConsumerWidget`
- `unsavedChangesProvider` читается в новом `_select()`; `_confirmLeaving()` вызывается
  оттуда же. Оба приватных метода использованы, недостижимых веток нет (`if (!isSameTab &&
  ref.read(...))` → `await _confirmLeaving` → `return` при отказе — реальная ветка, не мёртвая).

### Новые файлы (untracked) — все с живыми импортёрами
Проверено `grep -rln "<module>.dart'" mobile/lib`, исключая сам файл:
- `core/navigation/unsaved_changes.dart` ← `app_shell.dart`, `squad_draft_providers.dart`
- `features/fantasy/data/squad_draft.dart` ← `fantasy_screen.dart`, `squad_draft_providers.dart`,
  `squad_problem_label.dart`, `widgets/squad_field.dart`
- `features/fantasy/data/squad_problem_label.dart` ← `fantasy_screen.dart`, `widgets/squad_field.dart`
- `features/fantasy/squad_draft_providers.dart` ← `fantasy_screen.dart`
- `features/fantasy/widgets/squad_selection_bar.dart` ← `fantasy_screen.dart`

### ARB-реестр (198→224 ключа в базе сравнения; 20 новых в этом дифе)
Полная сверка скриптом по всем трём локалям (`app_ru/en/kk.arb`, по 224 ключа каждая,
множества ключей идентичны — `ru-en diff: set()`, `ru-kk diff: set()`):
для каждого ключа `grep -rln '\bKEY\b' lib`, исключая сам файл определений
(`lib/l10n/app_l10n*.dart`) — **0 ключей без читателя**, включая:
- 20 новых: `fantasySave`, `fantasySaved`, `fantasySaveFailed`, `fantasyUnsavedNotice`,
  `fantasySquadProblemGoalkeeper/Defenders/Forwards/Captain/ViceCaptain`, `fantasySwapHint`,
  `fantasyCaptainFromStarters`, `fantasyMakeCaptain`, `fantasyMakeViceCaptain`,
  `fantasyCancelSelection`, `fantasyLeaveTitle/Body/Confirm/Stay`,
  `fantasyBenchOrderSemantics`, `fantasyPlayerSelected` — каждый ровно 1 вызов
  (`squad_field.dart`, `squad_problem_label.dart`, `squad_selection_bar.dart` или
  `app_shell.dart`).
- Все пре-существующие ключи, которые могли лишиться читателя из-за переписывания
  `squad_field.dart` (`fantasyStartersTitle`, `fantasySquadCount`, `fantasyBenchTitle`,
  `fantasyCaptain(Short)`, `fantasyViceCaptain(Short)`, `fantasyRoundLocked`, `fantasyInherited`,
  `fantasySquadEmptyTitle/Body`) — по-прежнему читаются.

### Ассеты
Диф не добавляет и не удаляет ассетов (только `.dart` и `.arb`) — раздел неприменим.

## Под вопросом
Пусто — все находки по разделу «переписанные места» подтвердились как живые за разумное
время; ничего не осталось непроверенным.

## Осознанно оставлено
- `SquadDraft.withCaptain` / `withViceCaptain` называются иначе, чем вызывающие их методы
  контроллера `setCaptain` / `setViceCaptain` (`squad_draft_providers.dart`) — разное
  название по разные стороны границы (модель = «with», контроллер = «set») выглядит как
  несогласованность нейминга, но оба метода вызываются реально; это вопрос для pro-review
  (конвенции нейминга), не dead code.
- `({SquadDraft draft, SquadProblem? refusal}) swap(...)` в `squad_draft.dart`: на ветке
  отказа (`refusal != null`) поле `draft` записи никогда не читается (`squad_draft_providers.
  dart:41` берёт `outcome.draft` только под `if (outcome.refusal == null)`). Само поле не
  мёртвое — оно нужно на успешной ветке той же записи, — просто на ветке отказа не читается;
  не выношу как находку, это оформление возврата (одна форма записи на два исхода), а не
  осиротевший символ.
- `error_labels.dart` / `enum_labels.dart` (`errorSquadSize`, `matchStatusScheduled` и т.д.) —
  формально попали в «нулевой» промежуточный результат grep из-за собственной ошибки
  скрипта (`--exclude-dir=l10n` случайно резал и `core/l10n/`, не только `lib/l10n/`);
  после исправления фильтра оба файла показывают штатное использование через `switch`.
  Упоминаю, чтобы не выглядело замалчиванием — эти ключи вне зоны этого дифа (файлы не
  менялись), живые.
