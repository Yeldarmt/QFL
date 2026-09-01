# ds-parity — QFL-W6, этап 5 «Выбор игроков, трансферы, фишки»

База сравнения: `d1b5cb1` (+ неотслеживаемые файлы этапа, читались напрямую с диска).
Кит: `mobile/lib/core/` (`widgets/`, `theme/`, `l10n/`, `money/`, `time/`, `football/`, `navigation/`) —
отдельного репозитория UI-кита в проекте нет (`.claude/pipeline.config.md`: `ui_lib: —`), поэтому
предусловие скилла о свежести внешних рефов не применяется. Вместо «наше ↔ китовое» проверялись
три вопроса: что дублирует уже написанное в `core/` и соседних фичах, что просится в `core/`, и где
в новом UI остались числа мимо `core/theme/`.

Прогон: 2026-09-02, до fix-loop. Диф этапа: 3 новых виджета (`player_picker_sheet`, `chips_sheet`,
`assembly_field`), правки `team_header`, `squad_field`, `squad_selection_bar`, `fantasy_screen`.

## Вывод

**13 находок: 0 критичных, 6 major, 5 minor, 2 nit.**

Главное за этап: `PositionRow` и `SquadSlot` были **раскрыты и переиспользованы**, а не скопированы,
— ровно тот ход, которого проход обычно требует задним числом. Но в том же новом файле
(`assembly_field.dart`) заголовок секции скопирован из соседнего вручную, потому что `_SectionTitle`
остался приватным. То есть половину дедупа этап сделал сам, вторую половину — нет.

Три находки не про красоту:
- **прайс-лист никогда не покажет логотип клуба** — рисуется голая монограмма мимо `ClubLogo`,
  хотя `logo_url` есть в контракте, а §5.2 даёт логотипам рубильник;
- **первый `MenuAnchor` в приложении не получил темы** — в отличие от первого `AlertDialog`, который
  на этой же неделе тему получил вместе с объяснением почему;
- **два новых листа потеряли `Semantics(header: true)`**, который единственный прежний лист
  приложения ставит с комментарием на восемь строк.

Кандидат 4b **P3 (`BusyFilledButton`) дорос до major**: третье место с «запросом в полёте» и вторая
дословная копия обхода темы кнопок. Кандидат **P1 (`NoticeBanner`) третьей копии не получил**,
**P2 (`confirmDialog`) — тоже**: подтверждение цены трансфера реализовано показом в шапке, а не
диалогом, то есть открытый вопрос kickoff закрылся в сторону «показ».

## Находки

