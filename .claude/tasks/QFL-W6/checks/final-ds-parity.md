# DS parity — QFL-W6, финальный проход по ветке

База сравнения: `git diff 8d121af..HEAD` (вся ветка `feature/QFL-W6-fantasy-flutter`, восемь этапов, дерево чистое).
Контекст: `mobile/` (Flutter/Dart). Кит проекта — `mobile/lib/core/` (`ui_lib: —` в `pipeline.config.md`):
`core/widgets/`, `core/theme/`, `core/l10n/`, `core/football/`, `core/time/`, `core/money/`.
Material-компоненты Flutter заменять не требуется — периметр только `features/` ↔ `core/`.

Прогон: два breadth-свипа субагентами (седьмой класс дублей; §8-хардкод) + ручная сверка шести
отложенных кандидатов по реальному коду.

## Что уже сделано веткой (контекст для вердиктов)

Промоушен на этой неделе работал, и это меняет цену остатка. Ветка **перенесла в кит** `club_logo.dart`
(из `features/catalog/`) и `round_strip.dart` (из `features/matches/`), **завела** `armband.dart`,
`busy_filled_button.dart`, `place_change.dart`, `section_title.dart`, `load_failure_view.dart`,
`scrollable_status.dart` (+`controller`), `AppSizes.clubLogoRow`/`placeChangeIcon`,
`core/l10n/error_labels.dart` (`apiErrorLabel`, `formFieldError`), **удалила** `coming_soon_view.dart`.
Находки 1, 2, 3, 5, 8 отчёта этапа 7 закрыты фикс-лупами — перепроверено по коду.

Остаток — это то, что осознанно откладывали, а не то, что пропустили. Поэтому вердикты ниже —
про цену, а не про факт дубля.

## Вердикты по шести отложенным кандидатам

| # | Кандидат | Call-sites | Вердикт | Почему |
|---|----------|-----------|---------|--------|
| 3 | `ClubLogo` вместо голой `ClubMonogram` | 3 | **делать сейчас** | обход рубильника §5.2, drop-in, 3 строки |
| 5 | производный `clubsProvider` | 2 | **делать сейчас** | 7 строк, оба call-site — новые файлы W6 |
| 6 | герой-иконка `size: 48` | 3 (с китом) | **делать сейчас, но токеном, а не виджетом** | виджет на 3 строки не окупается, магическое 48 — окупается |
| 1 | `AsyncView` | **14** (не 12) | **оставить, долг №1** | всё-или-ничего; 8 из 14 — код W3 вне периметра W6 |
| 2 | `AppSheet` / `SheetHeader` | 5 | **`AppSheet` — не выносить никогда; `SheetHeader` — долг №3** | доступность нигде не потеряна, расходится только шкала |
| 4 | `SingleFieldForm` | 3 | **оставить, долг №2 — но расхождение кнопки починить сейчас** | 5 осей вариативности на 3 вызова; четвёртой копии в W7 не будет |

Плюс **седьмой класс** (ниже): «кешированное тело экрана» — 9 call-sites, и в 7 из них
pull-to-refresh молча не работает. Дефект чинить сейчас, вынос — в долг №1 вместе с `AsyncView`.

---

## 1. `AsyncView` — оставить, долг №1

**Факты.** Не двенадцать, а **четырнадцать** копий, и все четырнадцать идентичны в двух из трёх ветвей:

```dart
return switch (x) {
  AsyncData(:final value) => <тело>,
  AsyncError(:final error) => LoadFailureView(
    error: error,
    onRetry: () => ref.invalidate(<provider>),
  ),
  _ => const Center(child: CircularProgressIndicator()),
};
```

Call-sites: `catalog/player_screen.dart:40`, `catalog/team_screen.dart:41` и `:73`,
`fantasy/fantasy_screen.dart:79`, `fantasy/points_screen.dart:59` и `:99`,
`fantasy/widgets/player_picker_sheet.dart:108`, `leagues/league_screen.dart:101`,
`leagues/leagues_screen.dart:68`, `matches/match_screen.dart:52`,
`matches/matches_screen.dart:37` и `:102`, `standings/standings_screen.dart:80` и `:116`.
`_ => const Center(child: CircularProgressIndicator())` — 14 вхождений один-в-один
(`league_screen.dart:157` — пятнадцатое, футер пагинации, к switch не относится).
Отклонения от шаблона всего три: `ScrollableStatus` вокруг ошибки в двух листах/вложенных областях,
`AsyncData(value: null)` отдельной ветвью в `fantasy_screen`/`leagues_screen`, `when value.value.isEmpty`
в `player_picker_sheet`.

**Что теряем без выноса.** Один вид загрузки и ошибки на всё приложение держится договорённостью,
а не кодом; следующий экран может завести второй индикатор или забыть `onRetry`.

**Сигнатура выноса** (`core/widgets/async_view.dart`):
```dart
class AsyncView<T> extends StatelessWidget {
  const AsyncView({
    required this.value,
    required this.onRetry,
    required this.builder,       // Widget Function(BuildContext, T)
    this.controller,             // != null → ошибка и загрузка в ScrollableStatus
    super.key,
  });
}
```
Распараметризовать: `onRetry` (у каждого свой `ref.invalidate`), обёртка `Cached<T>` остаётся у
вызывающего, три отклоняющихся call-site'а уходят в `builder` с нуллабельным `T`.

