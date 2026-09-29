# i18n sweep — QFL-W12b, этап 1 (сетка FDR)

Механизм: Flutter ARB, `mobile/l10n.yaml`, словари `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`
(kk — шаблон/язык по умолчанию, из `pipeline.config.md`).

Область: незакоммиченный диф рабочего дерева —
`mobile/lib/features/fantasy/fixture_difficulty_screen.dart` (новый),
`mobile/lib/features/fantasy/data/fixture_grid.dart` (новый),
`mobile/lib/features/fantasy/home_screen.dart` (изменён — новая точка входа),
`mobile/lib/core/router/app_router.dart` и `app_routes.dart` (изменены — новый маршрут),
плюс сами ARB-словари.

## Находки

Находок класса «хардкод / неполная локаль / динамический ключ / формат без локали /
склейка / плюрализация» не обнаружено.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | не найдено | — | — | — |

## Что проверено и почему принято без замечаний

- **Хардкод пользовательской копии.** Весь текст на экране идёт через
  `AppL10n.of(context).<key>` (`fixture_difficulty_screen.dart:37, 150, 155, 238, 246, 276, 306, 364`).
  `fixture_grid.dart` вообще не рендерит текст — там только чистая функция
  разбивки туров на полосы, строки «Алдыңғы»/«Келесі» в её docstring —
  комментарий на русском/казахском для разработчика, а не код (в UI кнопки
  берут текст из `l10n.fixtureGridPreviousRounds/NextRounds`, а не из
  комментария).
  Изменения в `app_router.dart`/`app_routes.dart` — только путь маршрута
  (`/fantasy/fixtures`) и импорт экрана, пользовательской копии не несут.
  Правки в `home_screen.dart` — код-комментарии (по-русски, для разработчиков)
  и замена одной ссылки списка «Тағы» (`navMatches` → `fixtureDifficultyTitle`,
  `context.go` → `context.push`) с уже существующим локализованным ключом.

- **Полнота локалей.** Все 5 новых ключей
  (`fixtureDifficultyTitle`, `fixtureGridPreviousRounds`, `fixtureGridNextRounds`,
  `fixtureDifficultyExplainedTitle`, `fixtureDifficultyExplainedBody`)
  присутствуют во всех трёх ARB одновременно (`git diff` по трём файлам
  показывает добавление во всех). kk-версии дополнительно несут `@`-описания
  (шаблон — это ожидаемо, kk словарь ведёт описания для остальных). Ни один
  ключ не остался в одном языке и не забыт в других.
  Повторно используемые в новом экране ключи (`standingsColumnClub`,
  `valueMissing`, `roundLabel`) уже существуют во всех трёх словарях — новых
  дублей под тот же смысл не заведено.

- **Динамические ключи.** Все обращения — литеральные геттеры
  (`l10n.fixtureGridPreviousRounds`, `l10n.roundLabel(round.round)` и т.д.),
  склейки вида `t('prefix.' + code)` нет.

- **Форматирование даты в заголовке колонки тура** (`_RoundHeader`,
  `fixture_difficulty_screen.dart:296-300`):
  `DateFormat.MMMd(l10n.localeName).format(leagueTime.toLeagueZone(round.deadlineAt))`.
  Разобрано специально, как просили:
  - Локаль берётся из `l10n.localeName` (язык интерфейса приложения), а не из
    локали устройства/`Intl.systemLocale` — значит формат месяца/дня следует
    за выбором языка в приложении, а не за системой. Это тот же паттерн, что
    уже используется в `mobile/lib/core/time/league_time.dart:58,65`
    (`formatTime`/`formatDayAndTime` тоже принимают `locale` явным параметром,
    а не берут дефолт).
  - `l10n` в `app.dart` сконфигурирован через `locale: Locale(language.code)`
    (`mobile/lib/app.dart:56`), где `language.code` — ровно `kk`/`ru`/`en`
    (`core/l10n/app_language.dart`), так что `localeName` приходит в `DateFormat`
    именно этими тремя кодами, без региональных суффиксов.
  - Пакет `intl: ^0.20.3` несёт файл символов `kk.json`
    (`intl-0.20.3/lib/src/data/dates/symbols/kk.json`) — казахская локаль
    поддержана для `DateFormat.MMMd`, тихого отката в английский не будет.
  - Часовой пояс — через `leagueTimeProvider`/`toLeagueZone`, тот же механизм,
    что и у остальных экранов с датами тура/дедлайна (Asia/Almaty, §CLAUDE.md);
    в новых файлах он не переизобретён.
  - Вывод: завязки на локаль/формат без учёта языка интерфейса нет.

- **Склейка перевода из кусков.** Не найдено — `l10n.roundLabel(round.round)`
  идёт через параметризованный ICU-ключ (`"{round}-тур"` / `"Round {round}"`),
  а не конкатенацией `l10n.roundPrefix + round.toString()`.

- **Плюрализация руками.** В новых файлах чисел, которые склоняются по
  количеству, нет (`level.level`, номер тура — не считаемые сущности, ICU
  plural тут не нужен).

- **Данные вместо копии (проверено отдельно, находкой не является).**
  `club.name` (`fixture_difficulty_screen.dart:342,350`) и `level.name`
  (`FixtureDifficultyLevel`, `_Legend`) — не хардкод и не пропущенный i18n:
  по документированному контракту `AppLanguage.pickName` (`core/l10n/app_language.dart:38-51`)
  большинство сущностей уже приходят локализованными сервером по
  `Accept-Language`, а не выбираются из тройки `name_kk/name_ru/name_en` на
  клиенте; провайдер, из которого берётся `level` (`fixtureDifficultyProvider`
  → `configProvider`), explicitly в числе провайдеров, которые
  перезапрашивают ответ при смене языка (комментарий там же перечисляет
  `config_provider.dart`). Это тот же паттерн, что и `team.name`/`club.name`
  по всему остальному приложению (`standings_table.dart`, `team_screen.dart`,
  `match_card.dart` и т.д.) — новый экран ему не противоречит.

## Сводка по языкам

kk: +5 ключей (шаблон, с `@`-описаниями) · ru: +5 ключей · en: +5 ключей.
Расхождений нет, все три словаря синхронны по новым ключам.

## Осознанно не переводится

- Docstring-комментарии в `fixture_grid.dart` и код-комментарии в
  `home_screen.dart`/`app_router.dart`/`app_routes.dart` — разработческая
  документация по-русски (конвенция репозитория, CLAUDE.md: «комментарии и
  документация в репозитории — по-русски»), пользователю не показывается.
- `club.name` / `level.name` — не UI-копия, а серверные данные, уже
  локализуемые по `Accept-Language` согласно установленному в проекте
  контракту (см. выше); отдельного перевода на клиенте не требуют.

## Что смотрел

- Полный текст `fixture_difficulty_screen.dart` и `fixture_grid.dart`.
- `git diff` по `home_screen.dart`, `app_router.dart`, `app_routes.dart` и
  всем трём ARB-файлам (рабочее дерево против HEAD, ветка не закоммичена).
- Три ARB-словаря на предмет присутствия/отсутствия новых и повторно
  используемых ключей.
- `app.dart` (конфигурация `MaterialApp.router`/локали),
  `core/l10n/app_language.dart`, `core/time/league_time.dart` — прецеденты
  форматирования дат и выбора локализованного имени.
- Пакет `intl` в pub-cache — наличие данных локали `kk` для `DateFormat`.
- `fixture_difficulty_providers.dart`, `fixture_difficulty_level.dart` — не
  изменены этим этапом (не в git status), затронуты только для проверки
  происхождения `level.name`.