| # | Sev | Наше | Что уже есть / чего не хватает | Что теряем | Миграция | Увер. |
|---|-----|------|-------------------------------|------------|----------|-------|
| 1 | major | `assembly_field.dart:55-70` — Row(Expanded+`titleSmall`, `labelMedium`+`onSurfaceVariant`) | `_SectionTitle(title:, trailing:)` — `squad_field.dart:196-228`, тот же Row, те же два стиля | единый отступ шапки секции; шестая копия идиомы в приложении | раскрыть `_SectionTitle` рядом с `PositionRow`/`SquadSlot` — drop-in, файл уже импортирует `squad_field.dart` | высокая |
| 2 | major | `player_picker_sheet.dart:363-367` — голый `ClubMonogram(size: 36)` | `ClubLogo` (`features/catalog/widgets/club_logo.dart:16`), уже стоит `leading:`-ом в `player_screen.dart:106` и `team_list.dart:26` | сам логотип (в `PlayerPrice.club` есть `logo_url`), рубильник `club_logos_enabled` (§5.2), офлайн-фолбэк, `ExcludeSemantics` | нужен вынос: `ClubLogo` → `core/widgets/`, иначе фича импортирует фичу | высокая |
| 3 | major | `chips_sheet.dart:105-126` `_act` | `fantasy_screen.dart:316-348` `_save`: тот же guard `_isBusy`, тот же захват `messenger` до запроса, **побайтно тот же** `switch (error) { ApiDomainError domain => domain.label(l10n), _ => … }` | одно место, где решается, как выглядит отказ API | `showApiError(messenger, l10n, error)` в `core/` — drop-in для обоих | высокая |
| 4 | major | `chips_sheet.dart:209-217` — `FilledButton.styleFrom(minimumSize: Size(64, AppSizes.buttonHeight))`, комментарий сам ссылается на первую копию («как и в шапке команды») | `team_header.dart:108-110` — тот же обход `Size.fromHeight` из `filledButtonTheme` | вторая копия обхода темы; 4b принял его нитом #10 как единственный | `AppSizes.buttonMinWidth = 64` + общий стиль (или `BusyFilledButton`, см. P3) | высокая |
| 5 | major | `player_picker_sheet.dart:278, 318` — первый `MenuAnchor` в приложении | в `app_theme.dart` нет ни `menuTheme`, ни `menuButtonTheme` | радиус мимо `AppRadius`, подложка из дефолтной M3-схемы вместо `AppColors.surfaceRaised`, чужая типографика пунктов — **ровно тот дефект, который `app_theme.dart:120-123` описывает для первого диалога** | добавить `menuTheme` + `menuButtonTheme` в `app_theme.dart` | высокая |
| 6 | major | шапки листов: `player_picker_sheet.dart:149-201` `_Header`, `chips_sheet.dart:50-68` inline | `language_prompt.dart:96-102` — `Semantics(header: true)` + `titleLarge`, с комментарием, почему именно так | скринридер не может прыгать по листу заголовками; три листа — три стиля заголовка (`titleLarge`/`titleMedium`/`titleMedium`) и три набора опций (`isScrollControlled` / `useSafeArea` / `DraggableScrollableSheet`) | `Semantics(header: true)` — drop-in; сведение — через `AppSheet`, см. P6 | высокая |
| 7 | minor | `player_picker_sheet.dart:246-254` — `FilterChip` «по карману» | `chipTheme` (`app_theme.dart:148-166`) с `showCheckmark: false` — решение, принятое для **ленты туров**, где выбран ровно один | у настоящего вкл/выкл-фильтра остаётся только цвет; в `_ClubFilter:293` слот галочки к тому же занят `avatar: Icon(expand_more)` | `showCheckmark: true` точечно на фильтрах-переключателях | средняя |
| 8 | minor | `player_picker_sheet.dart:111-119` — `ListView(controller:)` вокруг `StatusView` | `core/widgets/scrollable_status.dart` решает ровно эту задачу, но **не принимает `controller`** и потому не годится для `DraggableScrollableSheet` | центрирование по высоте области (`ConstrainedBox(minHeight)`) — сейчас пустое состояние прижато вверх | добавить `ScrollableStatus({this.controller})` — правка в ките на 2 строки | высокая |
| 9 | minor | `player_picker_sheet.dart:106-140` — `switch (AsyncValue) { AsyncData / AsyncError → LoadFailureView / _ → Center(CircularProgressIndicator) }` | своего `AsyncView` в ките нет; это **десятая** копия конструкции и **девятая** копия `Center(CircularProgressIndicator())` | один вид загрузки и ошибки на всё приложение | `core/widgets/async_view.dart`, см. P5 — самая крупная отдача в репозитории, но правит 10 файлов вне этапа | высокая |
| 10 | minor | `assembly_field.dart:85` — `SquadPlayer(player: pick.player, isStarter: true)` | `SquadPlayer` — **модель контракта** (`api/models/squad_player.dart:14`), а `isStarter` у собираемого состава смысла не имеет | общий `SquadSlot` заставляет вызывающего сочинять серверный DTO с заведомо неверным полем | `SquadSlot` должен принимать `PlayerShort` + признаки, а не строку состава; правка в общем виджете | средняя |
| 11 | minor | `chips_sheet.dart:184-217`, `player_picker_sheet.dart:357-381` — `ListTile` без `contentPadding` | `team_list.dart:31-34` задаёт `EdgeInsets.symmetric(horizontal: lg, vertical: xs)` | вертикальный ритм списков расходится между каталогом и фэнтези (горизонталь совпадает: дефолт `ListTile` = 16 = `AppSpacing.lg`) | либо выровнять, либо задать `listTileTheme.contentPadding` один раз в теме | средняя |
| 12 | nit | `player_picker_sheet.dart:366` — `ClubMonogram(size: 36)` | пятый размер монограммы в приложении: 24 (`standings_table:125`), 28 (`match_card:65`), 36 (новый), 40 (дефолт `club_monogram.dart:19`), 48 (`team_creation_form:57`) | шкала размеров, которой в `AppSizes` нет | `AppSizes.avatar*`, см. раздел про хардкод | высокая |
| 13 | nit | `player_picker_sheet.dart:86-87` — `initialChildSize: 0.9`, `maxChildSize: 0.95` | прецедента нет: первый `DraggableScrollableSheet` в приложении | — (числа обоснованы комментарием) | приватные `const _sheetInitialSize/_sheetMaxSize` в файле | высокая |

