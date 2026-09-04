# DS parity — QFL-W7, этап 7 «Настройки пушей в профиле»

База сравнения: `git diff 85bb026` + неотслеживаемые файлы (этап не закоммичен), ветка
`feature/QFL-W7-push-share-landing`. Контекст: `mobile/` (Flutter/Dart).

Кит проекта — внешнего нет (`pipeline.config.md`: `ui_lib: —`), его роль играют
`mobile/lib/core/widgets/` (13 виджетов) и `mobile/lib/core/theme/` (`AppSpacing`, `AppRadius`,
`AppSizes`, `AppColors`, `ThemeData`). Material-примитивы Flutter заменять не требуется, периметр —
`features/` ↔ `core/`.

UI, добавленный этапом: `lib/features/profile/push_settings_screen.dart` (новый),
`lib/features/profile/widgets/club_sheet.dart` (новый, вынос из существующего),
одна строка перехода в `lib/features/profile/profile_screen.dart`.

Прогон: диф этапа + breadth-свип субагентом по всему `mobile/lib/` (7 функциональных категорий:
плашки, листы, тайлы настроек, заголовки секций, строка клуба, пикеры, снеки).

## Итог

| Направление | Вердикт |
|---|---|
| Хардкод цветов/отступов/радиусов в обход `core/theme/` | **0 находок** — весь добавленный UI ходит через токены |
| Дубли внутри дифа | **1 подтверждённая** — `_SystemOffNotice` = вторая приватная копия `_Notice` из `squad_field.dart` |
| Отказ от `SectionTitle` | **обоснован** — это два разных компонента, не один с разными полями |
| Кандидаты в кит | 3 сильных (плашка, шапка листа, заголовок секции в списке с полями), 2 отклонённых |
| Устранённый дубль | `ClubRow`/`chooseClub` — этап вынес общий виджет вместо второй копии ✔ |

## 1. Хардкод в обход `core/theme/` (CLAUDE.md, ТЗ §8)

**Ноль находок.** Проверено грепом по пяти осям во всех трёх новых файлах
(`push_settings_screen.dart`, `widgets/club_sheet.dart`, `core/settings/push_preferences.dart`):

| Ось | Что искали | Результат |
|---|---|---|
| Цвет | `Color(`, `Colors.<цвет>`, прямой `AppColors` в `features/` | 0 — всё через `theme.colorScheme` (`surfaceContainerHighest`, `onSurfaceVariant`) |
| Отступы | числовые `EdgeInsets.*(N)`, `SizedBox(height: N)` | 0 — 6 отступов, все `AppSpacing.xs/sm/md/lg` |
| Радиус | `BorderRadius.circular(N)`, `Radius.circular(N)` | 0 — единственный радиус `AppRadius.md` (`push_settings_screen.dart:356`) |
| Размеры | `size: N`, `width: N`, `height: N` | 0 — логотип клуба через `AppSizes.clubLogoRow` |
| Типографика | `fontSize`, `FontWeight`, `TextStyle(` | 0 — всё через `theme.textTheme.*` |

Для сравнения, вне дифа хардкод в репозитории ещё есть (`data_age_banner.dart:36` `size: 16`,
`squad_field.dart:236` `size: 20`, `form_badges.dart:92` `Colors.white`) — этап их не добавлял и не
трогал.

## 2. Дубли внутри дифа

| # | Наше | Что уже есть | Что теряем | Миграция | Уверенность |
|---|------|--------------|------------|----------|-------------|
| 1 | `_SystemOffNotice` — `Container(padding: all(md), decoration: BoxDecoration(color, circular(AppRadius.md)))` (`push_settings_screen.dart:344-378`) | `_Notice` — приватный класс в `features/fantasy/widgets/squad_field.dart:196-241`, **тот же рецепт слово в слово**: `Container` + `padding: all(AppSpacing.md)` + `BoxDecoration(color, BorderRadius.circular(AppRadius.md))` | Ничего в рантайме — теряет кит: одна и та же плашка описана дважды в двух фичах, и следующая правка (обводка? тень? другой радиус?) придёт только в одну из них. Плюс форма не следует за `cardTheme` (`app_theme.dart:81-89`), где тот же `AppRadius.md` уже задан централизованно | Нужен общий виджет — см. кандидат A. Не drop-in: у копий разная ось (`Row` icon+text против `Column` title+body) | **высокая** |

**Важная деталь про цвет.** `_SystemOffNotice` берёт `surfaceContainerHighest`, `_Notice`
в спокойном состоянии — `secondaryContainer`. В теме это **один и тот же** `AppColors.surfaceRaised`
(`app_theme.dart:22,33`): две плашки рисуются идентичным цветом через две разные роли `ColorScheme`.
Это отдельный маленький разъезд — при промоушене роль надо выбрать одну.

