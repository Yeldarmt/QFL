# i18n sweep — QFL-W3, этап 4 «Экран „Матчи“ и офлайн-срез»

База сравнения: рабочее дерево vs `232b40b` (`git diff HEAD -- mobile` + неотслеживаемые
`mobile/lib/core/cache/`, `mobile/lib/core/time/`, `mobile/lib/core/widgets/status_view.dart`,
`mobile/lib/features/matches/**`, соответствующие тесты).

Механизм — из `.claude/pipeline.config.md` (поле `i18n`): ARB в
`mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, шаблон kk, класс `AppL10n` генерируется
`flutter gen-l10n`. Языки проекта: kk (default) / ru / en.

## Результат

Находок нет. Ниже — что именно проверено и почему не флагуется.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | нет находок | — | — | — |

## Что смотрел

**Хардкод копии.** Все `Text(...)` в изменённых/новых виджетах экрана матчей
(`matches_screen.dart`, `widgets/match_card.dart`, `widgets/round_strip.dart`,
`widgets/data_age_banner.dart`, `core/widgets/status_view.dart`) читают текст из `AppL10n.of(context)`
или получают его пропом сверху уже локализованным (`StatusView.title/body` — строки приходят
от вызывающей стороны, сам виджет копии не содержит). Единственный не-ARB литерал в этих файлах —
`Text('$score', ...)` в `match_card.dart:74`: это интерполяция целого счёта (0–99), не пользовательская
копия, цифры одинаковы во всех трёх локалях проекта — не флагую.
`core/cache/*`, `core/time/*`, `features/matches/data/*` пользовательских строк не содержат вовсе
(ключи кеша вида `'rounds|lang=$_language'`, идентификаторы Drift-таблиц, `StateError(...)` —
внутренние/dev-сообщения, на экран не попадают).

**Полнота локалей (13 новых ключей этапа).** Сверил построчно все три ARB-файла:
`roundLabel, matchMinute, matchTimeTbd, dataAsOf, offlineTitle, offlineBody, loadErrorTitle,
loadErrorBody, retry, calendarEmptyTitle, calendarEmptyBody, scheduleTbdTitle, scheduleTbdBody` —
присутствуют во всех трёх (`app_kk.arb`, `app_ru.arb`, `app_en.arb`). В kk-файле (шаблон) diff
на 64 строки против 18 в ru/en — разница исключительно в `@key`-метаданных (description/placeholders),
самих ключей копии там ровно 13, как и в остальных. Обратного случая (ключ есть везде, но нигде
не используется) не нашёл — все 13 ключей задействованы в коде этапа.

`matchMinute` сознательно одинаков во всех трёх ARB (`{minute}′`) и явно исключён из
ru-специфичной проверки перевода в `mobile/test/core/l10n/arb_completeness_test.dart:85-87`
с комментарием «обозначение международное, переводить нечего» — это подтверждённое решение
проекта, не пропуск.

**Динамические ключи.** Подписи статусов матча берутся из `core/l10n/enum_labels.dart`
(`MatchStatusLabel.label`) — явный `switch` по `StatusEnum`, без склейки `'matchStatus_' + code`.
Файл в этом этапе не менялся, но используется новым `match_card.dart:128` (`status.label(l10n)`) —
проверил, что вызов идёт через тот же безопасный механизм, а не напрямую по коду с бэкенда.
Других мест построения ключа из переменной в дифе нет.

**Форматирование без локали (время лиги).** `core/time/league_time.dart` — `formatTime` и
`formatDayAndTime` принимают `locale` явным аргументом и вызывают `DateFormat.Hm(locale)` /
`DateFormat.MMMd(locale).add_Hm()`; часовой пояс лиги резолвится отдельно
(`toLeagueZone`) от локали форматирования вывода — два независимых параметра, не перепутаны.
Оба вызывающих места передают локаль явно:
- `mobile/lib/features/matches/widgets/data_age_banner.dart:45` — `leagueTime.formatTime(fetchedAt, l10n.localeName)`
- `mobile/lib/features/matches/widgets/match_card.dart:104` — `leagueTime.formatDayAndTime(kickoffAt, l10n.localeName)`

Других вызовов `Intl`/`DateFormat`/`toLocaleString` в дифе нет. Тег локали внутри `DateFormat(...)` —
параметр форматирования, не копия — не флагую (правило скилла).

**Склейка перевода из кусков.** Разделитель «·» в подвале карточки матча
(`match_card.dart`, `_FooterPart`) сделан иконкой `Icons.circle`, а не символом в строке —
подтверждено чтением кода и комментарием на месте (`match_card.dart:140-144`). Других мест
подряд идущих `_FooterPart` (время / TBD-плашка / минута / статус) — все куски приходят из
отдельных ARB-ключей (`matchTimeTbd`, `matchMinute`, `status.label(l10n)`), между собой не
конкатенируются в одну строку, разделены Row/Widget-иерархией, а не `+`. Аналогичных склеек
строк через `+`/интерполяцию нескольких `l10n.*` в одну `Text` в остальных изменённых файлах
(`matches_screen.dart`, `round_strip.dart`, `data_age_banner.dart`) не нашёл.

**Плюрализация руками.** Ручных конструкций вида `n == 1 ? ... : ...` в дифе нет; `roundLabel`
и `matchMinute` — простая интерполяция числа в ARB-строку (порядок слова/число разный по языку
уже заложен в шаблонах: kk `{round}-тур`, ru `{round} тур`, en `Round {round}`), не пересчёт
формы слова по числу — плюрализации тут по смыслу и не требуется (номер тура/минута, не счётное
существительное).

## Сводка по языкам

- kk (шаблон): +13 ключей — все на месте, с полными `@`-метаданными (description/placeholders).
- ru: +13 ключей — все на месте.
- en: +13 ключей — все на месте.
- Расхождений/пропусков между языками нет. Единственное отличие — `matchMinute` намеренно
  идентичен во всех трёх (см. выше), это не расхождение, а зафиксированное решение.

## Осознанно не переводится

- `matchMinute` (`{minute}′`) — международное обозначение минуты матча, одинаково в kk/ru/en;
  подтверждено исключением в `arb_completeness_test.dart`.
- Счёт матча (`'$score'` в `match_card.dart:74`) — целое число 0–99, не текст; цифры одинаковы
  во всех локалях проекта.
- Ключи кеша (`'rounds|lang=$_language'`, `'matches?round=$round|lang=$_language'` в
  `matches_repository.dart`) и `StateError` в `matches_providers.dart:155` — внутренние
  идентификаторы/dev-сообщения, на экран не попадают.