## Кандидаты в общий слой (`core/`)

Ранжировано по «выигрыш × низкий риск». Статус кандидатов этапа 4b обновлён.

### P1. `NoticeBanner` → `core/widgets/notice_banner.dart` — **без изменений**

Этап 5 **третьей копии не завёл**: `_Notice` (`squad_field.dart:231-276`) по-прежнему приватный,
по-прежнему 4 вызова (`:91, 93, 98, 104`), новых нет. Отказы этапа 5 сказаны другими средствами —
подписью строки списка (`_PlayerRow.subtitle` в цвете `error`), строкой под значением
(`_Fact.hint`, `team_header.dart:228-234`) и подписью в `_ChipTile` (`chips_sheet.dart:194-200`).

Это не дубль виджета, но **вопрос к дизайну**: в одной фиче теперь четыре способа сказать
«почему нельзя», и выбор между ними нигде не записан. Стоит вынести в `DESIGN-QUESTIONS.md`,
а не в фикс. Сигнатура кандидата из 4b остаётся в силе; вызовов у него по-прежнему хватает
на этапы 6 и 7.

### P2. `confirmDialog` → `core/widgets/confirm_dialog.dart` — **ослаб**

Открытый вопрос kickoff этапа 5 («сохранение показывает подтверждение с ценой» против «цена видна
до сохранения») закрылся в сторону показа: цена правки живёт в шапке (`_priceOf`,
`team_header.dart:168-181`), диалога подтверждения этап не добавил. Call-sites остались = 1
(`app_shell.dart:82`). Кандидат переносится на этап 7 без изменений; находка 4b #1 (ключи
`fantasyLeave*` в файле слоя `core/`) не закрыта и не усугублена.

### P3. `BusyFilledButton` → `core/widgets/busy_button.dart` — **повышен до major**

**Наше:** три разошедшиеся трактовки «запрос в полёте»:
- со спиннером вместо текста — `team_header.dart:101-120`;
- только `onPressed: null` — `team_creation_form.dart:93-96`, `chips_sheet.dart:204-217`
  (и три кнопки `sign_in_screen.dart:107, 183, 272`).

Плюс **дубль стиля-обхода** `minimumSize: Size(64, AppSizes.buttonHeight)` (`team_header.dart:104-110`
↔ `chips_sheet.dart:210-213`), где второй комментарий прямо ссылается на первый, — находка 4.

```dart
class BusyFilledButton extends StatelessWidget {
  const BusyFilledButton({
    required this.isBusy,
    required this.onPressed,
    required this.child,
    this.isInline = false, // ширина 64 вместо Size.fromHeight темы
    super.key,
  });
}
```
**Распараметризовать:** ничего доменного.
**Call-sites:** 6 сейчас; этап 7 — создание лиги и вступление по коду.
**Миграция:** drop-in, но выравнивает поведение — три кнопки логина начнут показывать спиннер.
Это изменение UX, и его стоит подтвердить на kickoff, а не сделать молча.

### P4. `SectionTitle` → `core/widgets/section_title.dart` — **сильнейший, ×6**

