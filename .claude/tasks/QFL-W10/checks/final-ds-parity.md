# QFL-W10 — финальный ds-parity перед PR

Ветка `feature/QFL-W10-fpl-squad-screen`, база `e2ddc2a` (merge-base с `main`) .. HEAD `e90e6d0`.
Дата: 2026-09-23.

**Поправка на проект.** UI-кита как внешнего пакета в репозитории нет (`.claude/pipeline.config.md`,
`ui_lib: —`), поэтому обязательное предусловие скилла «свежесть кита» (`git fetch` в репо кита,
сверка версии пакета с веткой разработки) неприменимо — сверять не с чем. Проход читается так:
**не разъехались ли собственные виджеты приложения между местами, где они рисуют одно и то же**,
и что из локального просится в `mobile/lib/core/widgets/` — фактическое ядро проекта.

Скоуп: `mobile/` (backend-часть дифа — контракт и стенд, к дизайн-системе отношения не имеет).
Выполнены все три прохода скилла: (1) парити по дифу, (2) breadth-свип всего `mobile/lib/` по
функциональным категориям, (3) кандидаты на промоушен.

---

## 0. Резюме

Четыре пары, названные в плане задачи как подозрительные, **проверены и разошедшимися не
оказались** — все четыре уже сведены к одному виджету (§1). Это главный результат прохода:
самый дорогой класс дублей в этой задаче закрыт ещё во время работы.

Хардкода цветов, отступов и типографики диф **не добавил ни одного** (§6) — конвенция CLAUDE.md
соблюдена, все новые размеры заведены токенами с объяснением.

Найдено другое — мелкие рецепты, размноженные вокруг тех же виджетов: **пять блокеров** (§2),
**четыре расхождения в бэклог** (§3), **кандидаты в ядро** (§4) и **старый долг за пределами
дифа**, среди которого один дефект видно пользователю прямо сейчас (§5).

---

## 1. Названные пары: дублей нет (отрицательный результат)

| Пара из плана | Что на самом деле | Вывод |
|---|---|---|
| `SquadSlot` на поле и на холсте шеринга | Один и тот же класс `SquadSlot` (`squad_field.dart:605`). Холст зовёт его напрямую (`squad_share_card.dart:128`), различия вынесены в параметры `width` / `isCompact` / `isRasterized`, а ширина обоим считается общей `slotWidthFor` | **дубля нет** |
| `PositionRow` (сбор состава) и подписи на скамейке | Обе подписи рисует `PositionLabel` из ядра — `PositionRow` (`squad_field.dart:519`) и `_BenchRow` (`squad_field.dart:573`). Различаются только раскладкой вокруг подписи (слева над линией против центра над карточкой), и это разные роли, а не расхождение стиля | **дубля нет** |
| `PlayerFacts` / `PlayerMetrics` | Один файл `player_facts.dart`, два потребителя: панель игрока (`player_panel_sheet.dart:134,183`) и разворот строки прайс-листа (`player_picker_sheet.dart:511,516`) | **дубля нет** |
| `ClubKit` | Один виджет ядра, два потребителя: карточка поля (`squad_field.dart:821`) и строка списка (`squad_rows.dart:158`) | **дубля нет** (но см. 2.2 — правило запасного цвета осталось СНАРУЖИ виджета) |

Проверено также, что холст шеринга и экран не разъехались по каркасу: `ShareCard` общий у обеих
карточек, `PointsLine` общий у расшифровки очков и карточки итога, `slotWidthFor` общая у поля
и холста.

---

## 2. Блокеры PR — рецепты, размноженные этой задачей

Все пять — про одно и то же: карточка поля, строка списка и панель игрока показывают одни и те
же факты, и пользователь переключается между ними в один тап. Расхождения между ними видны.

### 2.1. Очередь автозамены нарисована двумя разными знаками

| Место | Как выглядит |
|---|---|
| `squad_field.dart:989` `_BenchOrderMark` (**новое**) | круг 18 pt, заливка `surfaceContainerHighest`, контур `onSurfaceVariant`, цифра `labelSmall` (11) |
| `squad_rows.dart:253-266` `_Marks` (**новое**) | голая цифра, `titleMedium` (17) + `onSurfaceVariant`, без круга |

Обёртка `Semantics(label: l10n.fantasyBenchOrderSemantics(n)) → ExcludeSemantics` при этом
скопирована дословно в оба файла.

