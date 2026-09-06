# DS parity — QFL-W7, финальный проход по ветке

База сравнения: `git diff 38207df..HEAD` (вся ветка `feature/QFL-W7-push-share-landing`, десять этапов,
дерево чистое). Контекст: `mobile/` — 26 файлов в `lib/features/` и 40 в `lib/core/`.

Кита как отдельного пакета у проекта нет (`pipeline.config.md` → `ui_lib: —`); его роль играют
`mobile/lib/core/widgets/` (17 виджетов, 939 строк) и `mobile/lib/core/theme/`
(`AppColors`, `AppSpacing`, `AppRadius`, `AppSizes`, `AppTypography`, `AppTheme`). Материал-примитивы
Flutter заменять не требуется — периметр только `features/` ↔ `core/`.

**Предусловие «свежесть кита» выполняется тривиально:** кит лежит в этом же репозитории, на этой же
ветке. Класс ошибки «компонент есть в ветке кита, но нет в установленном пакете» здесь невозможен —
`git status` чист, рефы сверять не с чем.

**Лендинг вне периметра** — своя разметка, свои стили, ни строки общего кода с приложением
(проверено: `grep AppColors landing/` пуст, в `landing/components/` и `landing/pages/` ноль hex-литералов).
Одна заметка про него — в §7.

Прогон: четыре параллельных breadth-свипа субагентами (листы; заголовки секций; шесть отложенных
долгов W6; новый код недели 7 и §8-хардкод) плюс ручная сверка счётчиков по коду.

---

## Итог

| Направление | Вердикт |
|---|---|
| §8-хардкод в дифе W7 | **0 нарушений** — ни одного `Color(`, `TextStyle(`, числового `EdgeInsets`/`BorderRadius` |
| Новые дубли, заведённые неделей 7 | **0 виджетов** — но четыре «ползучих» дубля выросли на копию каждый (§4) |
| `SheetHeader` + `showAppSheet` | 5 листов, копий не прибавилось; расходятся по шести осям; **правится 5 файлов, тесты не ломаются** |
| `SectionTitle.inset` | было 2 голых `Text(titleMedium)`, **стало 4** — неделя 7 удвоила; правится кит + 4 call-site'а |
| Шесть долгов W6 | `AsyncView` не вырос (14), `SingleFieldForm` не вырос (3); **выросли долги №4 и №6** |
| Невыполненное из списка «делать сейчас» W6 | `clubsProvider` (вырос 2→3), `const Divider()`, снятие no-op `copyWith` (9→10), переименование `live_polling.dart` |
| Что неделя 7 сделала правильно | `NoticeCard`, `PointsLine`, `outlinedButtonTheme`, `inputDecorationTheme`, `AppSizes.noticeIcon`, `club_sheet` вместо второй копии |
| Новое семейство под наблюдение | «busy-флаг + гвардия + снек» — **шестая** реализация (`ShareIconButton`) |

**Главный вывод про цену.** Дорогие долги (`AsyncView` — всё-или-ничего на 11 файлов, `SheetHeader`,
`SingleFieldForm`) неделя 7 **не увеличила ни на копию**: пуши, шеринг и мониторинг легли мимо тех
экранов. Выросли ровно те, что стоят по одной строке на call-site и потому просачиваются в каждый
новый файл: заголовок секции (2→4), no-op перекраска (9→10), двойная распаковка `AsyncValue` (2→3),
захват `messenger` до `await` (5→8). Это меняет приоритеты: решение заказчика от 2026-09-03
(«выносы в кит — не в W7») остаётся верным для трёх больших долгов, но три дешёвые правки из списка
«делать сейчас» недели 6 не сделаны, и именно они и разрослись.

---

## 1. `SheetHeader` + `showAppSheet` — 5 листов, разошлись по шести осям

### Факты

Все вызовы листа в приложении — пять, других способов (`showBottomSheet`, `showCupertinoModalPopup`)
нет. `DraggableScrollableSheet` встречается один раз, как каркас внутри `builder`.

| # | Вызов | `isScrollControlled` | `useSafeArea` | Каркас в `builder` | Паддинг |
|---|---|---|---|---|---|
| 1 | `features/onboarding/language_prompt.dart:49` | `true` | **не передан** | `SafeArea` → `Padding` → `Column` | `all(lg)` |
| 2 | `features/leagues/widgets/league_creation_sheet.dart:12` | `true` | `true` | `SafeArea` → `Padding` → `Column` | `fromLTRB(lg, lg, lg, lg + viewInsets.bottom)` |
| 3 | `features/fantasy/widgets/chips_sheet.dart:14` | **не передан (`false`)** | `true` | `SafeArea` → `Padding` → `Column` | `symmetric(vertical: md)` + вложенный `horizontal: lg` |
| 4 | `features/profile/widgets/club_sheet.dart:21` **(W7)** | `true` | `true` | `SafeArea` → `Column` | внешнего нет, `all(lg)` только у шапки |
| 5 | `features/fantasy/widgets/player_picker_sheet.dart:40` | `true` | `true` | `DraggableScrollableSheet(0.9/0.95)`, **`SafeArea` нет вовсе** | `fromLTRB(lg, md, sm, 0)` у шапки |

