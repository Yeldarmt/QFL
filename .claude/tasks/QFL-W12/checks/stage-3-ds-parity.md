# QFL-W12, этап 3 «Битва клубов — экран» — ds-parity

Дата: 2026-09-25. База сравнения: `08da19f`. Контекст: mobile (Flutter/Dart).

Роль дизайн-системы в проекте играют `mobile/lib/core/widgets/` + `mobile/lib/core/theme/`
(`pipeline.config.md`: `ui_lib: —`). Внешнего кита нет, поэтому предусловие «свежесть кита»
сводится к рабочему дереву: сверялось состояние на `08da19f` плюс неиндексированные файлы этапа.

Файлы этапа (UI): `club_meeting_card.dart`, `club_meeting_row.dart`, `club_battle_table.dart`,
`club_battle_screen.dart`, `core/widgets/result_badge.dart`, `core/football/match_result.dart`,
плюс правки `standings/widgets/form_badges.dart`, `leagues/leagues_screen.dart`,
`fantasy/home_screen.dart`.

## 1. Что заменяется уже существующим

| # | Наше | Аналог в репо | Что теряет своя версия | Миграция | Уверенность |
|---|------|---------------|------------------------|----------|-------------|
| 1 | `club_battle_table.dart:137` — `ClubLogo(size: 24)` числом в виджете | `AppSizes.clubLogoRow` (32) и соседи-токены в `core/theme/app_spacing.dart`; тот же литерал `24` уже стоит в `standings_table.dart:131` | Прямой запрет CLAUDE.md («цвета/отступы/типографика — через `ThemeData` и `core/theme/`»). Два места с одним смыслом («логотип в строке таблицы») и без общего имени разъедутся молча — ровно тот сценарий, который описан в доке `AppSizes.placeChangeIcon` | Завести `AppSizes.clubLogoTable = 24.0` и перевести обе таблицы. Drop-in | высокая |
| 2 | `club_meeting_card.dart:158–193` — приватный `_Score` | `matches/widgets/match_header.dart:136–170` — приватный `_Score`, тот же рецепт: прочерк `l10n.valueMissing`, счёт одной строкой из ARB, `headlineSmall`, горизонтальный `Padding` | Ничего функционально, но копия родилась уже разошедшейся: `AppSpacing.sm` против `AppSpacing.md` и ARB `clubBattleScore: "{home} : {away}"` против `matchScore: "{home}:{away}"` — на экране, который в доке объявлен «раскладкой шапки матча», счёт набран иначе | Вынести `core/widgets/score_text.dart` (см. §2.1) и договориться об одном разделителе. Нужен параметр под бейдж под счётом | высокая |
| 3 | `club_meeting_card.dart:116–155` — приватный `_Side` | `match_header.dart:98–134` — приватный `_Club`: `Column` → `ClubLogo` → `AppSpacing.sm` → название `maxLines: 2`, по центру, с многоточием | (а) клуб в карточке битвы **не нажимается**, хотя выглядит как клуб в шапке матча, который ведёт в §2.3, и хотя строка таблицы прямо под ним в клуб ведёт (`ClubBattleTable.onClubTap`); (б) логотип 40 (умолчание `ClubLogo`) против 48 в шапке матча | Вынести `core/widgets/club_column.dart` (см. §2.2) с необязательным `onTap` и `size`. Нужны пропсы | высокая |
| 4 | `club_battle_table.dart:59–178` — `_Header`/`_Row`/`_Stat` | `leagues/widgets/league_standings_table.dart:70–175` — `_Header`/`_Row` с тем же рецептом: `Padding(horizontal: lg, vertical: sm)`, шапка `labelSmall` + `onSurfaceVariant`, числовые клетки фиксированной ширины с `textAlign.end`, последняя колонка `titleSmall` | Разделителей между строками нет, тогда как у лиговой таблицы `Divider(height: 1)`; на одном и том же экране список встреч и таблица идут сплошняком | Не drop-in: строка тут клуб с логотипом, у соседа — команда человека. Общим делается только клетка показателя (см. §2.3), остальное осознанно остаётся локальным — доказательство в доке самого `ClubBattleTable`, и оно убедительно | средняя |
| 5 | `club_battle_screen.dart:254–281` — `_NoClubNote` | `leagues_screen.dart:236–275` — `_MiniLeagueInvitation`; `push_settings_screen.dart:344–367` — `_SystemOffNotice` | Третья копия рецепта «заголовок `titleSmall` → `AppSpacing.xs` → пояснение `bodySmall` → отбивка → кнопка» на приподнятой поверхности. Расхождения уже есть: отбивка перед кнопкой `md` против `lg`, контейнер `NoticeCard` против `Card` | `NoticeCard.titled(title:, body:, action:)` (см. §2.4). Нужна правка в «ките» — новый именованный конструктор | высокая |

