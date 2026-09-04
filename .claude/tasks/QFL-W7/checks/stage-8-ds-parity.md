# DS parity — QFL-W7, этап 8 «Шеринг картинкой»

База сравнения: `git diff 4310a68 -- mobile` + неотслеживаемые файлы этапа (не закоммичены),
ветка `feature/QFL-W7-push-share-landing`. Контекст: `mobile/` (Flutter/Dart).

Кит проекта — внешнего нет (`ui_lib: —`), его роль играют `mobile/lib/core/widgets/` (15 виджетов)
и `mobile/lib/core/theme/` (`AppColors`, `AppSpacing`, `AppRadius`, `AppSizes`, `AppTypography`).

Новое в этапе:
- `core/share/{card_renderer,share_channel,share_service,share_providers}.dart` — инфраструктура рендера/шеринга
- `features/share/{squad_share_button,round_share_button}.dart` + `features/share/widgets/{share_card,squad_share_card,round_share_card}.dart` — карточки-холсты
- `features/fantasy/widgets/points_line.dart` — вынос приватного `_Line` из `round_summary.dart`

## Итог

| Направление | Вердикт |
|---|---|
| Дубль `SquadSlot`/`PositionRow` в `squad_share_card.dart` | **не дубль** — обоснованное расхождение (решение 2 kickoff), см. §2 |
| Хардкод цвета/отступов/радиуса в обход `core/theme/` | **0 находок** — весь новый UI ходит через `AppSpacing`/`AppRadius`/`colorScheme` |
| `_maxSlot` (68.0), `_logoSize` (28.0) — константы холста | **подтверждённая находка**: обе описаны в коде точно тем языком, каким в `AppSizes` описаны `clubLogoRow`/`emptyStateIcon` («меньше, чем …, потому что …») — но не туда вынесены; `_maxSlot` вдобавок разошёлся с числом, с которым сравнивает себя в комментарии |
| `_offscreenGap` (100.0), `shareCardSize` (360×450) | **не находки** — законный размер холста / техническая величина рендера, не про сетку отступов |
| `theme.textTheme.displayMedium` в `round_share_card.dart:50` | **подтверждённая находка** — роль не заполнена в `AppTypography.textTheme`, крупная цифра итога рисуется дефолтным Material-стилем, а не по токену |
| `PointsLine` — место выноса | **подтверждённая находка** — используется двумя фичами (`features/fantasy/` и `features/share/`), по прецеденту `Armband`/`NoticeCard`/`SectionTitle` должен жить в `core/widgets/` |
| Переиспользование кита | `Armband`, `ClubLogo` в `squad_share_card.dart` — оба взяты готовыми, не переписаны |

## 1. Хардкод в обход `core/theme/`

Проверено по пяти осям (`Color(`, числовые `EdgeInsets`/`SizedBox`, `BorderRadius.circular(N)`,
`size:`/`width:`/`height:` литералы, `fontSize`/`FontWeight`/`TextStyle(`) во всех новых файлах
`core/share/` и `features/share/`.

- Отступы и радиусы — только `AppSpacing.*`/`AppRadius.*` (`share_card.dart`, `squad_share_card.dart`,
  `round_share_card.dart`, `points_line.dart`).
- Цвета — только `theme.colorScheme.*` (`primary`, `onSurfaceVariant`) и `AppTheme.dark` целиком
  (карточка намеренно тёмная всегда, решение 4 kickoff, `card_renderer.dart:62-66`) — не точечный
  цвет мимо схемы, а осознанный выбор темы целиком.
- Типографика — везде `theme.textTheme.*`, кроме одного случая (см. находку ниже).

Три числовые константы вне `AppSpacing`/`AppRadius`/`AppSizes`, требующие разбора отдельно:

### 1.1 `_offscreenGap = 100.0` (`core/share/card_renderer.dart:112`) — не находка
Технический сдвиг слоя `Overlay` за край экрана, чтобы `RepaintBoundary` существовал и красился, но
был не виден человеку. Не имеет отношения к визуальной сетке — это не отступ между элементами UI, а
«достаточно большое число», которое работает при любом размере экрана. Аналогов в `AppSpacing` нет и
не должно быть: `AppSpacing`/`AppRadius` про ритм макета, а не про офскрин-трюки рендера.

### 1.2 `shareCardSize = Size(360, 450)` (`features/share/widgets/share_card.dart:9`) — не находка, законный холст
Фиксированный размер экспортируемой картинки, продиктованный внешним ограничением (пропорция 4:5,
формат ленты Telegram/WhatsApp), а не шагом сетки приложения — как размер иллюстрации или брейкпоинт,
это другая категория величин, чем `AppSpacing`/`AppSizes` (внутренние отступы/размеры элементов
экрана). Уже вынесен в единственную именованную константу и переиспользован в обоих местах вызова
(`squad_share_button.dart:67`, `round_share_button.dart:46`) — то есть ровно то поведение, которого
`AppSizes` добивается для остальных величин. Оставить на месте.

### 1.3 `_maxSlot = 68.0` и `_logoSize = 28.0` (`features/share/widgets/squad_share_card.dart:174,178`) — подтверждённая находка
Обе снабжены ровно тем комментарием, каким в `AppSizes` объясняются существующие токены —
`clubLogoRow`: «меньше стороны логотипа в шапке (40) намеренно», `_logoSize`: «меньше, чем в строке
списка: здесь он подпись к фамилии, а не самостоятельный знак» (line 176-178). Это признак величины,
которая должна быть в `AppSizes`, а не приватной константой файла: она уже сегодня определяется
**через сравнение с другим именованным размером**, только тот размер не назван токеном.

Хуже того, `_maxSlot` разошёлся с числом, с которым сам себя сравнивает. Комментарий (line 88-91):
«ширина места… столько же, сколько у карточки поля без её полей» — то есть должен считаться от
`SquadSlot.width = 96` (`features/fantasy/widgets/squad_field.dart:421`, не тронут этим PR) минус
`padding: EdgeInsets.all(AppSpacing.sm)` с каждой стороны: `96 − 2×8 = 80`. Реальное значение — `68`,
разница 12pt. Либо комментарий врёт про происхождение числа, либо число один раз поправили под
экран и забыли поправить комментарий — та же болезнь, от которой `AppSpacing`/`AppSizes` и придуманы
(см. их же документацию: «однажды поменяли бы… и молча уменьшили», `app_spacing.dart:59-65`).
`squad_field.dart:421` — тоже голый литерал (`width: 96`, вне `AppSizes`), но это предыдущий долг вне
этой правки; здесь он важен только как контекст: новое число в диффе претендует быть произведено от
старого, но не является.

**Миграция**: вынести оба в `AppSizes` (например `shareSquadSlotWidth`, `shareLogoSize`) рядом с
`clubLogoRow`, посчитать `shareSquadSlotWidth` от актуального `width: 96` карточки поля (или
задокументировать, почему не от него) и поправить комментарий на верное число. Не drop-in — нужно
решить, действительно ли 68 было осознанным сужением ради compact-раскладки на холсте 360pt, или
поправить на 80.

## 2. `SquadSlot`/`PositionRow` (`squad_field.dart`) vs карточка состава для шеринга — не дубль

Обоснованное расхождение, а не переписанная своей вёрсткой копия кита:

| | `squad_field.dart` (экран) | `squad_share_card.dart` (холст) |
|---|---|---|
| Фон карточки | `Material` + `surfaceContainer`/`surfaceContainerHighest`, рамка по `highlight` | нет фона вовсе — просто `Column` |
| Пустые места | рисует (`SquadSlot()` без игрока) | не рисует — на холсте всегда полный старт |
| Жесты | `InkWell.onTap`, `LongPressDraggable`, `DragTarget` | нет — статичная картинка |
| Подпись линии (амплуа) | есть (`PositionRow` рисует `position.label`) | нет — на компактном холсте только карточки |
| Номер замены (`benchOrder`) | есть | нет — скамейки на холсте нет вовсе (решение 3 kickoff) |
| Клубный логотип | нет (справочник клуба на поле не показывается) | есть (`ClubLogo`, решение 6 kickoff) |