Шапка написана руками пять раз. `Semantics(header: true)` стоит во всех пяти
(`league_creation_sheet.dart:71`, `language_prompt.dart:88`, `club_sheet.dart:85`,
`player_picker_sheet.dart:178`, `chips_sheet.dart:60`) — доступность нигде не потеряна.

| Файл | Шкала заголовка | Подзаголовок | Отступ до него | Trailing |
|---|---|---|---|---|
| `language_prompt.dart:87-93` | **`titleLarge`** | `bodyMedium` (+ опц. `bodySmall`) | `AppSpacing.sm` | нет |
| `league_creation_sheet.dart:70-76` | `titleMedium` | `bodySmall` | `AppSpacing.xs` | нет |
| `chips_sheet.dart:59-65` | `titleMedium` | `bodySmall` | `AppSpacing.xs` | нет |
| `club_sheet.dart:84-90` | `titleMedium` | нет | — | нет |
| `player_picker_sheet.dart:177-186` (`_Header`) | `titleMedium` | `labelMedium` приглушённый | **0** | `TextButton` «убрать» + `IconButton(close)` |

**Шесть осей расхождения:** шкала заголовка (4×`titleMedium` против 1×`titleLarge`), отступ до
подзаголовка (`sm` / `xs` / 0), внешний паддинг (четыре разных выражения), `useSafeArea`,
`isScrollControlled`, наличие `trailing`.

**Копирование обоснования — прямая улика.** Комментарий про `Semantics(header:)` скопирован по
цепочке со ссылками друг на друга: `chips_sheet.dart:57-58` — «как в листе выбора языка и в
прайс-листе», `player_picker_sheet.dart:173-176` — «так же, как в листе выбора языка»,
`league_creation_sheet.dart:69` — «как в остальных». Новый лист недели 7 (`club_sheet.dart:84`)
комментария не несёт вовсе — обоснование при пятом копировании потерялось.

### Что теряет, а что не теряет hand-rolled версия — честно

Не теряется **ничего в рантайме**: `bottomSheetTheme` (`app_theme.dart:99-107`, недели 7 не касалась)
уже держит фон `AppColors.surface`, `surfaceTintColor: transparent` и радиус `AppRadius.lg`, и ни один
из пяти вызовов их не переопределяет. Доступность на месте во всех пяти.

**Про пропущенный `useSafeArea` в `language_prompt` — уточнение к постановке задачи.** Параметра в
вызове действительно нет (единственный из пяти), но `builder` компенсирует его вручную:
`language_prompt.dart:71` возвращает `SafeArea(child: Padding(...))`. То есть **видимого дефекта под
home-indicator нет** — теряется только гарантия уровня route: `useSafeArea: true` оборачивает весь
`ModalBottomSheetRoute`, ограничивая лист и сверху, тогда как внутренний `SafeArea` даёт лишь паддинг
содержимого. При `mainAxisSize: MainAxisSize.min` и коротком `Column` разница не проявляется. Это
расхождение договора, а не баг; чинить одной строкой стоит, но как гигиену, не как дефект.

Обратный случай интереснее: `player_picker_sheet` — единственный лист **без** `SafeArea` внутри, вся
защита у него на внешнем `useSafeArea`. То есть два листа из пяти держат вырез разными механизмами, и
общая обёртка обязана выбрать один.

**Настоящая потеря одна — шкала.** `titleLarge` (22) в `language_prompt` против `titleMedium` (16) в
четырёх: 22 — размер заголовка `AppBar`, то есть первый лист, который видит новый пользователь,
выглядит экраном. Обоснования в коде нет.

### Что выносить и сколько это стоит

Отдельно `AppSheet` (каркас листа целиком) **по-прежнему не выносить** — вердикт недели 6 в силе и
подтверждён: четыре стратегии паддинга, две стратегии высоты, один клавиатурный инсет на пять вызовов
дали бы виджет-переключатель на четыре флага. Выносятся два маленьких куска:

```dart
// core/widgets/sheet_header.dart
/// Шапка модального листа: заголовок, необязательное пояснение, действие справа.
class SheetHeader extends StatelessWidget {
  const SheetHeader({required this.title, this.subtitle, this.trailing, super.key});
}

// core/widgets/app_sheet.dart (или рядом с SheetHeader)
/// Открывает лист с параметрами, одинаковыми для всех листов приложения.
Future<T?> showAppSheet<T>({required BuildContext context, required WidgetBuilder builder});
// useSafeArea: true, isScrollControlled: true — фиксированно
```

Распараметризовать нечего: ни одна из пяти шапок не держит провайдеров, моделей API или фичевых
ARB-ключей — только строки от call-site'а.

**Оценка правок:** 5 файлов на `SheetHeader` (~25 строк удаляется, ~30 добавляется в кит), те же
5 файлов на `showAppSheet`, плюс два решения по существу — `titleLarge` → `titleMedium` в
`language_prompt.dart:90` (нужен ответ: осознанно или разъезд) и `isScrollControlled` в
`chips_sheet.dart` (сейчас `false`, при длинном списке фишек лист упрётся в половину экрана).
`player_picker_sheet` мигрирует дороже остальных: его `_Header` несёт `trailing` и живёт внутри
`DraggableScrollableSheet`.

**Цена по тестам — нулевая.** Тестов, ищущих шапку листа по `Semantics(header:)` или по тексту
заголовка, в `mobile/test/` нет вовсе (проверено грепом по `showModalBottomSheet`, `ChipsSheet`,
`PlayerPicker`, `ClubSheet`, `LanguagePrompt`, `header:` — ноль попаданий по существу).