### Что сделано правильно и переписывать не надо

- **`ResultBadge` + `MatchResult` — это и есть образцовая находка ds-parity, выполненная заранее.**
  Приватные `_Result`/`_Badge` из `form_badges.dart` подняты в `core/widgets/` и `core/football/`,
  перечисление отделено от представления, `form_badges.dart` ужат до ряда. Ровно то, что этот
  проход обычно требует постфактум.
- `ClubLogo` используется везде, где показывается клуб, — рубильник `club_logos_enabled` (§5.2) и
  монограмма не потеряны ни в одном из трёх новых виджетов.
- Экран собран из готового ядра: `RoundStrip`, `SectionTitle`, `StatusView`, `ScrollableStatus`,
  `LoadFailureView`, `NoticeCard`, `AccountGuard`. Ручных копий этих механик в этапе нет.
- `plainPoints(..., locale)` вместо `'$value'` в таблице — в отличие от `LeagueStandingsTable` и
  `StandingsTable`, которые печатают числа интерполяцией. Здесь новый код **лучше** прецедента.
- `theme.colorScheme.surfaceContainerHighest` для подсветки своей строки — не находка: роль в этом
  репо используется напрямую в восьми местах (`team_header`, `transfers_header`, `squad_field`,
  `zone_legend`, `opponent_label`, …), и `NoticeCard` тут не при чём — там про плашки-сообщения.

### Один дефект, который ловится тем же взглядом

`club_battle_table.dart:113–120`: `InkWell` → `Container(color: …)`. Непрозрачный `Container`
закрывает чернильный отклик, и подсвеченная строка (ровно та, которую человек и жмёт чаще всего)
нажимается без ряби, а остальные — с рябью. У обоих соседей-таблиц такого нет, потому что там
`Padding`/`SizedBox`. Замена: `Ink(color: …)` вместо `Container`, либо цвет на `Material` снаружи.

## 2. Кандидаты в `core/widgets/`

| # | Наше | Предлагаемая сигнатура | Что распараметризовать | Call-sites |
|---|------|------------------------|------------------------|-----------|
| 2.1 | `_Score` карточки встречи + `_Score` шапки матча | `ScoreText({required String? home, required String? away, TextStyle? style})` или проще — `ScoreText({required String text})` с готовой строкой из ARB | Разделитель (одна строка ARB на оба места вместо `matchScore` и `clubBattleScore`), стиль, горизонтальный отступ | 2 сейчас (`match_header`, `club_meeting_card`), 3-й на подходе — `club_meeting_row` печатает тот же счёт своим `Text` |
| 2.2 | `_Side` карточки встречи + `_Club` шапки матча | `ClubColumn({required Team club, double size, VoidCallback? onTap, Widget? footer})` | Размер логотипа, нажатие (в шапке матча — переход в §2.3, в битве — сейчас никуда), подпись под названием (число болельщиков), стиль названия (свой клуб жирнее) | 2 сейчас; холст шеринга (`share/widgets/`) — очевидный третий, если битву дадут расшарить |
| 2.3 | `_Stat` таблицы битвы | `StatCell({required String value, double width, TextStyle? style, TextAlign align})` | Ширина, выравнивание (`center` в таблице сезона, `end` в лиговой и в битве), акцент на последней колонке | 3: `standings_table._StatCell`, `league_standings_table` (две инлайновые `SizedBox`+`Text`), `club_battle_table._Stat` |
| 2.4 | `_NoClubNote` | `NoticeCard.titled({required String title, required String body, Widget? action, bool isAlert})` | Заголовок, текст, действие; остальное уже внутри `NoticeCard` | 3: `_NoClubNote`, `_MiniLeagueInvitation`, `_SystemOffNotice` (без действия) |
| 2.5 | `AppSizes.clubLogoTable = 24.0` | токен в `core/theme/app_spacing.dart` | — | 2: `standings_table`, `club_battle_table` |

