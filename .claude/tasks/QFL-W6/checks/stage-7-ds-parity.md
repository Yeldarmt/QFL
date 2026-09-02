# DS parity — QFL-W6, этап 7 «Лиги»

База сравнения: `git diff 37ef492` + untracked-файлы (`git status`).
Кит в этом проекте — `mobile/lib/core/` (`ui_lib: —` в `pipeline.config.md`): `core/widgets/`, `core/theme/`, `core/l10n/`, `core/football/`.
Новый UI этапа: `features/leagues/` (список, карточка, таблица, лист создания, экран вступления) + `features/profile/widgets/favorite_club_selector.dart`.

Известный долг этапа 5/6 (`STAGES.md:328`) повторно не заводится: `AsyncView`, `AppSheet`/`SheetHeader`, `ClubLogo` в `match_card`/`match_header`/`standings_table`, размеры в `core/theme`. Новые экраны добавили к нему счётчиков — см. раздел «Покрыто известным долгом».

## Находки

| # | Sev | Наше | DS-аналог / куда просится | Что теряем | Миграция | Уверенность |
|---|-----|------|---------------------------|------------|----------|-------------|
| 1 | **medium** | Инлайновый `switch` по `ApiException` вместо готового хелпера кита. `features/profile/widgets/favorite_club_selector.dart:83-87` — `switch (error) { final ApiDomainError domain => domain.label(l10n), _ => l10n.profileFavoriteClubFailed }`. То же в `features/leagues/join_league_screen.dart:125-129` и `features/leagues/widgets/league_creation_sheet.dart:114-118` (там же плюс ветка `null`). | `apiErrorLabel(error, l10n, fallback: ...)` — `core/l10n/error_labels.dart:99-103`, ровно эта же реализация. Уже используется соседним листом: `features/fantasy/widgets/chips_sheet.dart:123`, `features/fantasy/fantasy_screen.dart:357`. | Разъезд таксономии отказов: хелпер — единственная точка, где решается «что показать, когда отказ не доменный». Четыре копии `switch` означают, что следующее правило (например, отдельная подпись для `ApiUnavailable`, как это уже делает `LoadFailureView`) попадёт в одну из них. | Drop-in в `favorite_club_selector.dart` (одно выражение). В двух формах — `_failure == null ? null : apiErrorLabel(_failure!, l10n, fallback: ...)` после проверки на пустоту/поле. | Высокая |
| 2 | **medium** | Клубный герб собирается вручную в каждом месте: тройка `name` / `logoUrl` / `colorHex` + `SizedBox.square(dimension: size)` вокруг + `Icon(Icons.shield_outlined)`, когда клуба нет. `features/leagues/widgets/league_card.dart:67-82` и `features/profile/widgets/favorite_club_selector.dart:40-50, 134-142`. | Просится **в кит** — расширить `core/widgets/club_logo.dart`: `ClubLogo.forClub(TeamShort? club, {double size})` (и/или `Team`), которая сама раскладывает тройку полей, сама держит квадрат и сама рисует щит-заглушку при `null`. Сигнатура ниже. | `SizedBox.square` вокруг `ClubLogo` — мёртвая обёртка: `ClubLogo` уже задаёт `width`/`height` и монограмме (`club_monogram.dart:29-31`), и `Image.network` (`club_logo.dart:29-30`). Остальные пять call-site'ов приложения (`catalog/widgets/team_list.dart:26`, `catalog/player_screen.dart:106`, `catalog/team_screen.dart:134`, `fantasy/widgets/player_picker_sheet.dart:373`) обёртки не ставят — то есть этап завёл два места, где размер задаётся дважды и может разойтись. Заглушка-щит уже в двух фичах: «нет клуба» рисуется одинаково, а решается в двух файлах. | `SizedBox.square` в `favorite_club_selector.dart` — снять сейчас, drop-in (в `league_card.dart` обёртка оправдана: она же задаёт размер `Icon`-ветке). Именованный конструктор — правка в ките + 8 call-site'ов; безопасно делать после этапа. | Высокая |
| 3 | **medium** | `_PlaceChange` (`features/leagues/widgets/league_standings_table.dart:173-204`) — независимая вторая реализация `_PositionChange` (`features/standings/widgets/standings_table.dart:151-172`): та же семантика (`null` и `0` → ничего), те же иконки `arrow_drop_up`/`arrow_drop_down`, тот же `size: 16`, тот же `primary`/`error`. | Просится **в кит**: `core/widgets/place_change.dart`. Сигнатура ниже. | Копия в `standings/` **уже хуже новой**: у неё нет `Semantics` — направление несёт только цвет и форма стрелки, скринридер не читает ничего. Новый виджет это исправил (`league_standings_table.dart:186-195` с `container: true` и подписью), но только у себя: справочная таблица клубов осталась с дефектом доступности, который на этом этапе был осознанно закрыт рядом. Дальше расходиться будут не стили, а доступность. | Нужны пропсы: в `standings/` вместо пустоты стоит `SizedBox(width: AppSpacing.sm)` и обёртка `SizedBox(width: AppSpacing.md)` (колоночная вёрстка), в лигах — `Padding(left: xs)` и `Shrink`. Общий компонент = `change` + подписи (`up`/`down`) + `placeholder`/паддинг параметром. Правка в ките + 2 call-site'а. | Высокая |
| 4 | **high** | Форма из одного поля переписана третий раз. `features/leagues/widgets/league_creation_sheet.dart:38-150` и `features/leagues/join_league_screen.dart:46-163` — построчные клоны `features/fantasy/widgets/team_creation_form.dart:30-148`: те же три поля состояния (`_isBusy`, `ApiException? _failure`, `bool _is<X>Empty`), тот же `onChanged`, снимающий отказ, тот же `_errorText` (пустота → `fieldMessage` → подпись кода → общая подпись), тот же `_submit` (`if (_isBusy) return` → `trim` → пустота → `setState` → `try/on ApiException` → `mounted`). | Просится **в кит**: `core/widgets/single_field_form.dart`. Сигнатура ниже. | Механика вся неочевидная и вся уже один раз обдумана: гонка двойного нажатия, снятие отказа при правке, приоритет `fields:` над доменным кодом, проверка `mounted` после `await`. Третья копия означает, что следующая правка любого из этих четырёх правил починит один экран из трёх. `team_creation_form.dart:15-21` и `league_creation_sheet.dart:25-29` уже содержат один и тот же абзац комментария про `max_length=64` — скопированное обоснование как признак скопированного кода. | Нужны пропсы, не drop-in: у `team_creation_form` и `join_league_screen` есть герой-шапка (иконка/заголовок/текст) и `SingleChildScrollView`, у листа — `SafeArea` + `viewInsets`; кнопка в двух местах `BusyFilledButton`, в третьем — голый `FilledButton` (`team_creation_form.dart:94-97`, отдельная мелкая нестыковка с китом). Разумный размер выноса — контроллер состояния + `errorText`, вёрстку оставить экранам. | Высокая |
| 5 | **medium** | `_errorText` — та же лестница «пустота → `fieldMessage(field)` → `ApiDomainError.label` → общая подпись» в трёх местах: `league_creation_sheet.dart:111-119`, `join_league_screen.dart:123-130` (без `fieldMessage`), `team_creation_form.dart:108-119`; четвёртый вариант — `features/auth/sign_in_screen.dart:298-316`. | Просится **в кит**: `core/l10n/error_labels.dart` рядом с `apiErrorLabel` — `String? formErrorText(ApiException? failure, AppL10n l10n, {String? field, required String fallback, String? emptyText})`. | Порядок веток здесь — правило, а не вкусовщина: `fields:` конкретнее подписи кода, и это обосновано комментарием в двух файлах. Копия без `fieldMessage` (`join_league_screen`) уже отличается от двух других — то есть лестница разошлась в первом же этапе, где её скопировали. | Дёшево, и **отдельно от находки 4**: чистая функция, четыре call-site'а меняются на одно выражение. Полезно даже если вынос формы (4) не делать. | Высокая |
| 6 | **low** | `ref.watch(teamsProvider).value?.value ?? const <Team>[]` — `features/profile/widgets/favorite_club_selector.dart:33` и `features/fantasy/widgets/player_picker_sheet.dart:227`. | В `features/catalog/catalog_providers.dart` — производный `clubsProvider` (`Provider<List<Team>>`), отдающий уже развёрнутый список. | Двойная распаковка `AsyncValue` → `Cached` торчит в виджетах: правило «пусто, пока справочник не загружен» продублировано, и виджет знает про внутреннее устройство кеша. Это не кит, а data-слой, но ровно тот же класс дублирования. | Drop-in: новый провайдер + 2 call-site'а. | Высокая |
| 7 | **low** | Герой-шапка формы собрана руками: `Icon(..., size: 48, color: theme.colorScheme.onSurfaceVariant)` + `SizedBox(height: AppSpacing.lg)` + текст. `features/leagues/join_league_screen.dart:70-80`, ранее — `features/fantasy/widgets/team_creation_form.dart:55-71`. | Это внутренности `core/widgets/status_view.dart:43-56` (та же иконка 48/`onSurfaceVariant`, тот же ритм отступов). Либо `StatusView` c формой в слоте `action`, либо вынести шапку (`StatusHeader`) и переиспользовать её и в `StatusView`, и в формах. | Магическое `48` и цвет иконки теперь живут в трёх местах (`size: 48` — единственные три вхождения в приложении, `grep`), причём одно из них — кит. Правка «иконки пустых состояний стали 56» пройдёт мимо двух форм. Плюс расхождение уже есть: `join_league_screen` в отличие от `team_creation_form` вообще без заголовка — только иконка и мелкий текст. | Нужны правки: `StatusView` — `Center` без прокрутки и без `stretch`, форме это не годится напрямую. Дешёвый вариант — вынести только шапку. | Средняя |
| 8 | **low** | `margin: EdgeInsets.symmetric(horizontal: AppSpacing.lg, vertical: AppSpacing.xs)` дважды на карточках одного списка: `features/leagues/widgets/league_card.dart:34-37` и `features/leagues/leagues_screen.dart:174-177`. | Локальный `const` на фичу (в `features/leagues/widgets/`), в кит не просится: `cardTheme.margin = EdgeInsets.zero` (`core/theme/app_theme.dart:85`) — осознанное решение, отступ задаёт список. | Приглашающий блок и карточка лиги стоят в одном `ListView` встык; разъезд литералов сдвинет их друг относительно друга. | Drop-in. | Высокая |