**Неделя 7 копий не добавила.** `club_sheet.dart` — построчный перенос `_ClubSheet` из
`favorite_club_selector.dart` (сверено `git show 38207df:…`, тело `build` совпадает построчно;
переименован только `_Choice` → `ClubChoice`). Пять листов было, пять осталось. Но у одного из пяти
появился второй потребитель: `push_settings_screen.dart:221-248` зовёт `ClubRow`/`chooseClub` — то
есть вынос этапа 7 отработал ровно так, как ds-parity обычно требует постфактум.

**Вердикт: долг №3 остаётся долгом, цена не выросла.** В закрывающий PR не пускать — два из пяти
листов код W3/W5, а решение заказчика от 2026-09-03 выносы из W7 исключило. Единственное, что стоит
рассмотреть отдельной строкой, — `useSafeArea: true` в `language_prompt.dart:49` и шкала там же:
две строки, ноль риска, и они снимают единственное реальное расхождение из шести.

---

## 2. `SectionTitle.inset` — неделя 7 удвоила число голых копий

### Факты

Кит: `core/widgets/section_title.dart` — `SectionTitle({title, trailing})`, `titleSmall`,
`padding: fromLTRB(lg, sm, lg, 0)`, `trailing` — приглушённый `labelMedium`. Именованного
конструктора или флага «без полей» **нет**. Докстрока прямо объявляет причину выноса: «заголовок
пишут четыре места в двух фичах… вторая копия разошлась бы с первой в размере шрифта раньше, чем это
заметили бы».

**7 call-site'ов кита** в 4 файлах: `leagues_screen.dart:140,146`, `points_screen.dart:202,205`,
`squad_field.dart:112,125`, `assembly_field.dart:46`.

**Руками нарисованные заголовки секции — 5 разных определений:**

| Файл:строка | Форма | Шкала | Паддинг | Вызовов |
|---|---|---|---|---|
| `features/matches/match_screen.dart:129-143` | приватный класс **`_SectionTitle`** | `titleMedium` | `fromLTRB(lg, sm, lg, sm)` | 3 (`:93,97,107`) |
| `features/catalog/widgets/squad_list.dart:53-61` | приватный `_PositionGroup` | `titleSmall` | `fromLTRB(lg, lg, lg, sm)` | по группе амплуа |
| `features/matches/widgets/match_lineups.dart:65-91` | приватный `_GroupTitle` (два режима) | `titleSmall` / `labelMedium` | `fromLTRB(lg, isSubtitle ? md : lg, lg, xs)` | 3 |
| `features/matches/widgets/match_lineups.dart:38-45` | голый `Padding` + `Text` | `titleMedium` | `fromLTRB(lg, lg, lg, sm)` | 2 |
| `features/profile/profile_screen.dart:38`, `:83-86` | голый `Text` | `titleMedium` | родительский `ListView(padding: all(lg))` | 2 |
| `features/profile/push_settings_screen.dart:58-61`, `:142` **(W7)** | голый `Text` | `titleMedium` | тот же родительский `lg` | 2 |

**Голых `Text(titleMedium)` в роли заголовка секции — четыре, и два из них неделя 7 добавила.**
Новой шкалы она не завела (совпала с `profile_screen`), но число копий этого конкретного паттерна
выросло с 2 до 4 — и на этот раз с письменным обоснованием прямо в коде
(`push_settings_screen.dart:50-52`): «`SectionTitle`… несёт собственные поля по бокам и рассчитан на
список без отступов, а здесь тот же `ListView` с полями, что и в профиле». Обоснование верное — кит
дал бы 32 pt по бокам вместо 16 — и именно поэтому подпорку надо снимать в ките, а не по месту.

Под одной ролью сейчас **две шкалы**: `titleSmall` (кит, `squad_list`, верхний уровень
`match_lineups`) и `titleMedium` (4 голых + `match_screen._SectionTitle` ×3 + заголовок команды в
`match_lineups`).

### Что теряется — и одна вещь сверх стиля

Помимо расхождения шкалы есть общий дефект, который виден только при сведении всех мест вместе:
**ни один заголовок секции, включая китовый `SectionTitle`, не несёт `Semantics(header: true)`** —
в отличие от всех пяти шапок листов, где он стоит и отдельно откомментирован. Скринридер читает
заголовки секций обычной строкой, и жест «следующий заголовок» по экрану матча, профиля, состава и
очков не работает. Это не дубль, а дефект доступности, единый для 8+ мест, — и **самый весомый
аргумент за вынос**: одна правка в ките закрыла бы его во всех call-site'ах разом, тогда как сейчас
чинить пришлось бы в пяти определениях.

### Что выносить и сколько это стоит

```dart
// core/widgets/section_title.dart — второй конструктор
/// Заголовок секции в списке, который сам несёт поля (профиль, настройки).
/// Отличается от [SectionTitle] отсутствием горизонтальных полей и размером:
/// `titleMedium` против `titleSmall`.
const SectionTitle.inset({required String title, String? trailing});
```