**Что теряем:** это не «разная плотность», как у остальных различий поля и списка, — это разный
ЗНАК для одного факта, и разница в кегле в полтора раза. Переключил Поле↔Список — «2» на
скамейке стала другой «2». Причём обоснование круга (`_BenchOrderMark` докстринг: цифра стоит
поверх формы и от темы покрасить её нельзя) в списке не действует — там фон известен, ровно как
у `Armband`, у которого этот же случай уже решён флагом `onKit`.

**Миграция:** нужны пропсы. `BenchOrderMark({required int order, bool onKit = false})` в
`core/widgets/` рядом с `Armband` — у того ровно та же пара «поверх формы / на цвете темы».
Семантическая обёртка уезжает внутрь виджета и перестаёт копироваться.

**Уверенность:** высокая.

### 2.2. Подпись соперника: три ручных копии, три размера текста, разное поведение при overflow

Связка `Semantics(label: opponent.semanticsLabel) + ExcludeSemantics(Text(opponent.label))`
выписана руками в трёх местах, все три — новые или переписанные в этой ветке:

| Место | Стиль | Overflow |
|---|---|---|
| `squad_field.dart:928-940` (карточка поля) | `labelSmall` (11) | `maxLines: 1` + многоточие |
| `squad_rows.dart:199-205` (строка списка) | стиль не задан → `bodyMedium` (14) по теме `ListTile` | не ограничен |
| `player_panel_sheet.dart:433-444` (календарь панели) | `bodyMedium` (14) | не ограничен |

**Что теряем:** единство строки, которую пользователь читает в трёх местах подряд, и страховку
от следующей правки. Связка `Semantics` + `ExcludeSemantics` здесь не украшение: забудь её
четвёртая копия — скринридер прочитает «АСТ (Қ)» по буквам. Цвет сложности соперника (FDR)
запланирован на W11 — он приедет в эти же три места.

**Миграция:** drop-in. `OpponentLabel({required Opponent opponent, TextStyle? style})` в
`features/fantasy/widgets/` (в ядро не надо — тип `Opponent` фэнтезийный). Решение «какой
размер где» остаётся параметром, дублироваться перестаёт только обвязка.

**Уверенность:** высокая.

### 2.3. Запасной цвет клуба: правило `hex ?? surfaceContainerHighest` в трёх местах

| Место | Строка |
|---|---|
| `club_monogram.dart:37` | `parseHexColor(colorHex) ?? theme.colorScheme.surfaceContainerHighest` |
| `squad_rows.dart:146-148` | `parseHexColor(club?.kitPrimaryColor) ?? theme.colorScheme.surfaceContainerHighest` (**новое**) |
| `squad_field.dart:810` (`_FilledSlot`) | `this.kit ?? theme.colorScheme.surfaceContainerHighest` (**новое**) |

`ClubKit.color` объявлен non-nullable, поэтому правило «цвет не разобрался — берём цвет темы»
вынужденно живёт у каждого вызывающего. Два из трёх мест добавлены этой задачей.

**Что теряем:** согласованность запасного пути. Поменяется роль палитры для «клуб без цвета» —
монограмма и форма разъедутся молча, и увидеть это можно будет только на клубе с битым
`primary_color`, то есть почти никогда.

**Миграция:** дешёвая и с прямым прецедентом. `readableOn` лежит в `core/theme/hex_color.dart`
ровно с такой мотивировкой в докстринге («Здесь, а не в виджете, потому что мест стало два»).
Туда же просится `Color clubColorOf(BuildContext, String? hex)`. Аккуратнее — сделать
`ClubKit.color` типа `String?` и спрятать запасной путь внутрь виджета.

**Уверенность:** высокая.

### 2.4. `_SwapHint` завёл третью роль палитры под одну и ту же поверхность

`fantasy_screen.dart:523` рисует полосу подсказки на `surfaceContainerHigh`. При этом:

| Место | Роль | Фактический цвет |
|---|---|---|
| `NoticeCard` (ядро) | `secondaryContainer` | `AppColors.surfaceRaised` |
| `DataAgeBanner` (ядро) | `surfaceContainerHighest` | `AppColors.surfaceRaised` |
| `_SwapHint` (**новое**) | `surfaceContainerHigh` | `AppColors.surfaceRaised` |