## Кандидаты в кит — сигнатуры

**1. `core/widgets/club_logo.dart` (расширение, находка 2)**
```dart
// Клуба может не быть вовсе (лига без клуба, профиль без выбора) — щит рисует
// сам компонент, а не каждый вызывающий.
factory ClubLogo.forClub(TeamShort? club, {double size, IconData placeholder});
factory ClubLogo.forTeam(Team? team, {double size, IconData placeholder});
```
Распараметризовать: два генерированных типа (`Team` в `catalog`/`profile`, `TeamShort` в `League.club`) — общего интерфейса у них нет, поэтому две фабрики или адаптер-record `({String name, String logoUrl, String? colorHex})`. Call-sites: `league_card.dart:67-82`, `favorite_club_selector.dart:40-50, 134-142`, `catalog/widgets/team_list.dart:26`, `catalog/player_screen.dart:106`, `catalog/team_screen.dart:134`, `fantasy/widgets/player_picker_sheet.dart:373` (+ три места из известного долга, где до сих пор голая `ClubMonogram`).

**2. `core/widgets/place_change.dart` (находка 3)**
```dart
class PlaceChange extends StatelessWidget {
  const PlaceChange({
    required this.change,        // null или 0 — ничего не рисуем
    required this.semanticsUp,   // подпись скринридеру, готовая строка
    required this.semanticsDown,
    this.placeholder = const SizedBox.shrink(),
    this.padding = EdgeInsets.zero,
  });
}
```
Распараметризовать: ARB-ключи остаются у вызывающего (`leaguePlaceUp/Down` в лигах, у справочника своих ещё нет — их надо добавить, это и есть починка доступности), плюс заглушка и паддинг под колоночную вёрстку `standings_table`. Call-sites: 2.