**Вердикт: оставить, вынести отдельным PR до начала работ W7.** Причина не в трудоёмкости — правка
механическая и покрыта ~30 виджет-тестами. Причина в том, что она **всё-или-ничего**: частичный
переход оставит два идиома в одном приложении, а полный правит 11 файлов, из которых 6
(`catalog/*`, `matches/*`, `standings/*`) неделя 6 вообще не трогала. Это ровно то расширение
дифа, от которого защищает «одна задача — один PR»: ревьюеру W6 придётся смотреть 16.8k строк
фэнтези и заодно рефакторинг справочной части недели 3. Корректностного дефекта здесь нет —
все 14 копий сегодня ведут себя одинаково.

Долг записать **вместе с седьмым классом** (`CachedBody`, ниже): это один и тот же каркас экрана,
и разносить их по двум PR — гарантированно переписать одни и те же 11 файлов дважды.

## 2. `AppSheet` / `SheetHeader` — каркас не выносить, шапку в долг №3

**Факты.** Пять модальных листов: `leagues/widgets/league_creation_sheet.dart:12`,
`profile/widgets/favorite_club_selector.dart:62`, `onboarding/language_prompt.dart:49`,
`fantasy/widgets/chips_sheet.dart:14`, `fantasy/widgets/player_picker_sheet.dart:40`.

Общее — ровно шесть строк шапки: `Semantics(header: true, child: Text(title, style: titleMedium))`
плюс необязательный подзаголовок `bodySmall`/`labelMedium` через `AppSpacing.xs`.
Различное — всё остальное, и различное **по существу**:

| Лист | Каркас | Паддинг | Заголовок |
|---|---|---|---|
| `league_creation_sheet` | `SafeArea` | `fromLTRB(lg,lg,lg, lg + viewInsets.bottom)` — поднимается клавиатурой | `titleMedium` |
| `chips_sheet` | `SafeArea` | `symmetric(vertical: md)` снаружи + `horizontal: lg` внутри (список во всю ширину) | `titleMedium` |
| `favorite_club_selector` | `SafeArea` + `Flexible(ListView)` | `all(lg)` только вокруг шапки | `titleMedium` |
| `language_prompt` | `SafeArea` | `all(lg)` | **`titleLarge`** |
| `player_picker_sheet` | `DraggableScrollableSheet(0.9/0.95)` | своя `_Header` с `Row` + кнопки «убрать»/«закрыть» | `titleMedium` |

**`AppSheet` — не выносить, и не «потом», а вообще.** Пять листов дают четыре стратегии паддинга,
две стратегии высоты и один случай с клавиатурным инсетом. Общая обёртка потребовала бы флагов
`isScrollable`, `hasKeyboard`, `isDraggable`, `padHeaderOnly` — четыре флага на пять вызовов, то есть
переключатель между пятью реализациями, а не общий компонент. `bottomSheetTheme` (фон,
`surfaceTintColor`, радиус `AppRadius.lg`) уже собирает всё, что у листов действительно общее, —
и собирает в теме, где и место.

**`SheetHeader` — вынести, но это долг, не блокер.** Доступность нигде не потеряна: `Semantics(header: true)`
стоит во всех пяти (три из пяти при этом несут скопированный комментарий «как в листе выбора языка» —
скопированное обоснование как признак скопированного кода). Расходится только шкала: `titleLarge`
в `language_prompt` против `titleMedium` в четырёх (`titleLarge` = 22 — это размер заголовка `AppBar`,
то есть лист выглядит экраном). Обоснования у отклонения в коде нет.

```dart
class SheetHeader extends StatelessWidget {
  const SheetHeader({required this.title, this.subtitle, this.trailing, super.key});
}
```
Распараметризовать: только тексты (ARB остаётся у вызывающего) и `trailing` под кнопки закрытия
`player_picker`. Call-sites: 5. Цена — ~30 строк кита и 5 правок; отдача — единая шкала. Пускать в
закрывающий PR ради косметики не стоит: два из пяти листов — код W3/W5.

## 3. `ClubLogo` вместо голой `ClubMonogram` — делать сейчас

**Факты.** Три места до сих пор рисуют монограмму напрямую, минуя `core/widgets/club_logo.dart`:

| Файл | Строка | Размер |
|---|---|---|
| `features/matches/widgets/match_card.dart` | `:65` | `28` |
| `features/matches/widgets/match_header.dart` | `:114` | `AppSpacing.xxl + AppSpacing.lg` (= 48) |
| `features/standings/widgets/standings_table.dart` | `:123` | `24` |

Остальные шесть call-site'ов клубного герба уже идут через `ClubLogo`
(`catalog/widgets/team_list.dart:26`, `catalog/player_screen.dart:106`, `catalog/team_screen.dart:134`,
`leagues/widgets/league_card.dart:76`, `profile/widgets/favorite_club_selector.dart:39` и `:131`,
`fantasy/widgets/player_picker_sheet.dart:373`) — причём два из них несут комментарий, объясняющий
именно этот выбор.