**Оценка правок:** сначала кит (~8-10 строк: именованный конструктор + `Semantics(header: true)` на
оба), затем 4 call-site'а drop-in (`profile_screen.dart:38,83-86`, `push_settings_screen.dart:58-61,142`).
Дальше по убыванию окупаемости:
- `match_screen._SectionTitle` (16 строк класса + 3 вызова) — упирается в решение по шкале
  (`titleMedium` местный против `titleSmall` кита); механически drop-in после ответа UX;
- `squad_list._PositionGroup` — отличие только в верхнем отступе (`lg` против `sm`);
- `match_lineups._GroupTitle` — **дороже всех и, вероятно, не мигрирует**: у него два смысловых
  уровня (секция и подзаголовок амплуа приглушённым `labelMedium`), а у кита второго уровня нет,
  только слот `trailing` под счётчик.

**Цена по тестам околонулевая.** Тексты заголовков секций виджет-тесты почти не проверяют: ни один
из трёх `_SectionTitle` экрана матча не покрыт, `pointsStarters`/`pointsBench` не проверяются.
Единственное попадание — `push_settings_test.dart:251` (`find.text('Тыныш сағаттар')`), и оно
безразлично к стилю и отступу.

**Вердикт: долг №5, приоритет поднять.** Из всех отложенных это единственный, который неделя 7
удвоила, и единственный, за которым тянется дефект доступности. Правка кита + 4 call-site'а — это
~15 строк и один вопрос к UX (какая шкала канон). В отличие от `AsyncView`, она **не** всё-или-ничего:
`SectionTitle.inset` можно ввести и применить к четырём голым `Text` в профиле и настройках, не
трогая экран матча и составы.

---

## 3. Шесть отложенных кандидатов недели 6 — счётчики на `HEAD`

| # | Кандидат | Копий было (W6) | Копий сейчас | Разошлись? | Правится мест |
|---|---|---|---|---|---|
| 1 | `AsyncView` | 14 | **14** | нет — все 14 ведут себя одинаково | 11 файлов, всё-или-ничего |
| 1б | `CachedBody` | 9 | **10** `RefreshIndicator`, 7 `DataAgeBanner` | нет; **дефект физики закрыт** | те же 11 файлов |
| 2 | `SheetHeader` | 5 | **5** | да, по шести осям (§1) | 5 файлов |
| 3 | `SingleFieldForm` | 3 | **3** | нет; кнопка починена | 3 файла, 5 осей вариативности |
| 4 | Вторичный цвет текста (no-op `copyWith`) | 9 | **10** | — | 10 удалений, ноль риска |
| 5 | `SectionTitle` | 2 голых `Text` | **4** (§2) | да, две шкалы | кит + 4 call-site'а |
| 6 | `runReporting` / `plainNumber` | 5 | **8** | нет | 8 файлов |

### Долг №1 — `AsyncView` + `CachedBody`: **не вырос, дефект внутри него закрыт**

`AsyncError(` — 14 вхождений, ровно столько же, сколько неделю назад. `RefreshIndicator` — 10
реальных call-site'ов (`standings_screen:84,141`, `team_screen:67`, `leagues_screen:119`,
`player_screen:65`, `match_screen:81`, `league_screen:138`, `matches_screen:128`, `fantasy_screen:202`,
`points_screen:143`). Неделя 7 меняла `points_screen.dart` и `fantasy_screen.dart`, но новых копий
шаблона не завела.

**Дефект физики прокрутки из отчёта W6 закрыт — все 7 мест.** `AlwaysScrollableScrollPhysics` —
12 вхождений, и в семи местах рядом стоит объясняющий комментарий («`RefreshIndicator` не
срабатывает, когда содержимое короче…»): `standings_table.dart:62`, `team_list.dart:25`,
`squad_list.dart:27`, `leagues_screen.dart:137`, `player_screen.dart:71`,
`league_standings_table.dart:47`, `points_screen.dart:187`.

Уточнение по авторству: пять из семи файлов **не входят в диф этой ветки** — физика там стояла уже в
`38207df`. То есть фикс закрыли последним коммитом недели 6 (`33f68e7`), а не неделей 7. Для отчёта
это важно ровно в одном: заявленный жест обновления сейчас работает, и заново заводить находку не надо.

**Вердикт: остаётся долгом №1, цена та же.** 11 файлов, из которых неделя 7 трогала два. Отдельный
PR, как и решил заказчик.

### Долг №2 — `SingleFieldForm`: **не вырос, четвёртой копии нет**

Три клона на месте (`team_creation_form.dart`, `league_creation_sheet.dart`, `join_league_screen.dart`).
Неделя 7 формы не заводила — `push_settings_screen` это переключатели, не форма.

Расхождение кнопки, которое W6 просил починить сразу, **починено** (тоже на границе недели 6 — диф
ветки этот файл не трогает): `BusyFilledButton` теперь 5 call-site'ов (`join_league_screen:108`,
`league_creation_sheet:100`, `chips_sheet:205`, `team_creation_form:98`, `team_header:102`), и в
`team_creation_form.dart:95` записано, почему — «из трёх форм с одним полем эта осталась последней».
Остаток — тот же, что и был: `auth/sign_in_screen.dart:107` и `:183`, два голых `FilledButton` при
`state.isBusy` на запросе кода и его проверке. Остальные `FilledButton` в коде — действия внутри
`StatusView`, там это правильно.

### Долг №4 — вторичный цвет текста: **вырос 9 → 10**