**3. `core/l10n/error_labels.dart` (находка 5)**
```dart
String? formErrorText(
  ApiException? failure,
  AppL10n l10n, {
  String? field,          // имя поля в конверте `fields:`; null — не читать
  required String fallback,
  String? emptyText,      // подпись локальной проверки на пустоту
  bool isEmpty = false,
});
```
Распараметризовать: только имя поля и три подписи; порядок ветвей — правило кита. Call-sites: 4.

**4. `core/widgets/single_field_form.dart` (находка 4, самый крупный)**
```dart
class SingleFieldForm extends StatefulWidget {
  const SingleFieldForm({
    required this.label,        // labelText поля
    required this.actionLabel,  // подпись кнопки
    required this.emptyText,    // «введите название»
    required this.failureText,  // общая подпись отказа
    required this.onSubmit,     // Future<void> Function(String value) — бросает ApiException
    this.field,                 // имя поля для `fields:`
    this.initialValue,
    this.autofocus = true,
    this.header,                // герой-шапка или заголовок листа — Widget?
  });
}
```
Распараметризовать: репозиторный вызов уходит в `onSubmit` (провайдер читает вызывающий), ARB-ключи — параметрами, вёрстка-обёртка (`SingleChildScrollView` vs `SafeArea` + `viewInsets`) остаётся снаружи — компонент отдаёт поле + кнопку + `errorText`. Call-sites: 3 (`team_creation_form`, `league_creation_sheet`, `join_league_screen`); `sign_in_screen` не считаю — там свой контроллер с таймером повторной отправки.

## Покрыто известным долгом (счётчики выросли, отдельных находок не заводил)