Все три роли замаплены на один `AppColors.surfaceRaised` (`app_theme.dart:22,33,36`).

Это ровно тот дефект, ради предотвращения которого заведён `NoticeCard`: его докстринг
(`notice_card.dart:9-12`) описывает эту же ситуацию как уже случившуюся однажды — «одна брала
цвет ролью `secondaryContainer`, другая `surfaceContainerHighest` — в теме это один и тот же
`AppColors.surfaceRaised` … и первая же смена палитры развела бы их молча». Задача добавила
третью роль.

**Что теряем:** не вид сегодня (цвет совпадает), а устойчивость к смене палитры: после первой
же правки темы три плашки на трёх экранах станут трёх разных цветов без единой правки в виджетах.

**Миграция:** минимум — покрасить `_SwapHint` той же ролью, что `DataAgeBanner`. Правильнее —
свести обе полосы («данные от HH:MM» и «идёт обмен») в `StripBanner({icon, text, trailing})`:
они совпадают и структурой (`Row` во всю ширину, `Expanded(Text bodySmall)`), и назначением.

**Уверенность:** высокая (совпадение ролей проверено по `app_theme.dart`, не по имени).

### 2.5. Содержимое плашки «знак + строка»: четыре копии, четыре отступа

`NoticeCard` держит поверхность, содержимое оставлено вызывающему — это записано в его
докстринге как осознанное решение. Но само содержимое оказалось одним и тем же:

| Место | Внешний отступ |
|---|---|
| `squad_field.dart:281` `_Notice` | `fromLTRB(lg, 0, lg, lg)` |
| `player_picker_sheet.dart:116` | `fromLTRB(lg, 0, lg, sm)` |
| `player_panel_sheet.dart:142` (**новое**) | `symmetric(h: lg, v: sm)` |
| `player_panel_sheet.dart:295` (**новое**) | `symmetric(v: sm)` |

Внутри у всех четырёх — `Row[Icon, Expanded(Text)]` (у `_Notice` через `SizedBox(width: sm)`,
у трёх остальных через `Row(spacing: sm)` — результат тот же, способ разный).

**Что теряем:** вертикальный ритм. Три из четырёх плашек стоят на соседних экранах одного
флоу, и нижний отступ у них разный — lg, sm, sm, sm.

**Миграция:** drop-in. Поднять `_Notice` в `core/widgets/notice_card.dart` как именованный
конструктор `NoticeCard.line({required IconData icon, required String text, bool isAlert,
EdgeInsetsGeometry? margin})` и перевести на него три новых вызова.

**Уверенность:** высокая.

---

## 3. Не блокеры, но расхождения, которые задача оставила

### 3.1. Панель игрока — единственный лист приложения без заголовка для скринридера

Шесть листов помечают заголовок `Semantics(header: true)`, и в трёх из них это записано
комментарием как общее решение («как в листе фишек и в выборе языка»):
`player_picker_sheet.dart:212`, `chips_sheet.dart:60`, `team_emblem_sheet.dart:78`,
`club_sheet.dart:85`, `league_creation_sheet.dart:71`, `language_prompt.dart:88`.

Новая панель игрока (`player_panel_sheet.dart:198`, `_Head`) заголовка не помечает: имя игрока
идёт обычным `Text(titleMedium)`. Жест «следующий заголовок» в TalkBack/VoiceOver по панели не
работает — в отличие от листа выбора игрока, который открывается из неё же в один тап.
Это регрессия a11y, введённая дифом; чинится одной строкой.

### 3.2. У панели игрока нет кнопки закрытия, у листа выбора — есть

`player_picker_sheet.dart:_Header` даёт `IconButton(Icons.close)` с tooltip; `player_panel_sheet`
закрывается только свайпом или тапом по затемнению. Оба — `DraggableScrollableSheet`, оба
открываются из одного тапа по карточке. Может быть намеренным (панель ниже экрана, поле под ней
видно) — **вопрос к приёмке**, не правка.

Там же разъехались доли высоты: `0.9 / 0.95` у прайс-листа против `0.75 / 0.95` у панели.
Второе объяснено докстрингом, первое — нет; совпадение `maxChildSize` случайное.

### 3.3. Подпись амплуа: ядро покрыло два места из четырёх

`PositionLabel` (ядро, добавлен этой задачей) рисует `position.label(l10n)` как
`labelMedium + onSurfaceVariant`. Ту же строку рисуют ещё два места, оба вне фэнтези:

| Место | Стиль | Совпадает? |
|---|---|---|
| `PositionLabel` (ядро) | `labelMedium` + `onSurfaceVariant` | — |
| `match_lineups.dart:65-89`, `_GroupTitle(isSubtitle: true)` | `labelMedium` + `onSurfaceVariant` | **да, в точности** — прямой кандидат на замену |
| `squad_list.dart:61`, `_PositionGroup` | `titleSmall` | нет — и, судя по роли (заголовок группы каталога), не должен |

Докстринг `PositionLabel` сам ссылается на `match_lineups._GroupTitle` как на источник стиля —
копию видели и оставили. **Миграция не drop-in:** `PositionLabel` несёт `ExcludeSemantics`
внутри (амплуа звучит в самой карточке состава), а в составах матча заголовок группы озвучивать
надо — нужен параметр `bool isDecorative = true`. Поэтому в бэклог, не в этот PR.

### 3.4. Пустой состав рисуется двумя разными способами

`_EmptySquad` (`squad_field.dart:317`) показывает пятнадцать пустых мест по схеме 2-5-5-3 на
зелёном газоне `_Pitch` без подписей амплуа; `AssemblyField` (`assembly_field.dart:62`) —
те же пятнадцать мест по той же `squadScheme` на фоне экрана, через `PositionRow`, с подписями.
Два вида одного «вот что предстоит собрать», в одном флоу.

Расхождение **старше задачи** (пришло с W9, `assembly_field.dart` в дифе не менялся), но задача
его закрепила: она убрала подписи с газона, и разница стала заметнее. Вопрос к дизайн-приёмке.

Заодно `_EmptySquad` дублирует текстовую часть `StatusView` (заголовок `titleMedium` + пояснение
`bodySmall`) руками — комментарий в коде это признаёт, но фиксирует копией, а не параметром.

### 3.5. `PositionRow` остался в чужом файле

После того как задача убрала подписи амплуа с газона, публичный `PositionRow`
(`squad_field.dart:500`) не используется в `squad_field.dart` вовсе — единственный потребитель
`assembly_field.dart:63`. Публичный символ живёт в файле на 1011 строк, к которому больше не
относится. То же, мягче, у `slotWidthFor` (`squad_field.dart:471`) — функция раскладки, её
место скорее в `data/squad_layout.dart`. Перенос механический.

---

## 4. Кандидаты в ядро (`mobile/lib/core/widgets/`)

Ни один не из дифа этой задачи — все всплыли breadth-свипом. Чинить в этом PR необязательно,
но записать надо, иначе найдутся заново на следующей неделе.

| # | Наше | Предлагаемая сигнатура в ядре | Что распараметризовать | Call-sites | Когда |
|---|---|---|---|---|---|
| 1 | `features/catalog/widgets/season_stats_table.dart` | `SeasonStatsTable({required PlayerSeasonStats stats, required PositionEnum position})` | ничего: 4 импорта, все из `material`/`api/export`/`core`/`l10n`; ARB-ключи `stat*` уже без фичевого префикса | **2, в двух разных фичах** — `catalog/player_screen.dart:193` и `fantasy/widgets/player_facts.dart:66` | сейчас или следующим PR |
| 2 | шапка модального листа | `SheetHeader({String title, String? subtitle, Widget? trailing, VoidCallback? onClose})` | tooltip закрытия сейчас берётся из фэнтези-ключа `fantasyCancelSelection` — нужен нейтральный | **6 ручных копий**, одна уже разошлась (`titleLarge` в `language_prompt.dart:91` против `titleMedium` у пяти), седьмая забыла `header: true` (§3.1) | бэклог; в этом PR достаточно §3.1 |
| 3 | `AsyncValue` → спиннер/ошибка/данные | `AsyncView<T>({AsyncValue<T> value, Widget Function(T) data, VoidCallback? onRetry})` | ничего | **16 копий** `Center(child: CircularProgressIndicator())`, 14 из них в паре с `LoadFailureView` | бэклог — это же место, где однажды появится скелетон вместо спиннера |
| 4 | `Image.network` с тремя плейсхолдерами | `NetworkImageWithPlaceholder({url, fit, placeholder, isRasterized, enabled})` | `enabled` — рубильник `/config/` у каждого свой | **3 копии**: `club_logo.dart:52`, `player_avatar.dart:60`, `club_kit.dart:70` (**третья добавлена задачей**) | бэклог |
| 5 | связка «флаг капитанства → пара ARB-ключей → `Armband`» | `Armband.captain(context)` / `Armband.viceCaptain(context)` фабрики в самом `armband.dart` | ничего — ключи во всех трёх местах одинаковые | **3**: `squad_field.dart:952`, `squad_rows.dart:244`, `player_points_tile.dart:56` | бэклог |
| 6 | `features/catalog/widgets/team_list.dart` | `ClubList({required List<Team> teams, ValueChanged<Team>? onTap})` | переход `AppRoutes.team` — в параметр | **1, и та в чужой фиче**: единственный потребитель — `standings/standings_screen.dart:94` | бэклог |

