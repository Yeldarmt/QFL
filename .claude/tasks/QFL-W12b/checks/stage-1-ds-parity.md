# DS Parity — QFL-W12b, этап 1 (Fixture Difficulty Rating)

Проект без внешнего UI-кита (`ui_lib: Flutter Material + собственные виджеты`,
`pipeline.config.md`). Проверка — дубли и кандидаты на промоушен внутри
`mobile/lib/core/widgets/` и уже написанных фич (reuse_baseline — восемь
недель кода).

Диф: `mobile/lib/features/fantasy/fixture_difficulty_screen.dart`,
`mobile/lib/features/fantasy/data/fixture_grid.dart`.

## 1. Парити по дифу

| # | Наше | Аналог | Что теряем | Миграция | Уверенность |
|---|------|--------|------------|----------|-------------|
| 1 | `_Legend` (`fixture_difficulty_screen.dart:168-210`) — `Wrap` из `ScaleBadge` + подпись, собранный из `/config/`-шкалы | `ZoneLegend` (`features/standings/widgets/zone_legend.dart`) — `Wrap` из цветного квадрата + подпись, собранный из `/config/`-зон | Ничего функционально (обе версии рабочие и с одинаковой моделью «конфиг → Wrap → Row(маркер, подпись)»), но с этим PR структура легенды продублирована 2-й раз с косметическими отличиями (`spacing: lg` vs `md`, `Padding.all(lg)` vs `.fromLTRB(lg,lg,lg,0)`) | нужны пропсы — маркер разный по сути (плашка с цифрой у ScaleBadge vs голый цветной квадрат у зон), но раскладка (Padding+Wrap+Row+SizedBox+Text) переносится в общий виджет `core/widgets` с параметром `marker: Widget Function(T item)` и `label: String Function(T item)` | средняя |

Это не «локальная обёртка над китовым компонентом» (такого дубля нет — `_Legend`
и так использует `ScaleBadge` как есть), а именно повтор layout-паттерна между
двумя фичами. Два call-site — аргумент средний, не сильный; фиксировать не
блокирующим замечанием.

## 2. Парити по дереву (категории)

- **Бейджи/статусы (`ScaleBadge`, `OpponentLabel`, `ClubLogo`, `PlaceChange`)** —
  использованы как есть, без копий. `_Legend` берёт `ScaleBadge` напрямую,
  `_ClubRow` — `ClubLogo` с тем же `AppSizes.clubLogoTable`, что и
  `standings_table.dart`/`club_battle_table.dart`; строки таблицы используют
  `OpponentLabel` (уже общий виджет фичи fantasy, недели 11) вместо копии его
  логики (`Semantics`+`ExcludeSemantics`+плашка). Дублей нет.
- **Лоадеры/ошибки** — `LoadFailureView` и `AsyncData/AsyncError` switch взяты
  как в остальных экранах фичи (тот же паттерн, что `home_screen.dart`), новый
  экран не завёл свой индикатор ошибки.
- **Баннер устаревших данных** — `DataAgeBanner` переиспользован один в один
  (сравнил с вызовом в `home_screen.dart`), включая условие `isStale`.
- **Заголовок секции** — `SectionTitle` для «Как читать сетку» — тот же
  конструктор, что в `squad_field.dart`/экране очков. Дублей нет.
- **Таблицы/строки-шапки** — `_HeaderRow`/`_RoundHeader`/`_ClubRow` в новом
  экране — локальные приватные виджеты, СТРУКТУРНО похожие на
  `_HeaderCell`/`_TeamColumn` из `standings_table.dart` и `_Header`/`_Row` из
  `club_battle_table.dart`. Это осознанный паттерн проекта, а не недосмотр:
  `club_battle_table.dart` прямо документирует решение НЕ обобщать с
  `StandingsTable`/`LeagueStandingsTable` — разная ширина колонок, разное
  содержимое ячеек, разная прокрутка (вбок vs без). Сетка FDR — третий такой
  случай (полосы туров вместо сплошных колонок), решение по аналогии
  оправданно, извлекать общий `Table`-виджет не нужно.