- **`AsyncView`**: этап добавил ещё две копии `switch` по `AsyncValue` с `_ => Center(child: CircularProgressIndicator())` — `leagues_screen.dart:64-75`, `league_screen.dart:100-111`.
- **`AppSheet`/`SheetHeader`**: заголовков модальных листов стало **пять** — `league_creation_sheet.dart:70-76` и `favorite_club_selector.dart:120-126` (новые) к `onboarding/language_prompt.dart:87-93`, `fantasy/widgets/chips_sheet.dart:59-65`, `fantasy/widgets/player_picker_sheet.dart:177-180`. Три из пяти уже несут комментарий «как в листе выбора языка» — обоснование скопировано вместе с кодом.
- **Размеры в `core/theme`**: конкретный кросс-фичевый дубль — `_emblemSize = 32.0` (`league_card.dart:10`) и `_logoSize = 32.0` (`favorite_club_selector.dart:13`): одно и то же (логотип клуба в строке списка) в двух фичах. Просится в `AppSizes` (`clubLogoRow`). Плюс новые `_placeWidth = 40.0` / `_pointsWidth = 56.0` (`league_standings_table.dart:7-8`) рядом с шестью такими же локальными константами `standings_table.dart:15-30`.

## Осознанно локальное (проверено, дублей нет)

- **`LeagueStandingsTable`** — не дубль `StandingsTable` (`features/standings/widgets/standings_table.dart`): у той восемь показателей, горизонтальная прокрутка колонок, зоны еврокубков и полоса формы; здесь четыре колонки, помещающиеся на телефон, и строка — команда пользователя, а не клуб. Обоснование записано в файле (`league_standings_table.dart:10-15`), проверил по коду — совпадает. Единственная общая деталь (`_HeaderCell`-подобная ячейка фиксированной ширины с `labelSmall`/`onSurfaceVariant`) слишком мелка для выноса при разной вёрстке шапки.
- **Пагинация по прокрутке** (`league_screen.dart:21, 62-80`) и состояние страницы (`features/leagues/data/league_table.dart` — `hasMore`/`loading()`/`append()` с дедупликацией по `team.id`) — единственный постраничный список в приложении (`grep` по `loadMore|hasMore|extentAfter` даёт только `features/leagues/`). Промоушен преждевременен; когда появится второй (прайс-лист на W7+ — самый вероятный), это готовый `core/paging/paged_list.dart` — механика `_prefetchIfShort` про «страница не заполнила планшет» одноразовым знанием быть не должна.
- **Копирование кода приглашения** (`league_card.dart:122-129`) — единственное обращение к `Clipboard` в приложении. Пара «действие + снек-подтверждение» повторяет `core/widgets/external_link_button.dart:67`, но там снек про **отказ**, а не про успех, и общего компонента из этого пока не выйдет.
- **`LeagueTitle` (`features/leagues/data/league_title.dart`)** — доменная подпись из ARB по `LeagueKindEnum`. Место верное: расширение `core/l10n/enum_labels.dart` было бы удобнее, но подпись клубной лиги склеивается с `club.name` — то есть это фичевая логика, а не подпись перечисления. Одна фича, два call-site'а внутри неё.
- **`_Choice`** (`favorite_club_selector.dart:97-101`) — обёртка над `int?`, чтобы отличить «закрыл лист» от «выбрал „без клуба“». Одноразовый приём под одно API, в кит не просится.
- **`_MiniLeagueInvitation`, `_NoClubLeagueNote`, `_TeamRequiredView`** — по одному вызову каждый; `_TeamRequiredView` корректно построен на `StatusView`, а не своей вёрсткой.
- **`ListTile(contentPadding: EdgeInsets.zero)`** — четыре вхождения, все внутри `features/profile/` (три в `profile_screen.dart`, одно в `favorite_club_selector.dart`), обусловлены внешним паддингом экрана профиля. Локальная конвенция одной фичи, не кит.

## Что переиспользовано правильно

`StatusView` (`leagues_screen.dart:91, 127`, `league_screen.dart:136`), `ScrollableStatus` (`leagues_screen.dart:126`, `league_screen.dart:134` — с передачей `controller`, как задумано), `SectionTitle` (`leagues_screen.dart:136, 142`), `LoadFailureView` (`leagues_screen.dart:70`, `league_screen.dart:106`), `BusyFilledButton` (`league_creation_sheet.dart:100`, `join_league_screen.dart:107`), `ClubLogo` (а не голая `ClubMonogram` — рубильник §5.2 соблюдён), `AccountGuard` (`leagues_screen.dart:53`, `join_league_screen.dart:33`), `AppSpacing`/`AppRadius` — хардкода отступов в дифе не найдено. `ApiDomainErrorLabel.label` и `fieldMessage` из кита используются (претензия находок 1 и 5 — только к обёртке вокруг них, не к самим подписям).

## Не проверялось

Бэкенд (`apps/fantasy/leagues.py`, команда `seed_fantasy_rivals`), data-слой лиг и профиля (`leagues_repository.dart`, `profile_repository.dart`, `leagues_providers.dart`, `profile_providers.dart` — кроме находки 6), тесты, ARB — вне периметра ds-parity.
