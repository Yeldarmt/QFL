# ds-parity — QFL-W6, этап 4b «Правка состава»

База сравнения: `ca85677` (+ неотслеживаемые файлы этапа, читались напрямую).
Кит: `mobile/lib/core/` (`widgets/`, `theme/`, `navigation/`, `l10n/`, `time/`, `money/`) — отдельного
репозитория UI-кита в проекте нет (`.claude/pipeline.config.md`: `ui_lib: —`), поэтому предусловие
о свежести внешних рефов не применяется. Вместо «наше ↔ китовое» проверялись два вопроса:
что дублирует уже написанное в `core/` и соседних фичах, и что просится в `core/` под этапы 5 и 7.

Прогон: 2026-09-01, до fix-loop.

## Вывод

Прямых дублей китовых виджетов нет: новый UI либо переиспользует `core/`, либо занимает
пустую нишу. Найдено **10** находок: 0 критичных, **4 major**, **5 minor**, **1 nit**.
Три major — не про красоту: диалог в `core/` говорит фичевыми ключами, главный жест этапа
собран мимо `InkWell`, а подсветка цели перетаскивания не рисуется вовсе.

Отдельно отмечено положительное: `unsavedChangesProvider` сразу заведён в `core/navigation/`
и не тянет в оболочку знание о фэнтези — ровно тот вынос, которого этот проход обычно требует
задним числом.

| # | Sev | Наше | Что уже есть / чего не хватает | Что теряем | Миграция |
|---|-----|------|-------------------------------|------------|----------|
| 1 | major | `_confirmLeaving` (`core/router/app_shell.dart:82-100`) | ключи `fantasyLeaveTitle/Body/Stay/Confirm` в файле слоя `core/` | переиспользуемость на этапах 5 и 7 | ключи + вынос диалога |
| 2 | major | `GestureDetector` (`squad_field.dart:187`) | `InkWell` × 7 и `ListTile` × 6 — все остальные тапы приложения | ripple, press-state, роль «кнопка» у скринридера | drop-in |
| 3 | major | `AlertDialog` (`app_shell.dart:86`) | `dialogTheme` в `app_theme.dart` не задан; `headlineSmall` в `AppTypography` не заполнен | радиус 28 против шкалы `AppRadius` (8/12/16) и прецедента `bottomSheetTheme` | правка темы |
| 4 | major | `DecoratedBox` подсветки цели (`squad_field.dart:173-181`) | рамка выделения в самом `SquadSlot` (`:451-456`) | подсветка цели **не видна**: рисуется под непрозрачной заливкой карточки | правка виджета |
| 5 | minor | `errorContainer`/`onErrorContainer` (`squad_field.dart:244-249`), `surfaceContainerHigh` (`squad_selection_bar.dart:46`) | `ColorScheme` в `app_theme.dart:15-28` этих ролей не задаёт | цвет берётся фолбэком Flutter, а не палитрой | правка темы |
| 6 | minor | `Icons.cloud_off_outlined` (`squad_field.dart:99`) | тем же значком `DataAgeBanner` (`data_age_banner.dart:37`) помечает «данные из кеша» | один значок — два разных смысла | сменить иконку |
| 7 | minor | `.copyWith(color: onSurfaceVariant)` × 3 | `bodySmall` и `labelSmall` уже покрашены в `textSecondary` = `onSurfaceVariant` | ничего — вызов пустой; это возврат находки 4a #3 | drop-in |
| 8 | minor | спиннер в кнопке (`team_header.dart:84-89`) | `TeamCreationForm` (`:94-96`) в том же состоянии просто гасит кнопку | две трактовки «запрос в полёте» в одной фиче | нужен общий виджет |
| 9 | minor | три `TextButton` (`squad_selection_bar.dart:79-90`) | `textButtonTheme` (`app_theme.dart:102-107`) не задаёт `minimumSize` | высота 40 при 48 у `FilledButton`; это единственный путь к повязке | правка темы |
| 10 | nit | `FilledButton.styleFrom(minimumSize: Size(0, 48))` (`team_header.dart:78-80`) | `filledButtonTheme` (`app_theme.dart:96`) | переопределение **оправдано**, но копирует число темы и обнуляет минимум 64 | drop-in |

---

## Находки подробно

### 1 (major). Диалог в `core/` говорит ключами фэнтези