Этап 5 добавил **шестую** реализацию (находка 1). Полный список:
`match_screen.dart:129-144` (`titleMedium`), `squad_field.dart:196-228` (`titleSmall` + счётчик),
`match_lineups.dart:65-91` (`titleSmall`/`labelMedium`), `squad_list.dart:49-57`,
`assembly_field.dart:55-70` (inline, со счётчиком), `player_screen.dart:154-160` (inline).

```dart
class SectionTitle extends StatelessWidget {
  const SectionTitle({required this.title, this.trailing, this.isSubtitle = false, super.key});
}
```
**Распараметризовать:** ничего — все шесть отличаются только стилем (`titleMedium`/`titleSmall`/
`labelMedium`) и наличием счётчика справа.
**Осторожно:** сведение шести к одному меняет вид четырёх экранов вне этапа 5. Минимальный шаг,
который закрывает диф этапа, — просто раскрыть `_SectionTitle` в `squad_field.dart` (находка 1);
полное сведение — отдельной задачей.

### P5. `AsyncView` → `core/widgets/async_view.dart` — новый, самый крупный

**Наше:** ~10 идентичных `switch` по `AsyncValue` c `LoadFailureView` и
`Center(CircularProgressIndicator())`: `standings_screen:79,115`, `team_screen:40,72`,
`player_screen:39`, `match_screen:51`, `matches_screen:36,101`, `fantasy_screen:58`,
`player_picker_sheet:106` (десятый, добавлен этим этапом).

```dart
class AsyncView<T> extends StatelessWidget {
  const AsyncView({required this.value, required this.data, this.onRetry, this.loading, super.key});
}
```
**Распараметризовать:** `onRetry` (сейчас у каждого свой `ref.invalidate`), обёртка `Cached<T>`.
**Почему не сейчас:** правит 10 файлов вне дифа этапа — это отдельный PR, не фикс-луп. Записать
в задел W7.

### P6. `AppSheet` / `SheetHeader` → `core/widgets/app_sheet.dart` — новый, ×3

**Наше:** три листа с тремя наборами опций и тремя шапками — `language_prompt.dart:49`,
`chips_sheet.dart:12`, `player_picker_sheet.dart:39`. Только первый ставит `Semantics(header: true)`
(находка 6), только третий даёт кнопку закрытия, заголовки трёх разных стилей.

```dart
Future<T?> showAppSheet<T>(BuildContext context, {
  required String title, String? subtitle, Widget? action,
  required WidgetBuilder builder, bool isScrollable = false,
});
```
**Распараметризовать:** ничего доменного.
**Call-sites:** 3 сейчас; этап 7 — вступление в лигу по коду.

### P7. `ClubLogo` → `core/widgets/` — промоушен без дедупа

Живёт в `features/catalog/widgets/club_logo.dart`, поэтому им пользуется только каталог. Голую
`ClubMonogram` рисуют `match_card:65`, `match_header:114`, `standings_table:122` и теперь
`player_picker_sheet:363` — **четыре экрана, на которых логотип клуба не появится никогда**, хотя
`logo_url` приходит в `TeamShort`. Перенос — механический (виджет доменных импортов не имеет,
кроме `clubLogosEnabledProvider`, который сам просится в `core/config/`).

### P8. Перенесено из 4a/4b — статус на этапе 5

- **`CountdownBuilder` → `core/time/`** — без изменений: по-прежнему 3 независимых тикера
  (`deadline_countdown.dart:53-120`, `sign_in_screen.dart:218-285` — единственный **без**
  `AppLifecycleListener`, `live_polling.dart:24-32`). Этап 5 новых не добавил.
- **`LetterBadge`** — без изменений, ×4. Вердикт 4a/4b («правило в CLAUDE.md, а не виджет») в силе.
- **`AppSizes`/`AppIconSize`** — долг **вырос**, см. раздел ниже.

## Хардкод цветов, отступов и типографики (§8, CLAUDE.md)