`bodySmall` и `labelSmall` уже покрашены в `AppColors.textSecondary` (`app_typography.dart:84,105`),
а `app_theme.dart` задаёт ровно его же в `onSurfaceVariant` — значит `copyWith(color: onSurfaceVariant)`
на этих двух ролях не делает ничего. Таких мест сейчас **десять**:

`leagues_screen.dart:235`, `league_standings_table.dart:70`, `league_card.dart:121`,
`match_timeline.dart:125`, `player_points_tile.dart:71,129`, `team_header.dart:205`,
`round_summary.dart:128`, `chips_sheet.dart:193` — и **новое от недели 7**:
`push_settings_screen.dart:324`. Одиннадцатое место — `team_header.dart:219` — половинчатое:
`labelSmall?.copyWith(color: isAlert ? error : onSurfaceVariant)`, где ветка `error` настоящая, а
вторая — no-op; его правкой не считаю.

Всего мест, красящих текст в `onSurfaceVariant` мимо типографики, — 34. Неделя 7 добавила ещё два, и
эти два законные: `share_card.dart:63` (`titleMedium`) и `round_share_card.dart:61` (`bodyMedium`) —
роли, которые вторичный цвет действительно не несут. То есть подтверждается диагноз W6: половина
случаев — мусор, половина — нехватка роли в теме.

**Дешёвый первый шаг не сделан и стоит десяти удалений**: снять 10 no-op — чистое удаление строк,
ноль изменения пикселей, ноль риска.

### Долг №6 — `runReporting` и `plainNumber`: **вырос 5 → 8**

«Захватить `messenger` до `await` → `try/catch` → снек» — теперь 8 мест в `features/` и `core/widgets/`:
`external_link_button.dart:49`, `league_card.dart:138,170`, `favorite_club_selector.dart:47`,
`fantasy_screen.dart:349` (+`_tell` на `:380`), `chips_sheet.dart:115`, и **новые от недели 7** —
`push_settings_screen.dart:160`, `share_icon_button.dart:34`. (`push_host.dart:65` — свой случай,
показ пуша на переднем плане, не в счёт.)

Родственный счётчик — флаг занятости: `bool _is*` в шести местах
(`join_league_screen:51`, `league_creation_sheet:40`, `chips_sheet:34`, `fantasy_screen:119`,
`team_creation_form:33`, и новый `share_icon_button:23`). Каждый со своей гвардией «второй тап не
проходит» и своим `if (mounted)` в `finally`.

`plainNumber` — **не сделан**: `match_facts.dart:50` по-прежнему пишет
`NumberFormat.decimalPattern(l10n.localeName).format(...)` байт-в-байт как
`core/football/points_format.dart:18-19`, только для посещаемости, а не очков.

**Вердикт: долг низкого приоритета, но растёт быстрее всех.** Дефекта нет — все восемь мест правило
соблюдают. Однако шесть независимых `_isBusy` при живом `BusyFilledButton` в ките — это тот случай,
когда «правило трёх» давно перевыполнено; к неделе 9 будет девять.

### Три пункта «делать сейчас» из недели 6, которые не сделаны

Из девяти пунктов списка выполнено шесть: `ClubLogo` вместо голой `ClubMonogram` (в `features/` ноль
вхождений `ClubMonogram`; три правки — `match_card.dart:65`, `match_header.dart:114`,
`standings_table.dart:127` — сделаны именно этой веткой, этапом 1), физика прокрутки,
`player_picker_sheet.dart:377` → `AppSizes.clubLogoRow`, `AppSizes.emptyStateIcon` (3 места),
`BusyFilledButton` в `team_creation_form`, переезд `live_polling.dart` в `core/time/`.
Плюс `inputDecorationTheme` (этап 1). Мелочь по последнему пункту: файл **переехал, но не
переименован** — W6 просил `core/time/live_refresh_ticker.dart`, лежит `core/time/live_polling.dart`,
хотя класс внутри уже `LiveRefreshTicker` (`:26`). Имя файла разошлось с именем типа; одна строка
`git mv`. **Не сделаны три:**

| Пункт | Статус | Цена |
|---|---|---|
| Производный `clubsProvider` | **не сделан, и вырос 2 → 3** — `ref.watch(teamsProvider).value?.value ?? const <Team>[]` теперь в `favorite_club_selector.dart:30`, `player_picker_sheet.dart:227` и **новом** `push_settings_screen.dart:227` | 7 строк в `catalog_providers.dart` + 3 call-site'а |
| `const Divider()` вместо `const Divider(height: 1)` | **не сделан** — `league_standings_table.dart:50`; `dividerTheme` уже задаёт `thickness: 1, space: 1` | 1 строка |
| Снять no-op `copyWith` | **не сделан, вырос 9 → 10** (выше) | 10 удалений |

Все три — суммарно ~20 строк с нулевым визуальным эффектом, и все три за неделю подросли. Это и есть
довод сделать их сейчас: они дешевле, чем ещё один цикл «отложили — разрослось».

---

## 4. Что неделя 7 добавила своего

### Сделано правильно (в плюс ветке)