`core/router/app_shell.dart:87-96` читает `l10n.fantasyLeaveTitle`, `fantasyLeaveBody`,
`fantasyLeaveStay`, `fantasyLeaveConfirm`.

Проверено: это **единственное** место во всём `core/`, где ключ локали назван по фиче. Остальные
`core/`-потребители ARB берут строго общие ключи — `navFantasy`/`navMatches`/… (`app_shell.dart:41-61`),
`dataAsOf` (`data_age_banner.dart:44`), `comingSoonTitle/Body` (`coming_soon_view.dart:23-24`),
`offlineTitle/Body`, `loadErrorTitle/Body`, `retry` (`load_failure_view.dart:52-54`). Исключение —
`core/l10n/enum_labels.dart`, но там ключи `matchStatus*` переводят значения серверного enum, а не
подписывают виджет.

Противоречие видно и в самом коде: docstring `AppShell` (`:12-17`) специально объясняет, что оболочка
«про содержание правки ничего не знает — только про флаг», и `unsavedChangesProvider` действительно
общий. Тексты этот принцип ломают.

Цена — на этапах 5 и 7: черновик трансферов (этап 5) и форма создания лиги (этап 7) поднимут тот же
флаг и получат диалог «Изменения состава пропадут» — неправду про свой экран.

Правка: переименовать четыре ключа в общие (`unsavedLeaveTitle`/`Body`/`Stay`/`Confirm`) в трёх ARB.
Тексты уже написаны нейтрально везде, кроме `fantasyLeaveBody` («изменения **состава** пропадут») —
его переформулировать. Либо, если экраны должны говорить о себе по-разному, — передавать копию
через `UnsavedChanges.set`.

### 2 (major). Единственный `GestureDetector` в приложении

`squad_field.dart:187` — `GestureDetector(onTap: …)` вокруг карточки игрока.