Порядок в таблице — по «выигрыш × низкий риск». 2.5 и 2.4 дешевле всего; 2.1 и 2.2 требуют сначала
договориться про разделитель счёта и про нажимаемость клуба, то есть тянут за собой ARB и навигацию.
2.3 трогает три файла из трёх разных фич и в рамках этапа 3 уместнее отложить до `task-wrapup`.

## 3. Осознанно локальное

- `ClubMeetingCard`, `ClubMeetingRow`, `ClubBattleTable` целиком — доменные: читают `BattleMeeting`,
  `BattleStanding`, `ClubBattleRow`, знают про порог и про «свой клуб». В ядро идут только куски,
  перечисленные в §2.
- `ClubBattleTable` НЕ должна становиться `StandingsTable` или `LeagueStandingsTable`. Аргумент
  автора в доке виджета проверен и принят: у первой две колонки с раздельной прокруткой вбок и зоны
  еврокубков, у второй строка — команда человека без логотипа. Обобщать три таблицы в одну — дороже,
  чем держать три.
- `_Note`/`_NoClubNote` в экране, а не в фиче: они про битву и её тексты. В ядро едет только
  поверхность (§2.4).

## 4. Хардкод размеров — отдельный вердикт

| Литерал | Где | Вердикт |
|---|---|---|
| `_placeWidth = 28.0` | `club_battle_table.dart:9` | **Оправдан, оставить локально.** Прецедент прямой: `standings_table` держит `_rowHeight`, `_headerHeight`, `_teamColumnWidth`, `_statColumnWidth`, `_formColumnWidth`, `_zoneStripeWidth`; `league_standings_table` — `_placeWidth = 40.0`, `_pointsWidth = 56.0`. Ширина колонки подбирается под содержимое конкретной таблицы, call-site один, и в `AppSizes` («размеры, общие для нескольких экранов») ей не место — регистр колонок превратил бы токены в свалку |
| `_statWidth = 32.0` | `club_battle_table.dart:10` | **Оправдан, оставить локально.** Та же логика; соседняя таблица держит свой `_statColumnWidth = 36.0`, и совпадать они не обязаны — там восемь колонок с прокруткой, тут пять без неё |
| `_scoreWidth = 72.0` | `club_meeting_row.dart:11` | **Оправдан, оставить локально.** Константа с доком («худший случай: трёхзначные средние с обеих сторон и разделитель»), call-site один |
| `size: 24` | `club_battle_table.dart:137` | **Не оправдан → `AppSizes.clubLogoTable`.** Это не ширина колонки, а размер общего знака: инлайновый литерал внутри виджета (прямой запрет CLAUDE.md), второй call-site того же числа с тем же смыслом, и регистр размеров логотипа `AppSizes` уже ведёт (`clubLogoRow = 32`). Находка №1 §1 |

Побочно видно из той же таблицы: на одном экране битвы логотип клуба показан в трёх размерах —
40 (умолчание `ClubLogo` в карточке встречи), `AppSizes.clubLogoRow` = 32 (строка встречи) и 24
(таблица серии). Первые два это ритм «крупно — компактно» и вопросов не вызывают; третий и есть
пункт выше. Заодно стоит решить, почему карточка встречи, объявленная «раскладкой шапки матча»,
берёт 40, а шапка матча — 48 (`AppSpacing.xxl + AppSpacing.lg`).

Цветового хардкода в новых файлах нет: `AppColors.win/draw/error` берутся в `ResultBadge`, всё
остальное — роли `colorScheme`. Отступы — только `AppSpacing.*`. Типографика — только `textTheme`.

## 5. Категории без дублей

Проверено и чисто: модалки/шиты (этап их не добавляет), пустые состояния (`StatusView`), ошибки
загрузки (`LoadFailureView`), лента туров (`RoundStrip`), заголовки секций (`SectionTitle`),
индикаторы загрузки, `pull-to-refresh`, стрелка изменения места (`PlaceChange` — в таблице битвы её
осознанно нет: сервер не отдаёт изменение места), бейджи-шкалы (`ScaleBadge` через `ResultBadge`),
монограмма клуба (`ClubMonogram` через `ClubLogo`).
