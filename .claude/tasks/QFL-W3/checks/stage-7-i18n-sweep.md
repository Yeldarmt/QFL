# i18n-sweep — QFL-W3, этап 7 «Экран Матч»

База сравнения: рабочее дерево vs `0786a44`.
Механизм: Flutter ARB (`mobile/lib/l10n/arb/{kk,ru,en}.arb`), шаблон — kk, `nullable-getter: false` (недостающий ключ = ошибка сборки), взято из `pipeline.config.md` → `i18n`.

Область: диф этапа — `mobile/lib/features/matches/{match_screen.dart,matches_providers.dart,widgets/match_{header,facts,summary,timeline,lineups}.dart,data/*}`, `mobile/lib/core/widgets/external_link_button.dart`, `mobile/lib/core/football/positions.dart`, `mobile/lib/core/router/*`, `mobile/lib/core/theme/app_colors.dart`, плюс словари `app_{kk,ru,en}.arb` и `test/core/l10n/arb_completeness_test.dart`.

## Результат: находок нет

Прошёлся построчно по всем новым/изменённым виджетам экрана матча и по трём словарям. Хардкода пользовательской копии, склеек текста, ручной плюрализации и форматирования без локали не нашёл. Ниже — что именно проверял и почему не флагую.

### Проверено целенаправленно (по указанию в задаче)

1. **Порядок плейсхолдеров `matchScore` / `matchPenaltyShootout`.** В шаблоне kk оба ключа несут явный блок `"placeholders": {"home": {...}, "away": {...}}` — порядок `home, away` совпадает с текстом сообщения `{home}:{away}`. Прогнал `flutter gen-l10n`: сгенерированные сигнатуры `String matchScore(int home, int away)` и `String matchPenaltyShootout(int home, int away)` — порядок аргументов корректный, без плейсхолдеров gen-l10n отсортировал бы их по алфавиту (`away, home`) и перевернул счёт, но блок присутствует. Вызовы на местах: `l10n.matchScore(home, away)` в `match_header.dart:154`, `l10n.matchPenaltyShootout(penalties.$1, penalties.$2)` в `match_header.dart:48` (кортеж `_penaltyScore` собран как `(home, away)`, `match_header.dart:94`) — порядок аргументов на вызове соответствует объявлению. Регрессия, на которой уже ловили перевёрнутый счёт, здесь не воспроизводится.
2. **Посещаемость через `NumberFormat.decimalPattern`.** `match_facts.dart:50-51`: `NumberFormat.decimalPattern(l10n.localeName).format(attendance)` — локаль передаётся явно, разрядность (пробел в ru/kk, запятая в en) не хардкодится.
3. **Время матча через `LeagueTime` с локалью.** `match_header.dart:63`: `leagueTime.formatDayAndTime(kickoffAt, l10n.localeName)`. Сам `LeagueTime.formatDayAndTime` (`core/time/league_time.dart:64-65`, не менялся этим этапом) собран на `DateFormat.MMMd(locale).add_Hm()` — тоже с явной локалью, без склейки порядка частей в коде.
4. **Склейки пользовательского текста.** Разделитель счёта (`:`) и разделитель дня/времени — часть строки локали (`matchScore`, `formatDayAndTime`), не собираются в коде из кусков. В коде и в комментариях разработчик явно отметил это решение (`match_header.dart:150-151`, `match_screen.dart:44-45`, `match_view` — время/минута/статус нарочно разложены по отдельным `Text` в `Wrap`, а не в одну склеенную строку, `match_screen` не относится, см. `match_header.dart:53-55`).

### Прочее по чек-листу skill