**Что теряют три обхода — конкретно.** Не «единообразие», а три вещи: (1) логотип клуба не
показывается вообще, даже когда бэкенд дал `logo_url`; (2) рубильник `club_logos_enabled` (§5.2)
эти экраны не выключает и не включает — он для них не существует; (3) фолбэки `loadingBuilder`/
`errorBuilder` (монограмма вместо дёргающейся пустоты и вместо битой картинки в офлайне) мимо них.
Три экрана из девяти живут в другой версии продукта, чем шесть остальных.

**Миграция: drop-in.** `ClubLogo(name:, logoUrl:, colorHex:, size:)` — та же тройка полей, что уже
читается в этих файлах (`team.name`, `team.primaryColor`; `logoUrl` есть в `TeamShort` и `Standing.team`).
`ClubLogo` — `ConsumerWidget`, но родителям `Consumer`-ом становиться не нужно.

**Вердикт: делать сейчас.** Это единственный кандидат из шести, где остаётся не расхождение стиля,
а расхождение поведения — обход рубильника, объявленного в §5.2. Три строки, нулевой риск, и цена
«потом» здесь выше: пока три экрана не знают про `ClubLogo`, любая правка логотипов (а W7 трогает
ассеты лендинга) проверяется на шести экранах из девяти. Попутно закрыть `AppSizes` под эти размеры —
см. §8 ниже, там же нарушение `player_picker_sheet.dart:377` (`size: 36` при существующем
`AppSizes.clubLogoRow`).

## 4. `SingleFieldForm` — оставить (долг №2), но расхождение кнопки починить сейчас

**Факты.** Три построчных клона, все в дифе W6:
`fantasy/widgets/team_creation_form.dart:30-146`, `leagues/widgets/league_creation_sheet.dart:38-155`,
`leagues/join_league_screen.dart:46-168`. Совпадает вся механика, и вся она неочевидная:
три поля состояния (`_isBusy`, `ApiException? _failure`, `bool _is<X>Empty`), `dispose` контроллера,
`onChanged`, снимающий отказ при первой правке, `_errorText` через `formFieldError`, `_submit`
с гвардией `if (_isBusy) return` → `trim` → проверка пустоты → `setState` → `try/on ApiException`
→ `if (mounted)`. `team_creation_form.dart:15-21` и `league_creation_sheet.dart:25-29` содержат
**один и тот же абзац** комментария про `max_length=64`.

**Расхождение уже есть, и оно поведенческое.** `join_league_screen:107` и `league_creation_sheet:100`
используют `BusyFilledButton` из кита (индикатор того же размера на месте надписи, защита от
второго нажатия), а `team_creation_form.dart:94-97` — голый `FilledButton`: кнопка гаснет, но
индикатора нет. То же и на входе по SMS — `auth/sign_in_screen.dart:107` и `:183` тоже голые
`FilledButton` при `state.isBusy`, то есть на двух самых медленных запросах приложения (запрос кода
и его проверка) человек нажимает и не видит, что что-то происходит. Итог: `BusyFilledButton` есть
в ките, и **четыре кнопки отправки из семи мимо него** (`grep`: `BusyFilledButton` — 4 вызова,
голый `FilledButton` в роли submit — 4).

**Сигнатура выноса** (`core/widgets/single_field_form.dart`) — как в отчёте этапа 7, с одной правкой:
вынести стоит **контроллер состояния + `errorText` + поле + кнопку**, а вёрстку-обёртку
(`SingleChildScrollView` + герой-шапка против `SafeArea` + `viewInsets`) оставить вызывающим.

**Вердикт: оставить, долг №2 (высокий приоритет), с обязательным фиксом кнопки сейчас.**
Обоснование: на три вызова уже пять осей вариативности — герой-шапка (есть/нет), обёртка
(`SingleChildScrollView`/`SafeArea`+инсет), `autofocus`, `textCapitalization`, поведение после успеха
(ничего / `Navigator.pop` / `context.go`). Это «правило трёх», выполненное по нижней границе, и
абстракция на пять параметров — решение, которое не принимают в час закрытия недели: цена неверной
абстракции здесь выше цены четвёртой копии. Четвёртой копии в W7 при этом не будет — неделя 7 это
пуши и лендинг, новых форм в ней нет (§10), а `sign_in_screen` осознанно не считается четвёртым
call-site'ом: там свой контроллер с таймером повторной отправки.

Фикс, который делать сейчас (3 строки, нулевой риск): `team_creation_form.dart:94-97` →
`BusyFilledButton`. Про `sign_in_screen.dart:107,183` — то же самое, но там правка задевает
`_ResendButton`/`changePhone` рядом, поэтому решать оркестратору: либо в этот PR, либо в долг №2.

## 5. Производный `clubsProvider` — делать сейчас

**Факты.** `ref.watch(teamsProvider).value?.value ?? const <Team>[]` — два вхождения, оба в новых
файлах W6: `profile/widgets/favorite_club_selector.dart:30`,
`fantasy/widgets/player_picker_sheet.dart:227`.

**Что теряем.** Двойная распаковка `AsyncValue` → `Cached` торчит в виджетах: виджет знает про
внутреннее устройство слоя кеша, а правило «пусто, пока справочник не загружен» продублировано.
`.value?.value` — та запись, которую при третьем вхождении никто не прочитает с первого раза.