Следствие пункта 1: `fantasy/widgets/player_facts.dart:9` импортирует виджет каталога — фича
импортирует фичу, и переезд в ядро этот импорт снимает. Внутри `season_stats_table.dart` заодно
лежит приватный `_StatRow` (строки 59-85), почти повторяющий `core/widgets/fact_row.dart`: те же
отступы (`h: lg, v: sm`), та же пара стилей (`bodyMedium + onSurfaceVariant` / `titleMedium`).
Различия — `mainAxisAlignment: spaceBetween` и `Text` вместо `Flexible` (то есть при длинном
значении они ужимаются по-разному). Сейчас обе строки стоят подряд в одной панели игрока
(`player_facts.dart:41` рисует `FactRow`, `:66` — `SeasonStatsTable` с `_StatRow`), и первая же
правка `FactRow` их разведёт. После переезда `_StatRow` удаляется в пользу `FactRow`.

**Отложено до второго потребителя** (проверено, что второго сегодня нет): `FormSparkline`
(чистый примитив, 1 call-site), `FormBadges` (поле `form` есть только у `Standing`), механика
отсчёта из `DeadlineCountdown` (второй отсчёт в `auth/sign_in_screen.dart:228` округляет секунды
в другую сторону — сливать виджеты нельзя, общая у них только механика тика).

---

## 5. Старый долг за пределами дифа

Не блокирует PR, но найдено этим же проходом и стоит дёшево.

**5.1. Счёт матча на экране и на картинке шеринга нарисованы разными шрифтами.**
`match_header.dart:156` берёт `theme.textTheme.headlineSmall`, а **роли `headlineSmall` в
`AppTypography.textTheme` нет** — заполнены только `displaySmall`, `title*`, `body*`, `label*`.
Стиль приезжает из стокового Material, то есть без `fontVariations('wght')`, а докстринг
`AppTypography.interStyle` прямо предупреждает: «без явной оси `wght` движок берёт дефолтный
инстанс — весь текст выходит Regular, а `fontWeight` молча ни на что не влияет». При этом
`displaySmall` заведён с комментарием «счёт матча и прочие крупные числа» и используется только
на холсте шеринга (`round_share_card.dart:66`). Итог: один и тот же счёт — 24/Regular на экране
против 32/Bold на картинке. **Чинится одной строкой**, эффект виден пользователю.

**5.2. `form_badges.dart:92-93` — единственные два нарушения цвета и типографики во всём
`mobile/lib/`:** `color: Colors.white` (надо `readableOn(result.color)` — хелпер есть ровно для
этого) и `fontSize: 10` поверх `labelSmall` (размера 10 в `AppTypography` нет). Плюс там же
`width/height: 18` литералами и `BorderRadius.circular(AppRadius.sm / 2)`.

**5.3. Пять ручных «заголовков секции» без `Semantics(header: true)`:** `match_screen.dart:129`,
`match_lineups.dart:65`, `squad_list.dart:41`, `player_screen.dart:175`, `profile_screen.dart:38`.
У китового `SectionTitle` он есть — то есть жест «следующий заголовок» работает на экране очков
и лиг и не работает на матче, составе клуба, игроке и профиле.

**5.4. Аргументы `showModalBottomSheet` разъехались:** `language_prompt.dart:49` — без
`useSafeArea` (лист заезжает под системную область на устройствах с жестовой панелью);
`chips_sheet.dart:14` — без `isScrollControlled` (лист фишек не может стать выше половины
экрана). Обёртка `showAppSheet` с едиными умолчаниями закрывает оба.