| Что | Где | Call-sites | Почему это верный вынос |
|---|---|---|---|
| `NoticeCard` | `core/widgets/notice_card.dart` (этап 7) | 2 (`push_settings_screen.dart:359`, `squad_field.dart:212`) | Закрыл не дублирование кода, а **расхождение токенов**: одна копия брала `secondaryContainer`, другая `surfaceContainerHighest` — в теме это один `AppColors.surfaceRaised`. Сделан слотом (`child`), а не пятью флагами, как предлагалось на этапе 7, — API оказался лучше эскиза |
| `PointsLine` | `core/widgets/points_line.dart` (этап 8, переехал на этапе 9) | **12 вызовов в 2 фичах** — `round_summary.dart:58,66,73,80,85,91` и `round_share_card.dart:78,83,87,93,98,103` | Межфичевый импорт был доказательством, а не догадкой; после переезда `features/share/` тянет его из `core/`, а не из чужой папки `features/fantasy/` |
| `outlinedButtonTheme` | `app_theme.dart:126` (этап 9) | 3 кнопки + все будущие | Третий случай «роль не заполнена → Material подставляет своё»; лечится темой, а не виджетом |
| `inputDecorationTheme` + `_inputBorder` | `app_theme.dart` (этап 1) | 5 полей | Закрытие долга W6, единственная системная дыра темы |
| `AppSizes.noticeIcon = 20.0` | `app_spacing.dart:57` | 1 (`notice_card.dart:56`) | Токен завёлся синхронно с выносом виджета, заменив литерал `size: 20` |
| `ClubRow` / `chooseClub` | `features/profile/widgets/club_sheet.dart` (этап 7) | 2 | Вынос **вместо** второй копии для гостя; `favorite_club_selector.dart` похудел на 97 строк |
| Снятие раскладки с `ExternalLinkButton` | `core/widgets/external_link_button.dart` (этап 9) | 3 | Компонент кита перестал диктовать потребителю вёрстку своего первого call-site'а; причина записана в докстроке |

Ни один из вынесенных виджетов не сделан «под один вызов»: у каждого минимум два потребителя из
разных фич.

### Слои шеринга — дублей внутри недели нет

Проверено построчно: `ShareIconButton` → `RoundShareButton`/`SquadShareButton` → `ShareCard` →
`RoundShareCard`/`SquadShareCard` — это четыре слоя одной пирамиды, а не четыре копии.
`round_share_button.dart:20` и `squad_share_button.dart:23` **не рисуют кнопку сами**, оба строят
`ShareIconButton(onShare: …)` и различаются только тем, какую карточку собрать. `ShareCard`
(`share_card.dart:19-83`) — общий каркас холста с шапкой и подвалом, `child` отдан вызывающему.
Переиспользование кита внутри холста тоже честное: `Armband` и `ClubLogo` взяты как есть, включая
рубильник `club_logos_enabled` (§5.2).

### Что просится под наблюдение, но выносить рано

**`ShareIconButton` (`features/share/share_icon_button.dart`) — место выбрано верно, но семейство
растёт.** Виджет доменно свободен (единственный параметр `Future<bool> Function() onShare`, из
доменного — два ARB-ключа), но оба его потребителя внутри `features/share/`, поэтому по прецеденту
`club_sheet` он остаётся локальным — до появления третьей кнопки шеринга вне фичи. Важнее другое:
это **шестая** реализация механики «занят → гвардия от второго тапа → снек при отказе →
`if (mounted)` в `finally`», при живом `BusyFilledButton` в ките, который делает ровно это для
`FilledButton`. Дублем не является (`IconButton` против `FilledButton` — разные виджеты), но это
прямой аргумент к долгу №6.

**`_CategoryTile` (`push_settings_screen.dart:179-218`) — не выносить.** Пять вызовов, но все внутри
одного экрана и все читают `PushCategoryKey`/`pushPreferencesProvider`/`sessionProvider` и правило
§4.5 «гостю показать, но не дать переключить». Внешнего потребителя ноль. Пересмотреть, если у
профиля появится второй экран настроек — тогда `core/widgets/setting_switch_tile.dart`.

**`_QuietHours`, `_DeviceClubRow`, `_SystemOffNotice`, `UpdateGate`, `UpdateRequiredScreen`** —
фичевые/доменные, в кит не просятся; `UpdateRequiredScreen` корректно построен на `StatusView`,
а `UpdateGate` следует уже сложившемуся идиому `AccountGuard`.

### Открытые находки этапов, не закрытые к `HEAD`

| Находка | Откуда | Статус |
|---|---|---|
| `_maxSlot = 68.0` / `_logoSize = 28.0` → `AppSizes` | этап 8, §1.3 | **открыта** — `squad_share_card.dart:183,187`. Обе описаны в докстроках тем же языком, каким в `AppSizes` описаны `clubLogoRow`/`emptyStateIcon` («меньше, чем …, потому что …»), но токенами не стали. Отдельно: `_maxSlot` разошёлся с числом, от которого сам себя выводит — комментарий говорит «столько же, сколько у карточки поля без её полей», то есть `96 − 2×8 = 80`, а стоит 68 |
| `headlineSmall` не заполнен в `AppTypography` | этап 8, §3 | **открыта** — `match_header.dart:156` берёт роль, которой в шкале приложения нет, и получает умолчание Material |
| `PointsLine` → `core/widgets/` | этап 8 | закрыта (этап 9) |
| `displayMedium` мимо шкалы | этап 8 | закрыта — `round_share_card.dart:55` перешёл на `displaySmall` с пояснением |
| `ExternalLinkButton` тащит чужую раскладку + `outlinedButtonTheme` | этап 9 | закрыты обе |
| `pushQuietHoursTitle` дважды подряд | этап 7, §8 | закрыта — у свитча свой ключ, и тест (`push_settings_test.dart:251`) это стережёт |