**Куда.** Не в `core/`, а рядом с источником — `features/catalog/catalog_providers.dart`:
`final clubsProvider = Provider<List<Team>>((ref) => ref.watch(teamsProvider).value?.value ?? const []);`

**Вердикт: делать сейчас.** Семь строк, drop-in, два call-site'а, оба внутри дифа W6. Формально это
не кит, а data-слой, но класс дублирования тот же, и стоимость нулевая.

## 6. Герой-иконка пустого состояния — делать сейчас, но токеном

**Факты.** `size: 48` у иконки состояния — ровно три вхождения в приложении:
`core/widgets/status_view.dart:43` (кит), `features/leagues/join_league_screen.dart:72`,
`features/fantasy/widgets/team_creation_form.dart:57`. Во всех трёх — та же роль, тот же цвет
`onSurfaceVariant`, тот же ритм `SizedBox(height: AppSpacing.lg)` под иконкой.

**Почему две формы не могут просто взять `StatusView`.** `StatusView` — это `Center` + `Column(min)`
без прокрутки и без `stretch`; форме нужен `SingleChildScrollView` (клавиатура) и растянутое по
ширине поле ввода. Положить форму в слот `action` технически можно, но тогда `StatusView` начинает
работать каркасом экрана, чем он не является.

**Вердикт: делать сейчас — но завести токен, а не виджет.** `AppSizes.emptyStateIcon = 48.0`
и подставить в три места. Виджет `StatusHero` на три строки (`Icon` + `SizedBox`) не окупает
собственного файла; магическое `48` в трёх местах, одно из которых кит, окупает константу — по тому
же аргументу, по которому в этой ветке уже завели `AppSizes.placeChangeIcon` при **двух** вхождениях.
Важно: **не** переиспользовать `AppSizes.buttonHeight` (тоже 48) — совпадение чисел случайное,
смыслы разные.

Заодно расхождение, которое видно только рядом: `join_league_screen` в отличие от
`team_creation_form` идёт вообще без заголовка — только иконка и мелкий `bodySmall`. Это вопрос
к копирайту/UX, не к киту; вынести в открытые вопросы, если заказчик смотрит экран вступления.

---

## Седьмой класс: «кешированное тело экрана» — и pull-to-refresh, который молча не работает

Этого в списке шести нет, и это самая дорогая находка прогона: здесь отсутствие общего виджета
не «грозит расхождением», а **уже дало дефект в семи местах**.

**Каркас.** Девять экранов повторяют одно и то же:
```dart
Column(children: [
  if (x.isStale) DataAgeBanner(fetchedAt: x.fetchedAt),
  Expanded(child: RefreshIndicator(
    onRefresh: ref.read(P.notifier).refresh,
    child: rows.isEmpty ? ScrollableStatus(child: StatusView(...)) : <список>,
  )),
]);
```
`RefreshIndicator`: `catalog/player_screen.dart:65`, `catalog/team_screen.dart:67`,
`matches/match_screen.dart:81`, `matches/matches_screen.dart:128`, `standings/standings_screen.dart:84`
и `:141`, `leagues/leagues_screen.dart:119`, `leagues/league_screen.dart:131`,
`fantasy/points_screen.dart:95` (+ `fantasy/fantasy_screen.dart:195`).
`DataAgeBanner`: шесть из них.

**Дефект.** `RefreshIndicator` получает жест только если прокручиваемый потомок принимает
пользовательский сдвиг. При `maxScrollExtent == 0` (содержимое короче экрана)
`ScrollPhysics.shouldAcceptUserOffset` возвращает `false` — сдвиг не принят, `ScrollNotification`
не приходит, «потянуть вниз» не делает ничего и не показывает даже индикатора.
Лечится `physics: const AlwaysScrollableScrollPhysics()`. Кит это знает — `ScrollableStatus`
(`core/widgets/scrollable_status.dart:25`) ставит физику за вызывающего, и его докстрока объясняет,
зачем. Но **пустое** состояние обёрнуто, а **контентная** ветка — нет, и правило применено выборочно.

Есть (4): `matches/match_screen.dart:84`, `matches/matches_screen.dart:146`,
`fantasy/widgets/squad_field.dart:85`, `fantasy/widgets/assembly_field.dart:43`.

Нет (7) — проверено построчно:

| Файл:строка | Прокручиваемое | Когда содержимое короче экрана |
|---|---|---|
| `leagues/leagues_screen.dart:133` | `ListView` | **почти всегда** — 1–3 лиги |
| `fantasy/points_screen.dart:135` | `ListView` | тур без состава, `!isCounted` |
| `leagues/widgets/league_standings_table.dart:43` | `ListView.separated` | мини-лига на 2–5 человек |
| `catalog/player_screen.dart:67` | `ListView` | игрок без статистики сезона |
| `catalog/widgets/squad_list.dart:23` | `ListView` | короткая заявка |
| `catalog/widgets/team_list.dart:21` | `ListView` | mock-данные, планшет |
| `standings/widgets/standings_table.dart:58` | `SingleChildScrollView` | mock-сезон меньше 16 клубов, планшет |

