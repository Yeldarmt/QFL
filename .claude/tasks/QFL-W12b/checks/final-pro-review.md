# pro-review — QFL-W12b, финал (весь бранч)

База: `git diff 7bf22d5..HEAD` (merge-base с `main`), 2 коммита (`ad852c7` этап 1 «сетка FDR», `c22e684`
этап 2 «прайс-лист своим экраном»), 30 файлов, дерево чистое. Режим: whole-branch (не `--stage`) —
цель прогона по инструкции оркестратора: дубли МЕЖДУ этапами и согласованность решений по задаче
целиком, а не то, что уже проверено `--stage`-прогонами.

Независимо перепроверено на HEAD (не со слов STAGES.md):
- `flutter analyze` → No issues found.
- `flutter test` (весь пакет) → 705 passed, 1 skipped (684+1 базлайн главной + 21 новых тестов
  задачи — совпадает с суммой стадийных приростов).
- Рабочее дерево == HEAD (`git status --short` — только несвязанный `.claude/tasks/QFL-W13/`).

## Что уже проверено `--stage`-прогонами (не повторяю как новое)

- Этап 1 (`stage-1-pro-review.md`): Approve, 0 находок; дедуп `fixtureGridBands`, радиус правки
  `home_screen.dart` на `AppRoutes.matches`/`navMatches`.
- Этап 2 (`stage-2-pro-review.md`): Approve with comments, 1 minor (кнопка «Тазалау» листа фильтров
  молча откатывала сортировку) — исправлено в рамках того же прогона, тест добавлен. Вынос
  `PriceListRow`/`ClubFilterChip`/`SortFilterChip`/`PlayerCalendarSection`/`CalendarRow` из приватных
  в публичные подтверждён построчно (оба места вызова).
- `stage-1-ds-parity.md`, `stage-1-i18n-sweep.md`, `stage-2-dead-code.md`, `stage-2-i18n-sweep.md` —
  каждый в своей рубрике, не дублирую.

## Специально проверенное по заданию (видно только целиком)

**1. `PriceListRow`/`ClubFilterChip`/`SortFilterChip` vs `player_picker_sheet.dart`.**
Прочитан целиком `player_picker_sheet.dart` (HEAD) — `_Filters` вызывает публичные
`ClubFilterChip`/`SortFilterChip` из `price_filter_chips.dart`, `ListView.builder` строит публичный
`PriceListRow` из `price_list_row.dart`. Второй, не сведённой копии нет: старых приватных
`_ClubFilterChip`/`_SortFilterChip`/`_PlayerRow` в файле не осталось (diff показывает −271 строк
ровно на их месте). Подтверждаю чтением, не только словами stage-2-отчёта.

**2. Переиспользование FDR-цвета.** `fixture_difficulty_screen.dart:_ClubRow` и
`price_list_row.dart:PriceListRow` (через `_PriceListItem` → `playerCalendarProvider` →
`CalendarRow`, `player_facts.dart`) оба красят соперника одним и тем же виджетом `OpponentLabel`
(`widgets/opponent_label.dart`), который читает `fixtureDifficultyProvider` → `/config/` одним
Provider на всё приложение. Второго параллельного расчёта уровня/цвета нет ни в одном из двух
экранов — оба лишь передают `Opponent`/`CalendarRound` дальше в общий виджет.

**3. Входы с дома и из `TransfersScreen`.** `home_screen.dart`: «Сложность соперника»
(`Icons.grid_on_outlined`) и «Прайс-лист» (`Icons.list_alt_outlined`) — оба `ListTile` с
`trailing: chevron_right`, оба `context.push(...)` (согласовано друг с другом и с соседним
`clubBattle`, у которого осознанно `go` — другой таб, не задет этим дифом). Кнопка AppBar
`TransfersScreen` — тот же `Icons.list_alt_outlined`, тот же `context.push(AppRoutes.fantasyPriceList)`,
тултип — тот же `l10n.fantasyPriceListTitle`, что и заголовок листа дома. Согласовано.

**4. Именование роутов/ARB-ключей.**
Роуты: `fantasyFixtures`/`fantasyPriceList` — оба по паттерну `fantasy<Feature>`, как соседние
`fantasyTransfers`/`fantasyPoints`. Согласовано.
ARB — расхождение стиля между этапами, см. находку ниже.

## Находки (новые, видны только на целой ветке)