**5.5. Радиусы ниже шкалы:** `form_badges.dart:86` — `AppRadius.sm / 2` (=4);
`zone_legend.dart:42` — `AppRadius.sm / 3` (≈2,67, нецелый). Два самодельных радиуса мимо
шкалы sm/md/lg.

---

## 6. Конвенция «никакого хардкода в виджетах» (CLAUDE.md)

Диф `e2ddc2a..HEAD` по `mobile/lib/` прогнан по `Color(0x`, `Colors.<name>`, `fontSize`,
числовым `EdgeInsets` / `SizedBox` / `BorderRadius` / `width` / `height` / `size` / `spacing`.
**Новых нарушений нет.**

Все размеры, добавленные задачей, заведены токенами в `core/theme/app_spacing.dart` с
объяснением, почему токен отдельный: `playerAvatarPanel`, `squadRowKit`, `squadSlotKitRatio`,
`squadSlotKitRatioCompact`, `squadSlotMark`, `squadSlotTrim`.

Числа в дифе — только три, и ни одно не токен-категория:
- `player_panel_sheet.dart:116-117` — `initialChildSize: 0.75` / `maxChildSize: 0.95`, доли
  высоты `DraggableScrollableSheet` (см. §3.2);
- `player_calendar.dart` — `const playerCalendarDepth = 3`, доменная константа;
- `squad_share_card.dart:153` — приватная `_maxSlot = 68.0`, и её докстринг объясняет, почему
  она НЕ в `AppSizes` (живёт внутри одного холста). Это соответствует правилу, а не нарушает его.

Для сравнения — весь остальной `mobile/lib/` содержит ровно **один** `Colors.<name>` вне темы
(§5.2) и **ноль** `Color(0x…)`; `Colors.transparent` принят в проекте.

Отдельно — то же правило в тестах: находка этапов 1-2 («JSON тура и серии выписан руками в
восьми файлах») задачей **закрыта**. В `test/support/fixtures.dart` заведены общие строители
`team`, `fantasyRound`, `roundFixture`, `squadRow`, и ручного JSON тура в `test/` не осталось.

---

## 7. Осознанно локальное

Виджеты, которые на вид общие, но обязаны остаться в фиче — проверено по фактическим импортам:

- `player_facts.dart` (`PlayerFacts`, `PlayerMetrics`) — принимает `PlayerPrice`, строку
  прайс-листа СЕРИИ, и все ключи `fantasyPick*`. Оба call-site внутри фэнтези.
- `squad_field.dart`, `squad_rows.dart`, `player_panel_sheet.dart` — держат `SquadLayout`,
  `SquadDraft`, `RoundOpponents`, фэнтези-провайдеры. То, что `share` импортирует `squad_field`,
  не повод в ядро: это намеренное потребление фэнтези-представления, чтобы картинка повторяла экран.
- `chips_sheet.dart`, `team_emblem_sheet.dart` — пишут на сервер через `myTeamProvider`.
  Общее в них — только шапка листа (§4, п. 2).
- `share_card.dart` — каркас 360×450 существует ради превью мессенджеров и обязан меняться
  вместе с обеими карточками шеринга.
- `standings_table.dart` / `league_standings_table.dart` — расхождение намеренное и объяснено
  в докстринге: свести их значило бы параметризовать 8 колонок против 4.
- `round_summary.dart`, `player_points_tile.dart` — держат правила начислений; общая строка
  уже вынесена в `core/widgets/points_line.dart`.
- `match_card.dart`, `match_facts.dart`, `league_card.dart`, `squad_list.dart` — доменные
  композиции; общее из них уже вынуто в ядро.

---

## 8. Обратная проверка ядра

Проверено грепом импортов по всему `mobile/lib`: лишнего в `core/widgets/` нет.

- `position_label.dart` и `club_kit.dart` (оба добавлены задачей) сегодня имеют потребителей
  только в фэнтези. Обратно выносить не надо: `ClubKit` читает общий рубильник
  `club_kit_images_enabled` и стоит в одном ряду с `ClubLogo`/`PlayerAvatar`, которые читают
  свои, — это записано в докстринге; у `PositionLabel` второй потребитель уже готов (§3.3).
- `club_monogram.dart` и `image_placeholder.dart` — внутренние кирпичи `ClubLogo`/`PlayerAvatar`/
  `ClubKit`, внешних импортов нет и не должно быть. Мёртвым кодом не являются.