**Цвета, отступы, радиусы и типографика в дифе этапа чисты.** Ни одного самодельного
`TextStyle(...)` — везде `theme.textTheme.*` + `.copyWith(color: theme.colorScheme.*)`; ни одного
`Color(0x…)`; отступы только `AppSpacing.*`, радиусы только `AppRadius.*`. Файлы
`assembly_field.dart`, `squad_selection_bar.dart`, `fantasy_screen.dart` — вообще без литералов.

Для сравнения, старые виджеты правило нарушают грубее: `form_badges.dart:81-93` подменяет
`fontSize: 10` мимо `textTheme` и красит `Colors.white`; `club_monogram.dart:42-62` — то же плюс
`fontSize: size * 0.45`; `form_badges.dart:48-50` и `match_timeline.dart:216` читают `AppColors.*`
напрямую, против комментария в `app_colors.dart:5-7`.

Остаётся одна категория — **размеры**, которых в `core/theme/` нет вовсе (`AppSizes` за всю историю
проекта состоит из одной константы `buttonHeight`):

| Файл:строка | Литерал | Предлагаемый токен |
|---|---|---|
| `player_picker_sheet.dart:366` | `size: 36` монограммы | `AppSizes.avatarMd` (шкала 24/28/36/40/48 — пятое число) |
| `chips_sheet.dart:213`, `team_header.dart:109` | ширина `64` | `AppSizes.buttonMinWidth = 64` (дубль, находка 4) |
| `team_header.dart:116-117` | `dimension: 16`, `strokeWidth: 2` | `AppSizes.spinnerInline`, `AppSizes.spinnerStroke` |
| `squad_field.dart:468` | `width: 96` карточки | `AppSizes.squadSlotWidth` — число уже продублировано в докстринге `squad_selection_bar.dart:10` |
| `squad_field.dart:483` | `Border.all(width: 2)` | `AppSizes.borderSelected` |
| `squad_field.dart:264` | `Icon(size: 20)` | `AppSizes.iconSm` (в проекте гуляют 16/20/24/48) |
| `squad_field.dart:188` | `Opacity(0.3)` | `AppOpacity.dragging` |
| `player_picker_sheet.dart:86-87` | `0.9`, `0.95` | приватные константы файла (находка 13) |

Из них **новые именно на этапе 5**: `36` и вторая копия `64`. Остальное — база `squad_field.dart`
из 4a/4b, не регрессия.

**Вывод по §8:** правило «никакого хардкода» в части цвета/типографики/сетки соблюдено, в части
размеров **невыполнимо системно** — шкалы в `core/theme/` нет, и все семь фич обходят её одинаково
(`standings_table.dart:15-30` вынес шесть размеров в приватные константы файла — единственная
попытка). Минимальный набор, закрывающий и диф, и старый код: `AppSizes.icon{Xs,Sm,Md,Lg}`
(16/20/24/48), `AppSizes.avatar*`, `buttonMinWidth = 64`, `squadSlotWidth = 96`,
`borderSelected = 2`, `AppOpacity.dragging = 0.3`, ступень `AppRadius.xs = 4` вместо
`AppRadius.sm / 2` (`form_badges.dart`).

## Сделано правильно — фиксируется как прецедент

- **`PositionRow` и `SquadSlot` раскрыты, а не скопированы.** `assembly_field.dart` — третий вид
  поля, и линия с подписью амплуа у него общая с двумя прежними (`squad_field.dart:322-368`,
  докстринг называет всех троих потребителей). Копипасты, которой этот проход обычно занимается,
  здесь не случилось.
- **`PickRefusalLabel` (`data/pick_refusal_label.dart`)** заведён по конвенции соседей: явный
  `switch`, docstring объясняет, почему в фиче, а не в `core/l10n/`, и **переиспользует серверные
  ключи** `errorBudgetExceeded`/`errorClubLimit` там, где причина та же самая. Это ровно то, чего
  правило «валидация на бэкенде, клиент дублирует для UX» и требует.