---

## 5. §8 — цвета, отступы, типографика через `ThemeData` и `core/theme/`

**Ноль нарушений в дифе недели 7.** Проверено по всем 25 новым и изменённым UI-файлам
(исключая `lib/api/`, `lib/l10n/`, `lib/core/theme/`) по осям: `Color(0x`, `Color.fromARGB`, `Colors.`,
`withOpacity`/`withValues`, `TextStyle(`, `FontWeight.`, числовые `EdgeInsets`/`SizedBox`,
`BorderRadius.circular(N)`, литеральные `size:`/`width:`/`height:`, `elevation:`.

Разобранные пограничные случаи — все оправданы:

| Место | Что | Почему не нарушение |
|---|---|---|
| `core/share/card_renderer.dart:49,112` | `_offscreenGap = 100.0` | Технический сдвиг слоя `Overlay` за край экрана, не элемент сетки |
| `features/share/widgets/share_card.dart:9` | `shareCardSize = Size(360, 450)` | Холст экспорта под ленту мессенджера (4:5), внешнее ограничение; вынесен в одну константу и переиспользован обоими вызовами |
| `core/widgets/notice_card.dart:58` | `const TextStyle()` | Заглушка null-safety под `?? `; на экране никогда не виден |
| `features/fantasy/widgets/squad_field.dart:190` | `Colors.transparent` | Служебная прозрачность `feedback` перетаскивания, не цвет интерфейса |
| `features/share/widgets/squad_share_card.dart:183,187` | `_maxSlot`, `_logoSize` | Пограничный: докстроки есть, но см. §4 — открытая находка этапа 8 |

**Отдельно про офскрин-рендер.** Карточки шеринга снимаются вне дерева экрана, и это классический
повод захардкодить цвета — здесь его избежали архитектурно: `card_renderer.dart:64-67` оборачивает
холст в `Theme(data: AppTheme.dark, child: …)`, поэтому `Theme.of(context)` внутри `ShareCard`,
`RoundShareCard`, `SquadShareCard` работает и отдаёт тему приложения. Карточка всегда тёмная
независимо от системной темы — это поведенческое решение (решение 4 kickoff этапа 8), а не обход §8.

---

## 6. Осознанно локальное — проверено, дублями не является

- **`AppSheet` (каркас листа)** — закрытый вопрос недели 6, подтверждён заново: пять листов дают
  четыре стратегии паддинга, две стратегии высоты и один клавиатурный инсет.
- **`BlockingScreen` / `FullScreenStatus`** (`Scaffold` без `AppBar` + `StatusView`) — 2 call-site'а
  (`RouteNotFoundScreen`, `UpdateRequiredScreen`), две оси вариативности (`PopScope`, `SafeArea`).
  Обёртка на три строки с двумя флагами не окупается. Пересмотреть при третьем.
- **`_CategoryTile`, `_QuietHours`, `_DeviceClubRow`** — фичевые, читают провайдеры и §4.5.
- **`ShareIconButton` и все `*ShareCard`** — оба потребителя внутри `features/share/`; карточки
  специфичны продукту (тур, капитан, фишки §4.3).
- **`SquadSlot`/`PositionRow` против холста шеринга** — обоснованное расхождение (этап 8, §2): у
  экранной карточки фон, рамка, жесты, пустые места и скамейка; у холста ничего из этого нет и не
  должно быть.
- **`core/analytics/`, `core/firebase/`, `core/monitoring/`, `core/push/`, `core/settings/`,
  `core/update/`, `core/share/`** — инфраструктура без единого виджета, лежит в `core/`, но не в
  `core/widgets/`: конвенция репозитория соблюдена (`core/widgets/` держит куски вёрстки, а не экраны
  и не сервисы).
- **`SwitchListTile` (2), `showTimePicker` (1)** — первые в приложении, выносить нечего.
- **Диалоги подтверждения** — `showDialog`/`AlertDialog` в `features/` по-прежнему ноль вхождений.

---

## 7. Лендинг — вне периметра, одна заметка

Неделя 7 добавила лендингу собственный слой токенов: `landing/assets/styles/main.css` объявляет
8 цветов, шкалу отступов (4/8/12/16/24/32/48/64), два радиуса и ширину контейнера. Разметка и
компоненты у него свои; хардкода в компонентах ноль (`grep` по `landing/components/`, `landing/pages/`,
`app.vue`, `error.vue` — ни одного hex).

**Все восемь цветов и оба радиуса совпадают с `mobile/lib/core/theme/app_colors.dart` и `AppRadius`
байт-в-байт** (`#0e1116`, `#171c22`, `#212932`, `#2c3540`, `#f5c04e`, `#241b00`, `#e8eaed`, `#9aa4b2`;
12 и 16). Копия честная и задокументированная: шапка `main.css:1-12` прямо ссылается на
`app_colors.dart` и объясняет выбор («чтобы сайт и продукт не выглядели разными проектами, §8»).