- **Пагинация/навигация полосами (`_BandNav`)** — grep по `canGoBack`,
  `onBack`/`onForward`, `chevron_left/right`, `OutlinedButton.icon` не нашёл
  аналогичного «полоса вперёд/назад» в приложении (только сюда). Один call
  site — осознанно локальный виджет, промоушен рано.
- **Лента выбора (`ChipStrip`/`RoundStrip`)** — новый экран НЕ пытается
  переизобрести ленту туров (`RoundStrip`) для навигации по полосам — решение
  верное: у сетки другая механика (полоса из N туров, а не один выбранный тур),
  так что `RoundStrip`/`ChipStrip` тут не подошли бы без потери смысла
  (пришлось бы городить multi-select ленту ради вида, который и так есть).

## 3. Кандидаты в кит

| Наше | Предлагаемая сигнатура | Что распараметризовать | Call-sites сейчас |
|---|---|---|---|
| `_Legend` (`fixture_difficulty_screen.dart`) + `ZoneLegend` (`features/standings/widgets/zone_legend.dart`) | `ConfigLegend<T>({required List<T> items, required Widget Function(T) marker, required String Function(T) label})` в `core/widgets/config_legend.dart` | маркер (badge с цифрой vs цветной квадрат), подпись, spacing/padding — вынести как явные (или с разумными дефолтами `lg`/`sm`, раз оба места их и используют) | 2 (`ZoneLegend`, `_Legend`) |

Больше кандидатов не нашлось: `_BandNav`, `_HeaderRow`, `_RoundHeader`,
`_ClubRow` — по одному call-site и с доменными полями (`FantasyRoundShort`,
`Team`, `Opponent`) внутри сигнатур, то есть не «виджет без доменных импортов»
по критерию §3 методологии — оставлять локальными.

## 4. Мелкое замечание вне ds-parity, но по месту

`_RoundHeader` (`fixture_difficulty_screen.dart:288-314`) форматирует дату
тура вручную: `DateFormat.MMMd(l10n.localeName).format(leagueTime.toLeagueZone(...))`.
Часовой пояс берётся правильно (через `leagueTime.toLeagueZone`, не напрямую
`DateTime`), но сам `core/time/league_time.dart` уже централизует именно
локаль-корректное форматирование — `formatTime` (Hm) и `formatDayAndTime`
(MMMd+Hm) — ради того, чтобы «час матча не разъезжался по экранам». Дата без
времени сюда не попала: третий метод `formatDate(instant, locale)` в
`LeagueTime` был бы drop-in и держал бы весь формат в одном файле вместо
частичного дублирования его логики в виджете. Не блокирует, но стоит поправить
в этом же PR, раз файл и так открыт по теме времени.

## 5. Осознанно локальное (не дубль)

- `_BandNav` — пагинация полос тура, единственный потребитель.
- `_HeaderRow`/`_RoundHeader`/`_ClubRow` — таблица FDR, третий вариант
  спрайплайновой таблицы после `StandingsTable` и `ClubBattleTable`, с уже
  задокументированным в кодовой базе решением не обобщать такие таблицы.
- `fixtureGridBands`/`fixtureGridBandSize` (`data/fixture_grid.dart`) —
  чистая функция разбиения списка на полосы, доменно специфична (сортировка
  по `round.round`), к core не относится.

## Итог

Один некритичный кандидат на промоушен (`ConfigLegend`, средняя уверенность,
2 call-sites) и одно мелкое несоответствие конвенции форматирования дат/времени
лиги (`LeagueTime.formatDate`). Дублей класса «hand-rolled вместо готового
виджета из `core/widgets`» не найдено — новый экран, наоборот, подчёркнуто
переиспользует `ScaleBadge`, `ClubLogo`, `OpponentLabel`, `SectionTitle`,
`DataAgeBanner`, `LoadFailureView` как есть.