- Остальные 15 файлов ядра имеют по 2+ фичи-потребителя (замерено: `StatusView` 14,
  `LoadFailureView` 10, `SectionTitle` 8, `ClubLogo` 8, `ScrollableStatus` 8,
  `BusyFilledButton` 6, `DataAgeBanner` 6, `FactRow` 5, `NoticeCard` 4, `PlayerAvatar` 4,
  `TeamEmblem` 3, `PointsLine` 2, `RoundStrip` 2, `PlaceChange` 2, `ExternalLinkButton` 2).

---

## 9. Категории, где дублей НЕТ

- **Скелетоны / shimmer** — в проекте отсутствуют как класс; пакетов `shimmer`/`skeletonizer` нет.
  Единственный вид загрузки — `CircularProgressIndicator` (§4, п. 3).
- **Снекбары / тосты** — 12 вызовов, все через `ScaffoldMessenger` + `snackBarTheme`.
  Ни одной ручной «плашки поверх экрана».
- **Диалоги подтверждения** — ровно один на всё приложение (`app_shell.dart:84`), из `dialogTheme`.
- **Тултипы** — 3, все через `TooltipThemeData`.
- **Сегментированные переключатели** — 3 (`fantasy_screen.dart:486` Поле/Список,
  `standings_screen.dart:46`, `language_selector.dart:21`), все на `SegmentedButton` из общей
  темы. Ручных «двух кнопок вместо сегментов» нет. Разъехался только `showSelectedIcon`
  (`false` в профиле, умолчание в двух других) — мелочь, но галочка в сегментах есть не везде.
- **Чипсы фильтров** — `FilterChip` ×3 и `ChoiceChip`, оба из `chipTheme`. Ручных «Container
  под чип» нет.
- **Разделители** — везде `Divider` из `dividerTheme`; ручных `Container(height: 1)` ноль.
- **Карточки** — «рецепт карточки» не расплодился: `Card` из темы в 3 местах, `Material(color +
  borderRadius)` в 3, `BoxDecoration` вне ядра 6 штук, и каждая — своя сущность (газон, рамка
  выделения места, квадрат зоны, бейдж формы, круг цвета эмблемы, рамка варианта эмблемы).
- **Аватары/эмблемы/монограммы** — перекрытий по ответственности нет, роли разведены
  докстрингами (круг = лицо, квадрат = клуб/команда); монограмму руками мимо `ClubMonogram`
  никто не рисует. `ClubKit` честно встал третьим знаком клуба.
- **Индикаторы сложности соперника (FDR)** — в коде отсутствуют; `app_l10n.dart:2640` прямо
  документирует, что цвет сложности входит в неделю 11. Дублировать пока нечего.
- **Таблицы** — три таблицы решают три разные задачи; `DataTable`/`Table` не используется нигде.
  Единственное настоящее пересечение — `_StatRow` vs `FactRow` (§4).

---

## Что чинить перед PR

Пять правок, все внутри фэнтези, диф за пределы задачи не расширяют:

1. **2.4** — покрасить `_SwapHint` той же ролью, что `DataAgeBanner` (одна строка). Обязательно:
   репозиторий уже ловил этот дефект однажды и завёл против него `NoticeCard`.
2. **3.1** — пометить имя игрока в панели `Semantics(header: true)` (одна строка). Регрессия a11y.
3. **2.1** — свести два знака очереди автозамены в `BenchOrderMark({order, onKit})`.
4. **2.2** — свести три копии подписи соперника в `OpponentLabel`.
5. **2.3** — убрать третью копию запасного цвета клуба: `clubColorOf` рядом с `readableOn`
   либо `ClubKit.color` типа `String?`.

Желательно там же (дёшево, всё в фэнтези): **2.5** — `NoticeCard.line`; **3.5** — перенести
`PositionRow` в `assembly_field.dart`.

Остальное — в бэклог. §3.2 и §3.4 — вопросы к приёмке, не правки. §4 и §5 трогают `catalog`,
`standings`, `matches`, `onboarding`, `leagues` и в этот PR не входят; из них стоит завести
отдельный мелкий PR на §5.1 (счёт матча разным шрифтом) и §5.2 (`Colors.white` + `fontSize: 10`)
— обе правки однострочные и видны пользователю.