Первые три — код недели 6, и первый попадает в дефект на штатных данных: у нового пользователя
одна-две лиги, то есть жест обновления на экране «Лигалар» не работает никогда.
Автор `squad_field.dart:81-84` описал этот самый риск словами — и починил только у себя.

**Вердикты, их два.**

1. **Дефект физики — чинить сейчас.** Семь правок по одной строке (`physics: const
   AlwaysScrollableScrollPhysics()`), поведение проверяемо руками за минуту на экране лиг.
   Это не рефакторинг и не ds-parity-косметика: заявленный жест обновления не работает.
   Минимум обязательного — три файла W6 (`leagues_screen`, `points_screen`,
   `league_standings_table`); остальные четыре — той же строкой, но это код W3.
2. **Вынос `CachedBody` — в долг №1, одним PR с `AsyncView`.** Это один и тот же каркас экрана
   (`switch (AsyncValue)` снаружи, `isStale` + `RefreshIndicator` + пустое состояние внутри), и
   те же 11 файлов. Разносить по двум PR — переписать их дважды.

```dart
// core/widgets/cached_body.dart — набросок для долга
class CachedBody<T> extends StatelessWidget {
  const CachedBody({
    required this.cached,        // Cached<T>: сам решает isStale → DataAgeBanner
    required this.onRefresh,     // Future<void> Function()
    required this.builder,       // Widget Function(BuildContext, T) — физику ставит обёртка
    this.empty,                  // Widget? — уже в ScrollableStatus
    super.key,
  });
}
```
Распараметризовать: провайдер `refresh` остаётся у вызывающего, пустое состояние — параметром,
`AlwaysScrollableScrollPhysics` — **внутри обёртки**, чтобы вызывающий не мог её забыть.
Именно это и превращает долг из косметики в защиту от дефекта.

## Ещё четыре класса, найденных свипом (все — в долг, ни один не блокер)

**А. «Приглушённый текст» — 18 call-sites, 9 из них no-op.**
`theme.textTheme.X?.copyWith(color: theme.colorScheme.onSurfaceVariant)`.
`app_typography.dart:80-85` и `:100-106` уже красят `bodySmall` и `labelSmall` в
`AppColors.textSecondary`, а `app_theme.dart:23` задаёт ровно его же в `onSurfaceVariant`. Значит
девять вызовов на этих двух ролях — перекраска в тот же цвет: `player_points_tile.dart:72,130`,
`round_summary.dart:134`, `chips_sheet.dart:194`, `team_header.dart:206`,
`league_standings_table.dart:67`, `league_card.dart:116`, `leagues_screen.dart:232`,
`match_timeline.dart:126`. Команда это знает — `squad_field.dart:461-463` пишет прямо: «Без
перекраски: `labelSmall` уже покрашен во вторичный цвет в типографике», — но пятнадцать других мест
правила не знают. Остальные девять (`labelMedium`/`bodyMedium`) — настоящая нехватка роли в теме.
**Вердикт: долг.** Дешёвый первый шаг — снять девять no-op (чистое удаление, ноль риска);
полный — либо `extension MutedText on TextTheme` в `core/theme/`, либо докрасить
`labelMedium`/`bodyMedium` в типографике и снять все 18.