Инвентарь тапов в `mobile/lib` (проверено grep'ом, 14 мест):
`InkWell` — `standings_table.dart:100, 214`, `match_header.dart:107`, `match_card.dart:31`,
`match_timeline.dart:202`; `ListTile` — `team_list.dart:25`, `player_screen.dart:105`,
`squad_list.dart:75`, `profile_screen.dart:43, 83, 89`, `match_lineups.dart:105`.
`GestureDetector` — только новый. `Card` в проекте не используется ни разу: карточка собирается
как `Material(color: …, borderRadius: …)` + `InkWell` (`match_card.dart:28-33`).

Что теряет hand-rolled версия конкретно:
- **ripple и press-state** — единственная во всём приложении кликабельная поверхность без отклика
  на нажатие, притом это главное взаимодействие этапа;
- **`Feedback.forTap`** (`ink_well.dart:890`) — тактильный/звуковой отклик платформы;
- **роль «кнопка» у скринридера**: `InkResponse` оборачивает ребёнка в `Semantics(onTap: …)`
  (`ink_well.dart:1401-1406`); у голого `GestureDetector` действие в дерево семантики попадает,
  но узел не помечен как нажимаемый элемент — VoiceOver прочитает фамилию как текст.
- **`hitTestBehavior`**: у `GestureDetector` по умолчанию `deferToChild`, и тап по прозрачным
  участкам `Column` внутри карточки не сработает.

Миграция: drop-in — обернуть `SquadSlot` в `Material(type: MaterialType.transparency)` + `InkWell`
(`borderRadius: BorderRadius.circular(AppRadius.sm)`, как в `match_card.dart:29-32`) вместо
`GestureDetector`. `LongPressDraggable` при этом остаётся снаружи и жест не отбирает.

### 3 (major). Первый `AlertDialog` приложения — мимо темы

`app_shell.dart:84-99` — первый `showDialog` в проекте (проверено: в `HEAD` `showDialog`,
`AlertDialog`, `showAdaptiveDialog` не встречаются ни разу; единственная модалка базы —
`showModalBottomSheet` в `language_prompt.dart:49`, и она **стилизована**: `bottomSheetTheme`
задаёт `AppColors.surface` и верхние углы `AppRadius.lg`).

`dialogTheme` в `app_theme.dart` не задан, поэтому диалог берёт дефолты M3 (проверено по SDK,
`material/dialog.dart:1967-1991`):
- `shape` — `RoundedRectangleBorder(28.0)`. Шкала проекта — `AppRadius.sm/md/lg` = 8/12/16, и её
  docstring прямо называет `lg` радиусом «модальных листов и крупных контейнеров»;
- `titleTextStyle` — `textTheme.headlineSmall`, а `AppTypography.textTheme` (`:42-107`) эту роль
  не заполняет (в docstring: «остальные наследуются от базовой темы и уточняются, когда
  понадобятся» — этап 4b и есть тот момент). Заголовок выйдет Material-дефолтом 24/w400;
- `backgroundColor` — `colorScheme.surfaceContainerHigh`, роль не задана (см. находку 5).

Правка в `core/theme/app_theme.dart`: `dialogTheme: DialogThemeData(backgroundColor: AppColors.surface,
shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadius.lg)))` + `headlineSmall`
в `AppTypography`. Виджет при этом не трогается — он уже читает тему, а не пишет числа.

### 4 (major). Подсветка цели перетаскивания не рисуется

`squad_field.dart:173-181`: при наведении перетаскиваемой карточки цель оборачивается в
`DecoratedBox` с `Border.all(color: primary, width: 2)` и `BorderRadius.circular(AppRadius.sm)`.

`DecoratedBox` по умолчанию `position: DecorationPosition.background` (SDK,
`widgets/container.dart:70`) — декорация рисуется **под** ребёнком и на размер ребёнка не влияет.
Ребёнок здесь — `SquadSlot`, то есть `Container` тех же габаритов, с непрозрачной заливкой
(`surfaceContainer`) и тем же радиусом 8. `BorderSide.strokeAlign` по умолчанию
`strokeAlignInside` (`painting/borders.dart:73, 167`), то есть 2-пиксельное кольцо ложится по
внутреннему краю того же прямоугольника — и целиком закрывается заливкой карточки. Пользователь
подсветки не увидит.

Рядом — вторая реализация того же визуального токена, работающая иначе: `isSelected` в самом
`SquadSlot` (`:451-456`) кладёт `Border.all(primary, width: 2)` в `BoxDecoration` **Container'а**,
а `Container` добавляет отступ на толщину рамки (`widgets/container.dart:378-403` +
`painting/box_decoration.dart:220`). Значит на выделении содержимое карточки ужимается с 80 до
76 логических пикселей, и фамилия переносится/обрезается иначе, чем секунду назад.

Итого одна и та же «рамка 2 px цветом акцента» реализована дважды и ведёт себя противоположно:
одна невидима, вторая дёргает вёрстку. Правка — свести обе в `SquadSlot` одним признаком
(`isSelected` / `isDropTarget` → один `switch` по `border`), и тогда геометрия одна на оба случая.
Проверку видимости отдать `devtools-verify`.

### 5 (minor). Роли `ColorScheme`, которых у палитры нет

`ColorScheme` собирается в `app_theme.dart:15-28` от `ColorScheme.dark()` и переопределяет
`primary`, `onPrimary`, `secondary`, `onSecondary`, `surface`, `onSurface`,
`surfaceContainerHighest`, `onSurfaceVariant`, `outline`, `outlineVariant`, `error`, `onError`.

Новый UI обращается к трём ролям, которых там нет. Геттеры `ColorScheme` тихо подставляют соседа
(проверено по SDK, `material/color_scheme.dart:1202, 1212, 1272`):

| Роль | Где | Что получится |
|---|---|---|
| `errorContainer` | `_Notice` при `isAlert` (`squad_field.dart:244`) | `error` = `#E5534B` — сплошная заливка полной насыщенности |
| `onErrorContainer` | там же (`:247`) | `onError` = `#2A0A08` |
| `surfaceContainerHigh` | `SquadSelectionBar` (`squad_selection_bar.dart:46`) | `surface` = `#171C22` — тот же тон, что у `surfaceContainer` карточек и у `cardTheme` |

Практический итог: тревожная плашка — не «контейнер ошибки», а заливка цветом ошибки (симметрично
уже существующей «обычной» плашке, которая по той же причине заливается `secondary` = золотом,
но это наследие 4a). Панель выбора задумана приподнятой над полем, а по цвету совпадает с
`surface`; задуманной тональной иерархии `High` < `Highest` не существует.

Правка: либо задать роли в `app_theme.dart` (`errorContainer`/`onErrorContainer` — приглушённый
красный + светлый текст; `surfaceContainerHigh` — между `surface` и `surfaceRaised`), либо
пользоваться только теми ролями, которые палитра определяет. Второе дешевле, первое честнее.
`AppColors` отдельного «тревожного» цвета не содержит вовсе — ближайшее `error` (`:57`) и
`yellowCard` (`:54`, и он специально зарезервирован под карточку судьи).

### 6 (minor). Одна иконка — два смысла

`squad_field.dart:99` помечает «правки не сохранены» значком `Icons.cloud_off_outlined`.
Тем же значком `core/widgets/data_age_banner.dart:37` уже помечает «данные показаны из кеша,
обновить не удалось» — то есть состояние сети, а не состояние черновика. Оба — плашки
«иконка + текст» на одном и том же экране приложения.

Правка: взять для несохранённого что-то из семейства правки/сохранения (`Icons.sync_problem`,
`Icons.save_outlined`, `Icons.edit_note`), оставив `cloud_off` за возрастом данных.

### 7 (minor). Возврат драйфа типографики, починенного в 4a

`bodySmall` (`app_typography.dart:80`) и `labelSmall` (`:100`) уже несут
`color: AppColors.textSecondary`, а `colorScheme.onSurfaceVariant` — это тот же
`AppColors.textSecondary` (`app_theme.dart:23`). Значит `.copyWith(color: onSurfaceVariant)`
не меняет ничего.

Три новых места: `squad_selection_bar.dart:63-66` и `:72-75`, `squad_field.dart:498-501`.
Ровно эту находку 4a записал под #3 и починил («перекраска снята»). В `HEAD` остаётся один
такой же вызов (`squad_field.dart:466-468`, `fantasySlotEmpty`) — он из 4a и в скоуп этого
прохода не входит, но чинить их логично вместе.

Миграция: drop-in — снять `copyWith`. В `_Notice` (`:262`) `copyWith` **нужен**: там цвет
действительно зависит от тона.

### 8 (minor). Две трактовки «запрос в полёте»

`TeamHeader` (`:83-89`) на время сохранения подменяет надпись кнопки `CircularProgressIndicator`
16×16 со `strokeWidth: 2`. `TeamCreationForm` (`:94-96`) в том же положении просто гасит кнопку
(`onPressed: _isBusy ? null : _submit`) — спиннера нет. Это две кнопки одной фичи, стоящие на
соседних состояниях одного экрана. Разошлись и имена флагов: `isSaving` против `_isBusy`.

Других «занятых» кнопок в приложении нет: `CircularProgressIndicator` встречается ещё 8 раз, и все
8 — `Center(child: CircularProgressIndicator())` для загрузки экрана целиком
(`standings_screen.dart:103, 121`, `team_screen.dart:46, 80`, `player_screen.dart:45`,
`matches_screen.dart:42, 107`, `match_screen.dart:57`, `fantasy_screen.dart:57`).

Правка — см. кандидат P3 ниже; минимум — привести `TeamCreationForm` к тому же поведению.

### 9 (minor). Высота кнопок панели действий

`textButtonTheme` (`app_theme.dart:102-107`) задаёт только `foregroundColor` и `textStyle`.
Дефолт M3 для `TextButton` — `minimumSize: Size(64, 40)` (SDK, `material/text_button.dart:362`),
тогда как `filledButtonTheme` в этом же файле (`:96`) держит 48. Три кнопки
`SquadSelectionBar` (`:79-90`) выходят по 40 — при том, что собственный docstring виджета
(`:9-13`) называет их **единственным** путём к повязке капитана: на карточку шириной 96 кнопка
не помещается, а длинное нажатие занято перетаскиванием.

Не регрессия 4b: `sign_in_screen.dart:191, 272` живут с тем же дефолтом с этапа 3. Но 4b
утраивает число `TextButton` в приложении и ставит их на критический путь, так что момент
задать `minimumSize: Size(64, 48)` в `textButtonTheme` — этот.

### 10 (nit). Переопределение стиля кнопки в `team_header.dart` — оправдано

Проверено: `filledButtonTheme` действительно ставит `minimumSize: Size.fromHeight(48)`
(`app_theme.dart:96`), то есть бесконечную ширину. Все четыре остальные точки вызова
`FilledButton` — кнопки во всю ширину формы или пустого состояния (`account_guard.dart:43`,
`load_failure_view.dart:54`, `language_prompt.dart:116`, `team_creation_form.dart:94`), так что
дефолт темы для них верен, а кнопка в `Row` рядом с названием команды — первый случай, когда он
мешает. Комментарий в коде (`:74-77`) объясняет это точно. Возражений к самому переопределению нет.

Два мелких замечания к записи: `Size(0, 48)` заодно обнуляет минимальную ширину 64 (кнопка сможет
сжаться уже текста + паддингов, если имя команды длинное), и `48` — копия числа из темы, которая
разъедется молча. Аккуратнее: `minimumSize: const Size(64, 48)`, а высоту — общей константой рядом
с `AppSpacing`, если она понадобится и в `textButtonTheme` (находка 9).

---

## Кандидаты в общий слой (`core/`)

Ранжировано по «выигрыш × низкий риск».

### P1. `NoticeBanner` → `core/widgets/notice_banner.dart`

**Наше:** `_Notice` (`features/fantasy/widgets/squad_field.dart:232-274`) — приватный.
**Сигнатура:**
```dart
enum NoticeTone { info, alert }
class NoticeBanner extends StatelessWidget {
  const NoticeBanner({required this.icon, required this.text,
                      this.tone = NoticeTone.info, super.key});
}
```
**Распараметризовать:** ничего — виджет уже принимает `icon` + `text` + тон и доменных импортов
не имеет (после 4b он больше не читает `l10n` сам).
**Call-sites сейчас:** 4 в одном файле (`squad_field.dart:91, 93, 98, 104`).
**Call-sites дальше по STAGES.md:** этап 5 — «подсказка про лимит клуба появляется до сохранения»,
«недоступные по цене видны как недоступные», отказ фишки; этап 6 — статусы тура `live`/`provisional`
и строка «отменено VAR»; этап 7 — «любимый клуб не выбран, и экран это объясняет».
**Почему сейчас, а не в 4a:** тогда было 2 вызова и один тон, и проход честно записал «не дубль».
Сейчас 4 вызова, ось тона и три этапа впереди, которым это же нужно.
**Заодно:** сведёт геометрию с `DataAgeBanner` (иконка 16 против 20, без скругления против
`AppRadius.md`, во всю ширину против полей `AppSpacing.lg`) — сейчас в приложении две несводимые
«плашки иконка+текст». Переписывать `DataAgeBanner` на `NoticeBanner` не обязательно, но выбор
между ними должен стать осознанным, а не случайным.

### P2. `confirmDialog` → `core/widgets/confirm_dialog.dart`

**Наше:** `_confirmLeaving` (`core/router/app_shell.dart:82-100`).
**Сигнатура:**
```dart
Future<bool> confirmDialog(BuildContext context, {
  required String title, required String body,
  required String confirmLabel, required String cancelLabel,
});
```
**Распараметризовать:** четыре строки (сейчас зашиты ключами `fantasyLeave*` — находка 1).
**Call-sites:** 1 сейчас; этап 5 — подтверждение цены трансфера в очках («пользователь видит цену
до подтверждения» — открытый вопрос kickoff этапа 5 прямо называет «сохранение показывает
подтверждение с ценой» одним из двух вариантов); этап 7 — выход из мини-лиги, если появится.
**Осторожно:** решение kickoff этапа 3 — «выход из аккаунта без диалога» — закреплено тестом
(`test/features/profile/profile_account_test.dart:75-77`). Общий хелпер не повод его пересматривать.

### P3. Кнопка с состоянием «в полёте» → `core/widgets/`

**Наше:** две разошедшиеся реализации (находка 8).
**Сигнатура:** `BusyFilledButton({required bool isBusy, required VoidCallback? onPressed,
required Widget child})` — подменяет ребёнка спиннером размера текста и глушит `onPressed`.
**Распараметризовать:** ничего доменного.
**Call-sites:** 2 сейчас (`team_header.dart:72`, `team_creation_form.dart:94`); этап 5 — сохранение
трансфера и включение фишки; этап 7 — создание лиги и вступление по коду. Четыре формы впереди.
**Риск:** низкий, но кандидат слабее P1/P2 — можно ограничиться выравниванием двух текущих мест.

### P4. Перенесено из задела 4a — статус на 4b

- **`SectionTitle` → `core/widgets/`** — без изменений: 5 реализаций в трёх фичах, 4b новых
  не добавил.
- **`CountdownBuilder` → `core/time/`** — без изменений: 3 реализации жизненного цикла таймера.
- **`LetterBadge`** — 4b добавил **четвёртый** случай идиомы `Semantics(слово) → ExcludeSemantics(знак)`:
  номер очереди автозамены (`squad_field.dart:490-503`). Прежние три: `_Armband`
  (`squad_field.dart:514-544`), `_Badge` формы (`form_badges.dart:74-98`), номер игрока
  (`squad_list.dart:78-86` + `match_lineups.dart:109-117`). Вердикт 4a («скорее правило в CLAUDE.md,
  чем виджет») подтверждается: четвёртый случай снова визуально не такой, как три предыдущих —
  у него нет контейнера вовсе, это голый `Text`. Общая у всех четырёх только семантика.
  Предложение прежнее: записать идиому правилом, виджет не заводить.
- **`AppIconSize`** — 4b новых числовых размеров иконок не внёс (использованы `size: 20` из 4a
  и `size: 16` из базы). Долг остаётся, регрессии нет.

### P5. Уже вынесено правильно — фиксируется как прецедент

`unsavedChangesProvider` + `UnsavedChanges` (`core/navigation/unsaved_changes.dart`) заведены сразу
в `core/`, флагом, а не черновиком, и с `onDiscard` вместо знания оболочки о фэнтези. Docstring
(`:6-14`) называет будущих потребителей поимённо — трансферы этапа 5 и создание лиги этапа 7.
Это ровно тот вынос, который проход обычно требует постфактум; находки 1 и P2 — только про тексты
вокруг него, не про сам механизм.

---

## Осознанно остаётся локальным

- **`SquadEditing`** (`squad_field.dart:19-38`) — доменная группа колбэков поля, не вёрстка.
- **`_EditableSlot`** (`squad_field.dart:154-190`) — обвязка `LongPressDraggable`/`DragTarget`
  вокруг `SquadSlot` по `int playerId`; вне состава смысла не имеет.
- **`SquadSelectionBar`** — завязан на `SquadPlayer` и ARB-ключи повязок. Пересмотреть на этапе 5,
  если рынок трансферов заведёт вторую панель «выбран объект → действия».
- **`SquadSlot`, `_PositionRow`, `_BenchRow`, `_Armband`** — вердикт 4a в силе; 4b добавил им
  признаков, но не вывел за пределы фэнтези.
- **`SquadProblem` + `SquadProblemLabel`** (`data/squad_problem_label.dart`) — расположение
  обосновано в docstring (`:5-10`) и обосновано верно: в отличие от `error_labels.dart` и
  `enum_labels.dart`, переводящих коды сервера, `SquadProblem` придуман в фиче. Конвенция явного
  `switch` соблюдена.
- **`SquadDraft`, `squadDraftProvider`** — доменное состояние, не UI.

## Категории без находок

- **Состояния экрана** — `StatusView`, `LoadFailureView`, `ScrollableStatus`, `AccountGuard`
  переиспользованы (`fantasy_screen.dart:9-11`), копий нет.
- **Ошибки API** — `ApiDomainError.label(l10n)` из `core/l10n/error_labels.dart` (`fantasy_screen.dart:250`),
  своего разбора нет; `round_locked` разобран кодом, а не строкой.
- **Деньги, локаль, время** — `Money`, `l10n.localeName`, `core/time/countdown.dart` не тронуты
  и не продублированы.
- **Позиции** — `position.label(l10n)` из `core/l10n/enum_labels.dart`.
- **SnackBar** — `_tell` (`fantasy_screen.dart:258-260`) повторяет `external_link_button.dart:67`
  дословно, но это две строки поверх `snackBarTheme` (`app_theme.dart:149-156`), который уже задаёт
  фон, типографику, поведение и радиус. Заводить обёртку не из-за чего.
- **Сетка и радиусы** — весь новый UI берёт `AppSpacing`/`AppRadius`; чисел-отступов в дифе нет.
  Литералы `2` (толщина рамки) и `16` (сторона спиннера) — размеры компонента, а не шаг сетки;
  прецедент 4a #10 их допускает.
- **Зависимости** — drag-and-drop собран на `LongPressDraggable`/`DragTarget` из Flutter, пакета
  не добавлено (§11, FEATURE-MAP R6). `deps-audit` можно оставить в `skip`.