- **Переиспользованы без копий:** `StatusView`, `LoadFailureView`, `DataAgeBanner`, `ClubMonogram`,
  `Money.parse/format`, `position.label(l10n)` из `core/l10n/enum_labels.dart`,
  `ApiDomainError.label` из `core/l10n/error_labels.dart`, `unsavedChangesProvider` из
  `core/navigation/` (`squad_assembly_providers.dart:129-145` — второй потребитель механизма,
  заведённого в 4b «на вырост»; предсказание докстринга сбылось).
- **Клубы фильтра берутся из общего справочника** (`teamsProvider`), а не собираются из
  прайс-листа — комментарий `player_picker_sheet.dart:218-220` объясняет почему (порядок задан
  бэкендом по языку, казахскую сортировку в Dart не сделать). Своего справочника фича не завела.

## Осознанно остаётся локальным

- **`AssemblyField`** — доменный вид поля (места по амплуа 2-5-5-3, §4.1), обоснован докстрингом.
  Похож на `_EmptySquad` (`squad_field.dart:278-319`) структурой, но не заменяет его: у того другой
  текст и другое состояние (закрытый тур с пустым составом). Свести их можно было бы через
  `AssemblyField(assembly: SquadAssembly.empty())`, но копия при этом останется в текстах, а не
  в вёрстке, — не стоит.
- **`_ChipTile`** (`chips_sheet.dart:130-219`) — правила §4.1 в лицах (сыграна / потрачена / тур
  занят); вне фэнтези смысла не имеет.
- **`_PlayerRow`, `_Filters`, `_ClubFilter`, `_SortFilter`** — прайс-лист. `_ClubFilter` и
  `_SortFilter` похожи (`MenuAnchor` + `FilterChip`, отличаются только содержимым меню), но обоих
  два, и общий `_MenuChip` сейчас был бы обобщением по двум случаям.
- **`PickRefusal`, `SquadAssembly`, `TransferPreview`, `PriceCatalog`** — доменные модели, не UI.
- **`SquadSelectionBar`** — вердикт 4b в силе: этап 5 добавил ей третье действие («заменить»),
  но за пределы фэнтези не вывел.

## Категории без находок

- **Ошибки загрузки и офлайн** — `LoadFailureView` + `error_labels.dart`, 10 применений, ни одной
  копии. Самая консистентная категория приложения; этап 5 её не испортил.
- **Деньги** — `core/money/money.dart` единственный: и показ (`team_header:133`,
  `player_picker_sheet:378`), и вся арифметика бюджета (`price_catalog`, `squad_assembly`,
  `fantasy_screen:297`) идут через него. Ни одного `double` для цен.
- **Локаль и время** — `l10n.localeName`, `core/time/countdown.dart`; новых форматирований нет.
- **Позиции** — `core/football/positions.dart` + `enum_labels.dart`; `asFilter` использован
  прайс-листом, своего маппинга фича не завела.
- **Зависимости** — новых пакетов этап не добавил (`MenuAnchor`, `FilterChip`,
  `DraggableScrollableSheet` — Flutter Material). `deps-audit` можно оставить в `skip`.
- **Поиск, табы, скелетоны** — в приложении отсутствуют полностью; этап 5 их не завёл (фильтры
  прайс-листа — чипы, не строка поиска).

---

## Что чинить в фикс-лупе этапа (порядок)

1. Находка 1 — раскрыть `_SectionTitle` и убрать копию из `assembly_field.dart` (drop-in).
2. Находка 6 — `Semantics(header: true)` на заголовки обоих новых листов (drop-in).
3. Находка 5 — `menuTheme`/`menuButtonTheme` в `app_theme.dart`.
4. Находка 3 — общий `showApiError` (или, минимально, вынести `switch` в `error_labels.dart`).
5. Находка 4 + хардкод — `AppSizes.buttonMinWidth`, общий стиль кнопки в строке.
6. Находка 8 — `controller` в `ScrollableStatus`.
7. Находка 2 — вынос `ClubLogo` в `core/widgets/` и замена монограммы в прайс-листе.
   Затрагивает каталог: если решено не трогать чужие экраны в этом PR — в `DESIGN-QUESTIONS.md`.
8. Находки 7, 10, 11 — обсудить на review; 9, 12, 13 и P4/P5/P6 — в задел W7.