**Что в находке №1 НЕ дефект.** Палитра выбрана правильно: `surfaceContainerHighest` — ровно то,
чем красит себя `DataAgeBanner` (`core/widgets/data_age_banner.dart:29`), «плашка состояния» кита.
Роль `errorContainer`, выведенная в теме под «объясняющий, а не бедствующий» фон
(`app_theme.dart:38-44`), здесь не нужна: отказ в разрешении на пуши — не ошибка приложения.

## 3. Отказ от `core/widgets/section_title.dart` — обоснован

Комментарий этапа (`push_settings_screen.dart:49-51`) называет одну причину из трёх, и все три верны.

| Ось | `SectionTitle` (кит) | Заголовок в настройках пушей |
|---|---|---|
| Поля | `EdgeInsets.fromLTRB(lg, sm, lg, 0)` — рассчитан на edge-to-edge список | Список сам несёт `padding: EdgeInsets.all(AppSpacing.lg)` → замена дала бы **32 px** по бокам, вдвое против остальных строк |
| Типографика | `titleSmall` | `titleMedium` — как в профиле (`profile_screen.dart:38,85`); замена молча уменьшила бы заголовки |
| Состав | есть слот `trailing` (счётчик игроков) | счётчика нет и не будет |

Это не один компонент с разными отступами, а два разных: «заголовок секции в списке без полей»
(состав, очки, лиги — 7 call-site'ов) и «заголовок секции в списке с полями» (профиль, настройки
пушей). Замена была бы регрессом, отказ правильный. Но см. кандидат C — второй вариант в ките всё
же нужно назвать: без имени он уже форкнулся четырежды (§7).

## 4. Устранённый дубль (в плюс этапу)

`ClubRow` + `chooseClub` (`features/profile/widgets/club_sheet.dart`) — строка «любимый клуб» и лист
выбора вынесены из `favorite_club_selector.dart` в общий файл вместо второй копии для гостя.
`favorite_club_selector.dart` похудел на 97 строк и теперь только решает, куда писать выбор
(`/me/` против `Device.favorite_team`). Это и есть то, что ds-parity обычно требует постфактум.

Свип подтверждает: категория «строка выбранного клуба» — единственная из семи, где дублей **нет
вовсе**, и `ClubRow` в ней канон с двумя потребителями. Похожий рецепт «`ListTile` + `ClubLogo`
в `leading`» встречается ещё в четырёх местах (`league_card.dart:44-54`, `team_list.dart:29-37`,
`player_picker_sheet.dart:363-373`, строки внутри самого `club_sheet.dart:97-106`), но там другие
сущности — лига, команда справочника, игрок; дублированием это не является.

Место выбрано верно — `features/profile/`, а не `core/widgets/`: оба call-site'а внутри одной фичи,
виджет тянет доменную модель `Team` и фичевые ARB-ключи (`profileFavoriteClub*`). В кит просится,
только если клуб начнут выбирать за пределами профиля.

## 5. Кандидаты в кит

### A. Плашка-объяснение → `core/widgets/notice_card.dart` (сильный, и единственный, что закрывает находку №1)

Шесть способов нарисовать «объяснение в рамке», из них два — буквально один рецепт:

| Место | Контейнер | Содержимое |
|---|---|---|
| `features/profile/push_settings_screen.dart:352-375` `_SystemOffNotice` **(этап)** | `Container` + `all(md)` + `circular(AppRadius.md)`, `surfaceContainerHighest` | `Column`: `titleSmall` + `bodySmall.onSurfaceVariant` |
| `features/fantasy/widgets/squad_field.dart:196-241` `_Notice` | `Container` + `all(md)` + `circular(AppRadius.md)`, `secondaryContainer`/`errorContainer` | `Row`: `Icon(size: 20)` + `bodySmall` |
| `core/widgets/data_age_banner.dart:27-52` | `Container` во всю ширину, **без** радиуса | `Row`: `Icon(size: 16)` + `bodySmall` |
| `features/leagues/leagues_screen.dart:169-207` `_MiniLeagueInvitation` | `Card` | `titleSmall` + `bodySmall` + 2 кнопки |
| `features/leagues/leagues_screen.dart:215-259` `_NoClubLeagueNote` | голый `Padding` | `bodySmall` + `TextButton` |
| `features/fantasy/widgets/squad_field.dart:243-270` `_EmptySquad` | голый `Padding` | `titleMedium` + `bodySmall` |

`DataAgeBanner` под это не подходит по форме: он полоса во всю ширину без радиуса, у него 7
call-site'ов и своя роль («данные от HH:MM», §3.4). Нужен второй виджет, а не расширение первого.

Предлагаемая сигнатура:

```dart
/// Плашка-объяснение: почему экран ведёт себя так, а не иначе.
///
/// Отличается от [DataAgeBanner] формой: та — полоса во всю ширину над списком,
/// эта — скруглённый блок внутри списка с полями.
class NoticeCard extends StatelessWidget {
  const NoticeCard({
    required this.text,
    this.title,          // `titleSmall` над текстом; null — плашка в одну строку
    this.icon,           // иконка слева; null — без неё
    this.isAlert = false, // непорядок против состояния: errorContainer vs surfaceRaised
    super.key,
  });
}
```

Распараметризовать нечего: ни `_SystemOffNotice`, ни `_Notice` не держат провайдеров, моделей API
и фичевых ARB-ключей — только строки от call-site'а и флаг тона.
Call-sites сразу: 2 (`_SystemOffNotice` + `_Notice` × 4 вызова в `squad_field.dart`).
Цена: правка в ките + унификация роли цвета (`surfaceContainerHighest` и `secondaryContainer` — один
и тот же `AppColors.surfaceRaised`, надо оставить одну).

### B. Шапка модального листа → `core/widgets/sheet_header.dart` (сильный)

Пять листов, у каждого своя копия `SafeArea` → `Padding` → `Semantics(header: true)` → `Text`:

| Файл | Строки | Типографика | Отступ шапки | Параметры вызова |
|---|---|---|---|---|
| `features/profile/widgets/club_sheet.dart` **(этап)** | 21-25, 78-92 | `titleMedium` | `all(lg)` | `useSafeArea`, `isScrollControlled` |
| `features/leagues/widgets/league_creation_sheet.dart` | 12-15, 55-75 | `titleMedium` | `fromLTRB(...)` | `useSafeArea`, `isScrollControlled` |
| `features/fantasy/widgets/chips_sheet.dart` | 14-16, 45-64 | `titleMedium` | `symmetric(horizontal: lg)` | `useSafeArea`, **нет** `isScrollControlled` |
| `features/fantasy/widgets/player_picker_sheet.dart` | 40-43, 145-200 | `titleMedium` | `fromLTRB(lg, md, sm, 0)` | `useSafeArea`, `isScrollControlled` |
| `features/onboarding/language_prompt.dart` | 49-51, 71-91 | **`titleLarge`** | `all(lg)` | **нет** `useSafeArea`, `isScrollControlled` |

Копии разошлись по трём осям сразу — размер заголовка, отступ и параметры открытия. Кнопка закрытия
есть только в `player_picker_sheet`; drag-handle нет нигде. Пропуск `useSafeArea` в
`language_prompt` — не косметика: лист режется под home-indicator.

Одна конвенция при этом уже сложилась, 5 из 5: лист открывает top-level функция
(`chooseClub`, `showChipsSheet`, `showPlayerPicker`, `showLeagueCreationSheet`, приглашение языка) —
на неё и надо опереть хелпер:

```dart
/// Шапка модального листа: заголовок и необязательное действие справа.
class SheetHeader extends StatelessWidget {
  const SheetHeader({required this.title, this.trailing, super.key});
  final String title;      // строка из ARB call-site'а
  final Widget? trailing;  // кнопка закрытия / действие
}

/// Открывает лист с параметрами, одинаковыми для всех листов приложения.
Future<T?> showAppSheet<T>({
  required BuildContext context,
  required WidgetBuilder builder,
});  // useSafeArea: true, isScrollControlled: true — фиксированно
```

Распараметризовать нечего: доменных зависимостей в шапке нет ни у одной из пяти копий.
Call-sites: 5. Цена: drop-in для четырёх; по `language_prompt` нужен ответ, `titleLarge` там
осознанный (первый экран приложения) или разъезд.

**Этап этот дубль не создал** — он его перенёс из `favorite_club_selector.dart`, число копий не
изменилось. Находка идёт в долг кита, а не в правки этапа.

### C. Заголовок секции в списке с полями → второй конструктор `SectionTitle` (сильный)

Четыре копии голого `Text(..., style: theme.textTheme.titleMedium)` в роли заголовка секции, две
из них добавил этап:

| Файл | Строка | Отбивка вокруг |
|---|---|---|
| `features/profile/profile_screen.dart` | 38 | после — `SizedBox(height: AppSpacing.md)` |
| `features/profile/profile_screen.dart` | 83-86 | после — `SizedBox(height: AppSpacing.md)` |
| `features/profile/push_settings_screen.dart` | 57-60 **(этап)** | после — ничего |
| `features/profile/push_settings_screen.dart` | 141 **(этап)** | **перед** — `SizedBox(height: AppSpacing.lg)`, после — ничего |

Три разных решения об отбивке на четыре заголовка одного вида, в двух экранах в одном тапе друг от
друга. Предлагается расширить существующий кит, а не заводить пятый вариант:

```dart
// core/widgets/section_title.dart
/// Заголовок секции в списке, который сам несёт поля (профиль, настройки).
/// Отличается от [SectionTitle] отсутствием горизонтальных полей и размером:
/// `titleMedium` против `titleSmall` — в списке с полями заголовок крупнее.
const SectionTitle.inset({required String title, String? trailing});
```

Распараметризовать нечего — зависимостей нет.
Call-sites: 4 (+ две вариации вне дифа, §7). Цена: drop-in по call-site'ам, правка файла кита.

### D. Строка перехода со стрелкой — **отклонено, осознанно локальное**

`ListTile(contentPadding: EdgeInsets.zero, leading: Icon, title: Text, trailing: chevron_right,
onTap:)` — `profile_screen.dart:44-50` (добавлена этапом), `:51-57`, `club_sheet.dart:48-65`
(`ClubRow`). Механики здесь нет: `ListTile` уже примитив, `listTileTheme` (`app_theme.dart:95-98`)
уже держит цвета, различие — два литерала.

`contentPadding: EdgeInsets.zero` встречается 9 раз, и все 9 — в трёх файлах профиля, потому что
оба экрана суть `ListView(padding: EdgeInsets.all(AppSpacing.lg))`. Поднять ноль в `listTileTheme`
**нельзя**: строки внутри листов (`club_sheet`, `chips_sheet`, `player_picker_sheet`) идут
edge-to-edge и поле им нужно — глобальный ноль сломал бы их молча. Механика дешёвая и заперта в
одной фиче; если и выносить, то только вместе с кандидатом C, как `SettingsTile`.

### E. Снек — **отклонено, выигрыш меньше цены**

`ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(...)))` — 9 call-site'ов в 7
файлах (`push_settings_screen.dart:168` — этап, `favorite_club_selector.dart:57`,
`fantasy_screen.dart:350,375`, `chips_sheet.dart:120,122`, `league_card.dart:146,166`,
`core/widgets/external_link_button.dart:67`, плюс свой случай `core/push/push_host.dart:65-88`).
Оформление централизовано в `snackBarTheme` (`app_theme.dart:218-222`), расхождений по вёрстке нет —
дублируются три строки вызова, а не механика; вокруг них уже свёрнуты три локальные обёртки
(`_tell`, `_act`, `_save`). Дисциплина «взять `messenger` до `await`» соблюдена во всех местах,
включая новое. Максимум, что тут стоит завести, — `void showAppSnack(BuildContext, String)`;
к этапу отношения не имеет.

## 6. Осознанно локальное (проверено, дублями не является)

- `_CategoryTile`, `_QuietHours`, `_DeviceClubRow` (`push_settings_screen.dart`) — фичевые: читают
  `PushCategoryKey`, `pushPreferencesProvider`, `sessionProvider` и держат правило §4.5 «гостю
  показать, но не дать переключить». В кит не просятся.
- `PushPreferences` / `PushCategoryKey` (`core/settings/push_preferences.dart`) — не UI; лежат в
  `core/settings/` рядом с `SettingsStore`, где им и место.
- `SwitchListTile` (2 вхождения) и `showTimePicker` (1, обёрнут в `_QuietHours._pick`) — первые в
  приложении, выносить нечего. `showDatePicker` в репозитории нет вовсе.
- Форматирование времени идёт через `MaterialLocalizations.formatTimeOfDay` — своей реализации не
  заведено.
- `ClubLogo` использован из кита; монограмма вручную нигде не собирается (долг №1 этапа 1 не
  вернулся).

## 7. Долги кита вне дифа этапа

Заголовок секции форкнулся **четырежды** при живом `core/widgets/section_title.dart`:

1. `SectionTitle` (кит) — `titleSmall`, `fromLTRB(lg, sm, lg, 0)`, 7 вызовов;
2. `features/matches/match_screen.dart:129-145` — приватный класс **`_SectionTitle`**, почти копия:
   `titleMedium` и `fromLTRB(lg, sm, lg, sm)`, 3 вызова;
3. `features/catalog/widgets/squad_list.dart:55-60` — `Padding(fromLTRB(lg, lg, lg, sm))` +
   `titleSmall`, свои метрики при стиле кита;
4. голый `Text(titleMedium)` в профиле и настройках пушей — 4 места (кандидат C).

Этап здесь ни при чём, но это объясняет, почему кандидат C стоит закрывать в ките, а не подпоркой
по месту: без имени в ките заголовок секции расходится сам собой.

## 8. Побочное наблюдение (не DS, но видно на экране)

`pushQuietHoursTitle` («Тихие часы» / «Тыныш сағаттар») рендерится **дважды подряд**: заголовком
секции (`push_settings_screen.dart:141`) и title'ом свитча (`:260`). Между ними нет ничего.
Либо заголовок секции лишний, либо свитчу нужен свой ключ — в решении 2 kickoff'а этапа он и назван
иначе, «не беспокоить ночью».