Совпадает только домен-логика перебора (`for (position, players) in layout.starters`) — это чтение
одной и той же модели `SquadLayout`, а не дублирование виджета. Решение записано в STAGES.md
(kickoff этапа 8, решение 2: «`SquadField` прокручивается и тянет перетаскивание… оба рассчитаны на
экран, а не на холст») и на практике подтверждено — ни фон, ни границы, ни подписи амплуа, ни
интерактивность в холст не перенесены и не должны быть. Компоненты кита (`Armband`, `ClubLogo`)
внутри переиспользованы правильно (см. §4) — своей копией переписана не механика кита, а именно
экранная карточка `SquadSlot`, которую копировать было бы неверно (холст не прокручивается, жестов
нет, значит и её взаимодействие ей не нужно).

## 3. `theme.textTheme.displayMedium` — подтверждённая находка

`features/share/widgets/round_share_card.dart:50`:
```dart
Text(
  plainPoints(round.total ?? 0, locale),
  ...
  style: theme.textTheme.displayMedium?.copyWith(color: theme.colorScheme.primary),
),
```
Это самый крупный и самый важный текст всей картинки — собственный комментарий файла: «ради него
картинкой и делятся, и в превью мессенджера читается только он» (line 45-46). Но `displayMedium` —
роль, которую `AppTypography.textTheme` **не заполняет** (`app_typography.dart:42-107` объявляет
только `displaySmall`, `titleLarge/Medium/Small`, `bodyLarge/Medium/Small`, `labelLarge/Medium/Small`
— комментарий на line 40-41 прямо говорит: «заполнены только те роли… остальные наследуются от
базовой темы»). `ThemeData(fontFamily: AppTypography.fontFamily, textTheme: AppTypography.textTheme)`
подтягивает для незаполненных ролей стандартный Material-текст (не Inter-начертание,
`fontVariations` не проставлены, размер и `letterSpacing` — дефолт Material 3 `displayMedium`
(45sp), а не значение из шкалы приложения) — семейство шрифта после `apply(fontFamily:)` останется
Inter, но кегль, насыщенность через `fontVariations` и межбуквенный интервал — нет, то есть самая
заметная цифра карточки не подчиняется дизайн-системе приложения, а определяется тем, что Flutter
подставил по умолчанию.

При этом в `AppTypography` уже есть роль ровно для этого случая — `displaySmall`, документирована
буквально как «счёт матча и прочие крупные числа» (`app_typography.dart:43-44`). Похоже, это она и
имелась в виду.

Не первое место в репозитории с этим классом бага — `features/matches/widgets/match_header.dart:156`
берёт `headlineSmall` (тоже не заполнен в `AppTypography.textTheme`) без пояснений — но это вне дифа
этапа 8, не трогается этой правкой. Два случая одного паттерна — аргумент **добавить недостающие
роли (`displayMedium` и/или `headlineSmall`) в `AppTypography.textTheme`**, а не чинить точечно:
иначе третий разработчик наткнётся на то же снова.

**Миграция**: `round_share_card.dart:50` — заменить `displayMedium` на `displaySmall` (готовая роль,
предназначена для этого) либо явно завести `displayMedium` в `AppTypography.textTheme`, если 32sp
`displaySmall` окажется мал для холста 360×450. Drop-in, если брать `displaySmall`.

## 4. Переиспользование кита — без замечаний

- `Armband` (`core/widgets/armband.dart`) — взят как есть в `squad_share_card.dart:_Slot` (line 162-167),
  без переписывания.
- `ClubLogo` (`core/widgets/club_logo.dart`) — взят как есть там же (line 145-150), включая рубильник
  `club_logos_enabled` — комментарий в коде прямо это фиксирует как решение kickoff.