Замечание одно, и оно не про этот PR: **механизма сверки нет** — ни теста, ни скрипта, ни ссылки в
обратную сторону. Первая же правка палитры в приложении разведёт сайт и продукт молча — ровно то, от
чего в самом приложении защищает `AppColors`. Дешёвая страховка на неделю 8: один тест или
`make`-цель, сравнивающая восемь значений. Именований это тоже касается: `--text` против
`textPrimary`, `--bg` против `background`, а семантические цвета приложения (`win`, `draw`,
`yellowCard`, `error`) на лендинге отсутствуют вовсе.

---

## 8. Итог: что делать до открытия PR и что записать долгом

### Делать сейчас — три невыполненных пункта недели 6, все с нулевым визуальным эффектом (~20 строк)

1. **Снять 10 no-op `copyWith(color: onSurfaceVariant)`** на `bodySmall`/`labelSmall` — чистое
   удаление строк: `leagues_screen.dart:235`, `league_standings_table.dart:70`, `league_card.dart:121`,
   `match_timeline.dart:125`, `player_points_tile.dart:71,129`, `team_header.dart:205`,
   `round_summary.dart:128`, `chips_sheet.dart:193`, `push_settings_screen.dart:324`.
2. **`clubsProvider`** в `features/catalog/catalog_providers.dart` + три call-site'а
   (`favorite_club_selector.dart:30`, `player_picker_sheet.dart:227`, `push_settings_screen.dart:227`).
   Пункт недели 6, за неделю подрос с двух мест до трёх.
3. **`league_standings_table.dart:50` → `const Divider()`** — `dividerTheme` уже задаёт `thickness: 1,
   space: 1`, литерал дублирует тему.

### На усмотрение оркестратора

4. `language_prompt.dart:49` → добавить `useSafeArea: true` (гигиена договора, видимого дефекта нет —
   внутренний `SafeArea` на `:71` компенсирует) и `:90` `titleLarge` → `titleMedium` (**это уже
   расхождение, а не гигиена**: 22 против 16 у четырёх остальных листов). Вторая правка меняет вид
   экрана — нужен либо ответ заказчика, либо живой прогон.
5. `git mv mobile/lib/core/time/live_polling.dart …/live_refresh_ticker.dart` — хвост пункта 8
   недели 6: файл переехал в `core/`, но сохранил старое имя, разошедшееся с именем класса
   `LiveRefreshTicker`. Одна команда плюс три импорта.

### Записать долгом в STAGES.md недели 8

- **Долг №1 — `AsyncView` + `CachedBody`, одним PR.** 14 + 10 call-site'ов, 11 файлов. Неделя 7 не
  увеличила ни на копию; дефект физики прокрутки внутри него закрыт. Всё-или-ничего, отдельный PR.
- **Долг №2 — `SingleFieldForm`.** 3 копии, не выросли. Плюс `sign_in_screen.dart:107,183` на
  `BusyFilledButton` — последние два голых submit'а в приложении.
- **Долг №3 — `SheetHeader` + `showAppSheet`.** 5 листов, шесть осей расхождения, 5 файлов правки,
  тесты не ломаются. `AppSheet` (каркас) **не заводить** — вердикт подтверждён повторно.
- **Долг №5 — `SectionTitle.inset`, приоритет поднять.** Единственный из шести, который неделя 7
  удвоила (2 → 4), и единственный, за которым тянется дефект доступности: **`Semantics(header: true)`
  нет ни в одном из восьми заголовков секций, включая китовый `SectionTitle`** — жест «следующий
  заголовок» по экранам не работает. Правка кита + 4 call-site'а; в отличие от долга №1 делится на
  части.
- **Долг №4 — вторичный цвет.** После снятия десяти no-op останутся ~24 места, где роль в теме
  действительно не покрашена (`titleMedium`, `bodyMedium`, `labelMedium`): либо
  `extension MutedText on TextTheme`, либо докрасить роли в `AppTypography`.
- **Долг №6 — `runReporting`, растёт быстрее всех** (5 → 8 мест «захватить `messenger` до `await`»,
  6 независимых `bool _isBusy`). Плюс `plainNumber` вместо `plainPoints` для посещаемости
  (`match_facts.dart:50`).
- **Открытые находки этапов:** `_maxSlot`/`_logoSize` → `AppSizes` (и разобраться, 68 это или 80);
  `headlineSmall` в `AppTypography` (`match_header.dart:156`).
- **Лендинг:** страховка от расхождения палитры с приложением — тест или `make`-цель на восемь
  значений.

### Не заводить повторно (закрытые вопросы)

`AppSheet` как каркас листа; `BlockingScreen`/`FullScreenStatus` до третьего call-site'а; обёртка над
`Scaffold`/`AppBar`; `core/paging/` до второго постраничного списка; слияние `PointsLine` с `FactRow`;
общий `ForegroundTicker` для `deadline_countdown` и `LiveRefreshTicker`; вынос `ShareIconButton` и
`_CategoryTile` в `core/widgets/` (оба без второго потребителя вне своей фичи);
`SquadSlot` ↔ холст шеринга.

---

## Не проверялось

Бэкенд (`backend/`), тесты приложения как объект дизайна, ARB и полнота локалей (это `i18n-sweep`),
сгенерированный код (`lib/api/**`, `lib/l10n/app_l10n*.dart`), рантайм-поведение (прогон только читал
код и ничего не менял; `flutter analyze`/`flutter test` не запускались). Разметка лендинга разобрана
только на предмет источника токенов — как самостоятельная дизайн-система он не сверялся, у него нет
общего кода с приложением и нет собственного кита.