**Б. Заголовок секции — четыре шкалы, и локальная копия китового виджета.**
`core/widgets/section_title.dart` (`titleSmall`, докстрока прямо говорит, что вынесен ради
недопущения копий) против локального `class _SectionTitle` в `matches/match_screen.dart:129-144`
(`titleMedium`, три call-site'а, без слота `trailing`) против `catalog/widgets/squad_list.dart:56`
(`titleSmall`, другой паддинг) против `matches/widgets/match_lineups.dart:84`
(приглушённый `labelMedium`). Плюс `profile/profile_screen.dart:38` и `:74-77` — голый
`Text(..., titleMedium)`, и **второй из них новый в этой ветке** (`_AccountSection`), то есть
четвёртая шкала заведена на неделе 6.
**Вердикт: долг.** Прямой замены нет: `SectionTitle` ставит свой горизонтальный `AppSpacing.lg`,
а экран профиля уже в `ListView(padding: all(lg))` — получился бы двойной отступ. Правильный шаг —
сначала решить, какая шкала канон (`titleSmall` кита или `titleMedium`), и это вопрос к UX,
а не механическая правка.

**В. `LiveRefreshTicker` живёт в чужой фиче — и это уже подтверждено импортом.**
`features/fantasy/round_points_providers.dart:9` импортирует
`features/matches/data/live_polling.dart` — то есть механика опроса живого счёта де-факто общая,
но лежит в `features/matches/`. Импорт **создан этой веткой** (файл новый).
**Вердикт: делать сейчас или первым шагом W7 — на выбор оркестратора.** `git mv` в
`core/time/live_refresh_ticker.dart` + три импорта, логика не меняется. Это учебный случай
«локальный компонент, который по смыслу общий»: доказательство не в догадке, а в кросс-фичевом
импорте. Отдельно — **ответ на прямой вопрос автора**: `deadline_countdown.dart:12-18` просит
ds-parity решить судьбу восьми строк про жизненный цикл, общих с `LiveRefreshTicker`.
**Не выносить.** Тикеры отличаются не оформлением, а тем, что делают: один отдаёт `Stream`
провайдеру фиксированным интервалом, второй перерисовывает виджет и меняет точность показа по ходу.
Общий `ForegroundTicker` пришлось бы параметризовать именно этой логикой. Докстроку признать
достаточным обоснованием; пересмотреть, если появится третий call-site.

**Г. «Захватить `messenger` до `await` → `try/catch` → снек» — 5 call-sites.**
`fantasy_screen.dart:335-365` (+`_tell` на `:373`), `chips_sheet.dart:112-127`,
`favorite_club_selector.dart:56-86`, `league_card.dart:138-145` и `:157-165`. Повторяется
гвардия `if (_isBusy) return`, снятие `l10n`/`ScaffoldMessenger` **до** `await`,
`on ApiException` → `apiErrorLabel(..., fallback:)` → снек, `finally` с `if (mounted)`.
Правило «не звать `ScaffoldMessenger.of` после `await`» объяснено комментарием только в
`fantasy_screen.dart:338-341`; остальные четыре места делают так же, но без объяснения.
**Вердикт: оставить, долг низкого приоритета.** Дефекта нет — все пять соблюдают правило.
Хелпер `runReporting(context, action, done:, fallback:)` полезен, но `_isBusy` у каждого свой и
живёт в разных `State`, так что вынос забирает только половину механики.

Мелочь, не тянущая на класс: `matches/widgets/match_facts.dart:50-51` форматирует посещаемость
`NumberFormat.decimalPattern(l10n.localeName)` — байт-в-байт `plainPoints` из
`core/football/points_format.dart:18-19`. Один call-site, препятствие честное (функция названа
«points»). Долг на переименование в нейтральный `plainNumber`.

---

## §8: цвета, отступы, типографика через `ThemeData` и `core/theme/`

**Общий вывод: ветка дисциплинирована.** Прогон по `lib/core/**`, `lib/features/**`, `lib/main.dart`
(без `lib/api/`, `lib/l10n/`, `lib/core/theme/`) даёт **ноль** попаданий на:
`Color(0x`, `Color.fromARGB`, `withOpacity`, `BoxShadow`, `shadowColor`, `TextStyle(`,
`FontWeight.`, `EdgeInsets.*` с числом, `BorderRadius.circular`/`Radius.circular` с числом,
`SizedBox(height:/width:` с числом, `elevation:` с числом. Вся типографика — `theme.textTheme.X`
или `copyWith` поверх неё; все отступы — `AppSpacing.*`/`AppRadius.*`.

### Нарушения (чинить)

| Файл:строка | Код | Чем заменить |
|---|---|---|
| `fantasy/widgets/player_picker_sheet.dart:377` | `size: 36` у `ClubLogo` в строке списка | `AppSizes.clubLogoRow` — токен существует и уже используется `league_card.dart:80`, `favorite_club_selector.dart:43,135`; третья строка списка на 4 px крупнее двух других |
| `leagues/widgets/league_standings_table.dart:46` | `const Divider(height: 1)` | `const Divider()` — `dividerTheme` (`app_theme.dart:90-94`) уже задаёт `thickness: 1, space: 1`; литерал дублирует тему |
| `core/theme/app_theme.dart` | **нет `inputDecorationTheme`** | см. ниже — единственная системная дыра |

**Про `inputDecorationTheme`.** `AppRadius.md` документирован как «12 — карточки **и поля ввода**»,
`cardTheme` его берёт, поля — нет: `inputDecorationTheme` в теме отсутствует (`grep` по `lib` и
`test` — 0 попаданий). Ветка добавила четыре новых `TextField` (`sign_in_screen.dart:84,163`,
`join_league_screen.dart:82`, `league_creation_sheet.dart:80`, `team_creation_form.dart:73`) — и все
пять `InputDecoration` в приложении содержат **только текст**, что правильно, но рендерятся
умолчаниями Material: радиус 4 и стоковые цвета обводки, то есть мимо шкалы `AppRadius` и мимо
палитры §8. Это в точности болезнь, которую `app_theme.dart:119-122` уже описал и вылечил для
`dialogTheme` («без темы он берёт радиус 28 … то есть скругление мимо шкалы `AppRadius`»).
**Вердикт: чинить, ~10 строк** (`border: OutlineInputBorder(borderRadius: BorderRadius.circular(AppRadius.md))`
+ цвета из `colorScheme`). Оговорка для оркестратора: правка **меняет вид пяти полей** на четырёх
экранах, поэтому её нельзя влить без живого прогона. Если окна на `devtools-verify`/user-review в
этом PR уже нет — записать первым пунктом W7, до пушей, а не выпускать непроверенной.

### Спорное — токен или комментарий-обоснование (принятая в репо практика: `standings_table.dart:16-31`)

`fantasy/widgets/squad_field.dart:435` (`width: 96` — ширина места на поле), `:190`
(`Opacity(opacity: 0.3)` у перетаскиваемой карточки), `:231` (`Icon(icon, size: 20)` — 20 не лежит
на шкале иконок приложения 16/24/48, обоснования рядом нет);
`leagues/widgets/league_standings_table.dart:8-9` (`_placeWidth = 40.0`, `_pointsWidth = 56.0` —
названы, но не обоснованы, в отличие от соседней таблицы);
`core/widgets/round_strip.dart:64` (`height: 48` — литерал не введён веткой, но **переехал в `core/`**,
где планка выше, и виджет теперь общий для календаря и экрана очков);
`core/widgets/busy_filled_button.dart:44` (`dimension: 16` — докстрока обосновывает ширину 64, но не 16,
хотя смысл там же назван словами «индикатором **того же размера**»).
**Вердикт по всей группе: не блокеры.** По правилам репо приватная именованная константа с
обоснованием закрывает вопрос так же, как токен. Обязательного здесь ничего; `squad_field.dart:231`
(размер иконки 20) — единственное, что стоит либо привести к 24, либо объяснить строкой.

### Оправдано (проверено, не флагаю)

`core/widgets/club_monogram.dart:42-43` — `Colors.white`/`Colors.black` от
`ThemeData.estimateBrightnessForColor`, обоснование на `:38-39` («клубный цвет произволен — от почти
чёрного до жёлтого»); файл вне дифа.
`core/widgets/busy_filled_button.dart:39` — `Size(64, AppSizes.buttonHeight)` с прямой цитатой в
докстроке и высотой из токена — образцовый случай.
`fantasy/widgets/squad_field.dart:189` — `Colors.transparent` у `feedback` перетаскивания
(служебная прозрачность, не цвет интерфейса; комментария нет — стоит дописать строку), `:450`
(`width: 2` у рамки — аналог `strokeWidth`).
`fantasy/widgets/player_picker_sheet.dart:87-88` — `0.9`/`0.95` доли листа, обоснование выше.
`leagues/league_screen.dart:21` — `_prefetchExtent = 600.0`, параметр подгрузки, не стиль.
`fantasy/data/squad_layout.dart`, `squad_assembly.dart` — `squadSize = 15`, `startersSize = 11`,
`2-5-5-3`, `1-4-4-2`: правила §4.1 в `data/`, а не геометрия в виджетах.
`standings/widgets/standings_table.dart:115,126` (`width: 28`, `size: 24`) — код до базы сравнения;
диф этого файла, наоборот, **убирает** литерал `size: 16` в пользу `AppSizes.placeChangeIcon`.

---

## Осознанно локальное — проверено, дублей нет

- **Диалоги подтверждения.** `showDialog`/`AlertDialog` в `features/` — **ноль** вхождений
  (решение kickoff зафиксировано в `profile/profile_screen.dart:97-99`). Дублировать нечего.
- **`LeagueStandingsTable` ≠ `StandingsTable`.** У справочной таблицы восемь показателей,
  синхронизированные колонки, зоны еврокубков и полоса формы; у лиговой — четыре колонки,
  помещающиеся на телефон, и строка про пользователя. Обоснование в
  `league_standings_table.dart:10-15`, по коду совпадает.
- **`season_stats_table`** — набор строк по амплуа, не таблица-сетка. Общее с китом — только
  `_StatRow` ≈ `core/widgets/fact_row.dart` (отличие: `int` против `String` и `Text` против
  `Flexible(Text)`); свести стоит вместе с долгом Б, отдельной находкой не завожу.
- **Пагинация по прокрутке** (`league_screen.dart:21,41-79` + `data/league_table.dart`) —
  единственный постраничный список в приложении. Промоушен преждевременен; при появлении второго
  (прайс-лист) это готовый `core/paging/`.
- **Буфер обмена** — два вызова в одном файле (`league_card.dart:140,161`), и они честно разные
  (код против приглашения целиком), обоснование в докстроке `:88-91`. `Share`/`launchUrl` в
  `features/` — ноль вхождений, `core/widgets/external_link_button.dart` не продублирован.
- **Аватар/силуэт игрока** — такого виджета в приложении нет вовсе: игрок обозначается фамилией и
  номером. Дублировать нечего.
- **Цветовые маппинги** позиций, статусов и зон — по одному владельцу на маппинг
  (`core/football/positions.dart`, `core/l10n/enum_labels.dart`,
  `features/standings/data/standing_zones.dart`, `core/theme/hex_color.dart`).
- **Форматирование денег, очков, времени** — все 11 мест зовут `core` (`Money.format`,
  `signedPoints`, `plainPoints`, `leagueTime.formatDayAndTime`). Единственное исключение —
  `match_facts.dart:50` выше.
- **`AppBar`/`Scaffold`** — 13 экранов, все `Scaffold(appBar: AppBar(title: Text(...)))`. Две строки
  Material без своей механики; обёртка не окупается.
- **`_Choice`** (`favorite_club_selector.dart:97-101`), **`LeagueTitle`**, `_MiniLeagueInvitation`,
  `_NoClubLeagueNote`, `_TeamRequiredView` — по одному-двум вызовам, доменные; в кит не просятся.
  `_TeamRequiredView` и `RouteNotFoundScreen` (новый, этап 8) корректно построены на `StatusView`.
- **Скелетоны** — своих нет; единственная форма загрузки внутри класса №1.

## Что переиспользовано правильно

`StatusView` — **17 call-sites**, включая новый `core/router/route_not_found_screen.dart:34`;
`ScrollableStatus` (в том числе с передачей `controller`, как задумано);
`LoadFailureView` — 14; `SectionTitle`, `Armband`, `PlaceChange`, `DataAgeBanner`, `RoundStrip`,
`AccountGuard`, `ClubLogo` (6 из 9 гербов), `BusyFilledButton` (4 из 8 кнопок отправки),
`apiErrorLabel`/`formFieldError`/`ApiDomainErrorLabel.label` из `core/l10n/`,
`Money`/`points_format`/`league_time` из `core/`. Находки этапа 7 №1 (инлайновый `switch` по
`ApiException`), №2 (`SizedBox.square` вокруг `ClubLogo`), №3 (вторая реализация `_PlaceChange`),
№5 (лестница `_errorText`), №8 (дубль `margin`) закрыты — перепроверено по коду.
Единственный остаток находки №1 — `auth/sign_in_screen.dart:298-316` (`_FailureText` со своим
`switch`); он не чистый дубль (`apiErrorLabel` не различает офлайн, а `_FailureText` различает и
дедуплицируется с `errorText` поля), но докстрока `formFieldError` при этом заявляет четыре формы,
а пользуются им три. **Вердикт: долг** — либо `sign_in` переходит на кит, либо `apiErrorLabel`
получает ветку офлайна и `_FailureText` строится на нём.

---

## Итог: что делать до открытия PR и что записать долгом

**Делать сейчас** (всё — drop-in, суммарно ~25 строк, риск близок к нулю):
1. `ClubLogo` в `match_card.dart:65`, `match_header.dart:114`, `standings_table.dart:123` — обход §5.2.
2. `physics: const AlwaysScrollableScrollPhysics()` — минимум `leagues_screen.dart:133`,
   `points_screen.dart:135`, `league_standings_table.dart:43`; лучше все семь. **Это дефект, не дубль.**
3. `player_picker_sheet.dart:377` → `AppSizes.clubLogoRow`.
4. `AppSizes.emptyStateIcon = 48.0` → `status_view.dart:43`, `join_league_screen.dart:72`,
   `team_creation_form.dart:57`.
5. `team_creation_form.dart:94-97` → `BusyFilledButton`.
6. `clubsProvider` в `catalog_providers.dart` + 2 call-site'а.
7. `league_standings_table.dart:46` → `const Divider()`.
8. `git mv features/matches/data/live_polling.dart → core/time/live_refresh_ticker.dart` + 3 импорта
   (кросс-фичевый импорт создан этой веткой).
9. Снять девять no-op `copyWith(color: onSurfaceVariant)` на `bodySmall`/`labelSmall` — чистое удаление.

**Требует живого прогона, иначе первым пунктом W7:** `inputDecorationTheme` в `app_theme.dart`.

**Записать долгом в STAGES.md:**
- **Долг №1 — `AsyncView` + `CachedBody`, одним PR.** 14 + 9 call-sites, 11 файлов, из них 6 вне
  периметра W6. Всё-или-ничего. Сигнатуры выше. Делать до начала работ W7, отдельным PR.
- **Долг №2 — `SingleFieldForm`.** 3 call-site'а, пять осей вариативности; выносить контроллер
  состояния, не вёрстку. Плюс `sign_in_screen.dart:107,183` на `BusyFilledButton` и `_FailureText`
  на кит (или `apiErrorLabel` + ветка офлайна).
- **Долг №3 — `SheetHeader`.** 5 листов, выровнять `titleLarge` → `titleMedium` в
  `language_prompt.dart:87-93`. `AppSheet` **не заводить** — обоснование выше.
- **Долг №4 — вторичный цвет текста.** Либо `extension MutedText on TextTheme`, либо докрасить
  `labelMedium`/`bodyMedium` в `AppTypography` и снять все 18 `copyWith`.
- **Долг №5 — канон шкалы заголовка секции** (четыре варианта; вопрос к UX, потом правка) +
  `_SectionTitle` из `match_screen.dart:129-144` на `core/widgets/section_title.dart`.
- **Долг №6 (низкий) — `runReporting`** для пяти «выполнить и сообщить исход»;
  `plainNumber` вместо `plainPoints` для посещаемости.

**Не выносить (закрытые вопросы, чтобы не заводить повторно):** `AppSheet` (каркас листа);
восемь строк про жизненный цикл, общих у `deadline_countdown` и `LiveRefreshTicker` — прямой ответ
на вопрос автора в `deadline_countdown.dart:12-18`; обёртка над `Scaffold`/`AppBar`;
`core/paging/` до появления второго постраничного списка.

## Не проверялось

Бэкенд (`backend/`), лендинг, тесты (`mobile/test/`), ARB и полнота локалей (это `i18n-sweep`),
сгенерированный код (`lib/api/**`, `lib/l10n/app_l10n*.dart`, `*.freezed.dart`, `*.g.dart`),
рантайм-поведение — дефект физики прокрутки установлен по коду и контракту `ScrollPhysics`,
живьём в этом прогоне не воспроизводился; проверять на экране «Лигалар» с одной-двумя лигами.
`flutter analyze`/`flutter test` не запускались — прогон только читал код, правок не вносил.