- `NoticeCard`, `SectionTitle`, `FactRow` — этому этапу не понадобились: на холсте нет ни плашек
  состояния, ни заголовков секций, ни строк «подпись — значение» в их форме (см. §2 о том, почему
  холст рисует свою, более простую линию).

## 5. Кандидаты в кит

### Кандидат A — `PointsLine` → `core/widgets/points_line.dart`

**Наше**: `features/fantasy/widgets/points_line.dart` (строка «подпись слева, значение справа»,
опция `emphasized`), вынесена этим этапом из приватного `_Line` в `round_summary.dart`
(`git diff 4310a68 -- .../round_summary.dart`: `_Line` целиком удалён, заменён на публичный `PointsLine`).

**Call-sites сегодня**:
- `features/fantasy/widgets/round_summary.dart` — тот, ради чьей приватной копии виджет и делался
- `features/share/widgets/round_share_card.dart` — **другая фича**, импортирует
  `package:qfl/features/fantasy/widgets/points_line.dart` напрямую (line 6 файла)

**Почему это находка, а не «локальная обёртка»**: второй call-site — межфичевый импорт виджета из
чужой папки `features/`, а это ровно тот сценарий, из-за которого в `core/widgets/` уже лежат
`Armband`, `NoticeCard`, `SectionTitle`, `ClubLogo` — у каждого в шапке файла написано «в ядре, а не
в фиче, потому что рисуют два экрана/две фичи» (например `armband.dart:8-10`, `notice_card.dart:6-9`,
`section_title.dart:6-10`). `PointsLine` — точно такой же случай (собственный комментарий файла:
«общий виджет у экрана расшифровки и у карточки шеринга», `points_line.dart:6`), но по факту остался
в `features/fantasy/widgets/`, и `features/share/` тянет его оттуда напрямую, а не из `core/`.

Отличие от `FactRow` (упомянутое в самом файле, line 10-12: «тот показывает факт справочника…, этот
стоит внутри карточки, поля которой заданы снаружи») обоснованно объясняет, почему это НЕ слияние с
`FactRow`, но не объясняет, почему это не отдельный виджет **в том же `core/widgets/`, рядом с**
`FactRow` — вопрос ставился про соседей по папке, не про слияние в один класс.

**Предлагаемая сигнатура в ките** — без изменений интерфейса, просто новое место:
```dart
// core/widgets/points_line.dart
class PointsLine extends StatelessWidget {
  const PointsLine({required this.title, required this.value, this.emphasized = false, super.key});
  final String title;
  final String value;
  final bool emphasized;
}
```
Распараметривать нечего — виджет уже свободен от доменных импортов (`api/export.dart`,
`round_breakdown.dart` и т.п. в нём нет, только `flutter/material.dart` и `AppSpacing`).

**Миграция**: переместить файл, поправить два импорта (`round_summary.dart`,
`round_share_card.dart`). Drop-in.

**Уверенность**: высокая — совпадает и по факту (межфичевый импорт уже существует), и по прецеденту
(четыре виджета кита обоснованы этой же фразой в комментариях).

## Осознанно локальное

- `ShareCard`, `SquadShareCard`, `RoundShareCard`, `SquadShareButton`, `RoundShareButton` — специфичны
  продукту (тур, состав, капитан, фишки §4.3), в кит не просятся.
- `CardRenderer`/`ShareChannel`/`ShareService`/`share_providers.dart` — уже в `core/share/`, а не в
  `features/`, ровно там, где должны быть: не про виджеты кита, а про инфраструктуру рендера/шеринга,
  и решение положить их в `core/` этап принял сам (обоснование зависимости от `share_plus` и отказ от
  `screenshot` — в шапке `card_renderer.dart:8-18`).
- `shareCardSize`, `_offscreenGap` — см. §1, законные локальные величины холста/рендера, не токены
  дизайн-системы.