🟡 **Minor** — `mobile/lib/l10n/arb/app_*.arb` — `fixtureDifficultyTitle` (этап 1, без префикса
`fantasy`) vs `fantasyPriceListTitle` (этап 2, с префиксом `fantasy`) — расхождение стиля именования
заголовка экрана между двумя этапами одной задачи.
  Проблема: у существующих в проекте заголовков экранов-сиблингов той же ветки фэнтези нет
  префикса `fantasy` (`transfersTitle`, `clubBattleTitle`, `pointsTitle`) — этап 1 (`fixtureDifficultyTitle`)
  следует этому паттерну, этап 2 вводит новый вариант (`fantasyPriceListTitle`), нигде раньше для
  заголовка экрана не встречавшийся (при этом `fantasy`-префикс в проекте используется, но для
  элементов ВНУТРИ экрана — `fantasyPick*`, `fantasyPanel*`, `fantasyFilter*`, не для заголовка
  самого экрана). Само по себе не ломает функциональность и не дублирует ключ, но два новых
  полноэкранных справочника одной задачи называют свой заголовок по-разному, и следующий этап,
  копирующий паттерн, скопирует любой из двух с вероятностью 50/50.
  Фикс: не блокер для этой ветки — либо переименовать `fantasyPriceListTitle` → `priceListTitle`
  (ломает совместимость ключа только внутри Dart-кода этой же ветки, не контракт), либо явно
  зафиксировать в STAGES.md/памяти проекта, что заголовки полноэкранных справочников фэнтези с этой
  задачи получают префикс `fantasy`, чтобы `fixtureDifficultyTitle` стал исключением по историческим
  причинам, а не образцом для следующего расхождения.

Других находок, видимых только на целой ветке, не нашёл. Отдельно проверил и отбросил:
- Радиус изменения `test/support/fixtures.dart:roundFixture()` (общая тестовая фикстура, добавлены
  опциональные `homeDifficulty`/`awayDifficulty`) — есть внешние вызовы вне этого дифа
  (`my_team_test.dart`, `player_panel_test.dart`), но поля опциональны, по умолчанию `null`, а
  полный прогон `flutter test` (705/705, кроме 1 skip) подтверждает: ни один внешний тест не сломан.
- `league_time.dart:formatDate` (новый метод, этап 1) — используется только в
  `fixture_difficulty_screen.dart:_RoundHeader`, второго значения не задаёт, дублирования с
  `formatDayAndTime`/`formatTime` нет (разный набор полей по разным причинам, не два способа
  посчитать одно и то же).
- Дедуп между этапами по данным (`fixture_grid.dart`, `FixtureDifficultyScreen`) против добавлений
  этапа 2 — пересечений не нашёл, тот же вывод, что и в stage-2-отчёте, подтверждён повторно на
  целом дифе.

## Вердикт: Approve with comments

Severity: 🔴 critical: 0 · 🟠 major: 0 · 🟡 minor: 1 (новая, только на целой ветке) · ⚪ nit: 0

Оба этапа сведены корректно: строка прайс-листа и её чипы — один набор публичных виджетов на два
места вызова, а не вторая копия; FDR-цвет — один Provider и один виджет-разбор на оба новых экрана;
входы с дома и из трансферов согласованы по паттерну навигации и тултипам друг с другом и с
соседними пунктами списка; `flutter analyze`/`flutter test` на HEAD чистые. Единственное новое
замечание целого прогона — стилистическое расхождение именования заголовка экрана в ARB между
двумя этапами (minor, не блокер). Рекомендация: смержить, минор — по желанию, тем же PR или
отдельной строкой правки.

## Фикс minor-находки

`fantasyPriceListTitle` переименован в `priceListTitle` (все три ARB + `price_list_screen.dart`,
`home_screen.dart`, `transfers_screen.dart`) — единый стиль с `transfersTitle`/`clubBattleTitle`/
`fixtureDifficultyTitle` для заголовка целого экрана, `fantasy`-префикс остаётся только за
элементами внутри экрана (`fantasyPick*`/`fantasyPanel*`/`fantasyFilter*`). `flutter analyze` — 0,
`flutter test` — 705 passed/1 skipped после фикса (строки-ассерты тестов не зависели от имени
ключа, только от текста — не тронуты).

## Что проверено

Полный диф `git diff 7bf22d5..HEAD` (30 файлов), каждый изменённый/новый файл в `mobile/lib` и
`mobile/test` целиком: `price_list_row.dart`, `price_filter_chips.dart`, `player_facts.dart`,
`player_panel_sheet.dart`, `player_picker_sheet.dart`, `fixture_difficulty_screen.dart`,
`data/fixture_grid.dart`, `opponent_label.dart` и `fixture_difficulty_providers.dart` (контекст, не в
дифе), `price_list_screen.dart`, `home_screen.dart`, `transfers_screen.dart`, `app_router.dart`,
`app_routes.dart`, все три ARB, `league_time.dart`, `test/support/fixtures.dart`; независимый прогон
`flutter analyze` и `flutter test` на чистом HEAD (не на рабочем дереве с возможными незакоммиченными
фиксами); радиус изменения общей тестовой фикстуры `roundFixture()` на внешних потребителей вне
дифа. Прошлые `--stage`-находки не повторял, только сверил, что они закрыты (кнопка «Тазалау» —
исправлена, тест добавлен, подтверждено чтением текущего кода листа фильтров).