- **Хардкод копии** — не найден. Прогнал `git diff 0786a44 -- mobile/lib/features/matches ... | grep "Text('...')"` — совпадений нет; весь текст идёт через `l10n.*`.
- **Динамические ключи** — не найдены. `core/l10n/enum_labels.dart` (не менялся этим этапом, но новые enum-подписи экрана матча — `eventGoal`, `matchStatus*`, `positionGoalkeeper` и т.д. — используются через него) собирает подписи явным `switch`, с комментарием в коде о том, почему ключ не собирается из значения (`'matchStatus_${status.name}'` не проверяется компилятором/gen-l10n). Новый код (`match_timeline.dart`, `match_lineups.dart`) вызывает `.label(l10n)` тем же способом.
- **Плюрализация руками** — не встретилась; в добавленных 27 ключах нет счётчиков, требующих плюральных форм (голы/карточки/замены показаны как «число + подпись», без склонения по числу).
- **Неполные локали** — не найдены. Прогнал `flutter test test/core/l10n/arb_completeness_test.dart` — все 4 проверки (файл на каждый язык, состав ключей идентичен шаблону kk, описание есть у каждого ключа, ru/en не скопированы с kk) прошли зелёным. Отдельно свёл вручную таблицу kk/ru/en по всем 27 новым ключам (`matchScore` … `statSubstitutions`) — переводы присутствуют и различаются осмысленно.
- **Формат без локали** — кроме проверенных выше `NumberFormat`/`DateFormat`, в `match_summary.dart` и `match_lineups.dart` встречается сырая интерполяция `'$home'`/`'$away'`/`'${entry.slot.jerseyNumber}'` для счётчиков сводки и номера на футболке. Не флагую: это однозначные небольшие целые (0–2 события, номер 1–99), группировка разрядов для них не нужна, значение не форматируется как денежная/датовая величина — в отличие от посещаемости, которая уже идёт через `NumberFormat`.

## Осознанно не переводится

- `matchScore` — kk/ru/en идентичны (`{home}:{away}`): счёт это две цифры и разделитель, переводить нечего; ключ живёт в ARB только чтобы разделитель не оказался склейкой в коде. Зафиксировано разработчиком в самом ARB (`description`) и в allowlist `arb_completeness_test.dart:97-100`.
- `matchTitle` («Матч»/«Матч»/«Match»), `matchFactStadium` («Стадион»/«Стадион»/«Stadium»), `lineupFormation` («Схема»/«Схема»/«Formation»), `lineupCaptain` («Капитан»/«Капитан»/«Captain») — совпадение kk/ru: русские заимствования, уже используемые в казахском в этом проекте (та же категория, что и ранее принятые `teamTitle`, `eventGoal` и т.п.). Явно внесены в allowlist `arb_completeness_test.dart:125-128` с комментарием на слово-первоисточник — не остаток копипасты.
- Название стадиона (`match.stadium.name`) и имена судьи/тренера/игроков — данные с бэкенда, а не UI-копия; в `match_facts.dart` и `match_lineups.dart` есть явные комментарии о том, что `name_kk` у стадионов пуст и строка приходит на языке источника (решение этапа, не находка sweep).
- Схема команды (`lineup.formation`, например «4-2-3-1») — код с бэкенда, показывается как есть, переводу не подлежит.

## Сводка по языкам

- kk (шаблон): +27 ключей (полный набор экрана матча) + 3 уточнённых `@description` у существующих `statGoals`/`statYellowCards`/`statRedCards`.
- ru: +27 ключей, состав идентичен шаблону, расхождений нет.
- en: +27 ключей, состав идентичен шаблону, расхождений нет.
- Недостающих или лишних ключей ни в одном языке не найдено (`arb_completeness_test.dart` зелёный).

## Что смотрел

- Полный диф `git diff 0786a44 -- mobile/` (29 файлов, все виджеты и данные экрана матча).
- Все 27 новых ключей построчно в трёх ARB-файлах (ручное сравнение kk/ru/en скриптом).
- `mobile/test/core/l10n/arb_completeness_test.dart` — прогнал тест, зелёный.
- `flutter gen-l10n` — сверил порядок аргументов сгенерированных методов `matchScore`/`matchPenaltyShootout`.
- `flutter analyze lib/features/matches lib/core/widgets/external_link_button.dart` — чисто.
- `core/l10n/enum_labels.dart`, `core/time/league_time.dart` — переиспользуемые механизмы, на которые опирается новый код (не менялись этим этапом, но проверил, что вызовы из нового кода используют их корректно).
