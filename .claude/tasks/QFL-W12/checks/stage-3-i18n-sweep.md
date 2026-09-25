# i18n sweep — QFL-W12, этап 3 «Битва клубов — экран»

База сравнения: `08da19f`. Механизм: ARB (`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`), шаблон — kk, `flutter gen-l10n`, три локали kk/ru/en (`pipeline.config.md` §i18n).

## Область проверки
Новые файлы: `club_battle_screen.dart`, `widgets/club_meeting_card.dart`, `widgets/club_meeting_row.dart`, `widgets/club_battle_table.dart`, `data/club_battle.dart`, `data/club_battle_repository.dart`, `club_battle_providers.dart`, `core/widgets/result_badge.dart`, `core/football/match_result.dart`. Правки: `leagues_screen.dart`, `home_screen.dart`, `app_router.dart`, `app_routes.dart`, `form_badges.dart` (рефакторинг на общий `ResultBadge`/`MatchResult`), три ARB, `arb_completeness_test.dart`.

## Итог: находок нет (класс «хардкод», «неполная локаль», «динамический ключ», «формат без локали», «склейка», «плюрализация руками») — 0

Прошёл построчно все новые/изменённые виджеты и data-слой:
- Весь пользовательский текст экрана идёт через `AppL10n.of(context).clubBattle*` (17 новых ключей) или через уже существующие переиспользуемые ключи: `standingsColumn*` (шапка таблицы серии), `valueMissing` (прочерк вместо счёта), `formLetterWin/Draw/Loss` + `formWin/Draw/Loss` (буква/подпись `ResultBadge`, вынесенного из `form_badges.dart` без потери переводов — тот же ключ, что и раньше).
- Счёт встречи (`clubBattleScore`) и число болельщиков/порог (`clubBattleFans`, `clubBattleSkipped`) собраны ARB-интерполяцией и ARB-плюрализацией, не Dart-склейкой строк. Ни одной ручной тернарной плюрализации (`n == 1 ? ... : ...`) в коде нет.
- Числа таблицы серии (место, И/В/Н/П, очки) идут через `plainPoints(value, locale)` из `core/football/points_format.dart` (`NumberFormat.decimalPattern`) — локалезависимое форматирование используется, не `.toString()`.
- `clubBattleScore`/`matchScore` — placeholder `type: int` без `format`, т.е. без `NumberFormat` (просто `{home} : {away}`). Это НЕ новая находка: `club_meeting_card.dart`/`club_meeting_row.dart` буквально повторяют существующий приём `matchScore` (`app_kk.arb:512`, комментарий «разделитель — часть строки локали, а не склейка в коде») — те же однозначные небольшие целые (средний балл), тот же разделитель `:` внутри ARB-строки, а не в коде. Осознанное следование конвенции, не хардкод и не пропущенное форматирование.
- Динамических ключей (`l10n.get('clubBattle' + x)` и т.п.) не найдено — все обращения к `l10n.clubBattle*` статические, что подтверждено и добавленным исключением в `arb_completeness_test.dart` для `clubBattleScore` (по той же причине, что и `matchScore` — два числа и разделитель, а не отсутствие использования).
- Внутренние идентификаторы (`OutcomeEnum.home/away/draw/upcoming/skipped/$unknown`, роуты `AppRoutes.clubBattle = '/leagues/club-battle'`, имена провайдеров) не пользовательская копия — не флагую.

## Полнота локалей

17 новых ключей `clubBattle*`, все присутствуют во всех трёх ARB (kk — шаблон, ru, en), использование каждого подтверждено в коде (0 неиспользуемых, 0 отсутствующих):

`clubBattleTitle, clubBattleEntryBody, clubBattleMyMeeting, clubBattleOtherMeetings, clubBattleRoundMeetings, clubBattleTable, clubBattleScore, clubBattleFans, clubBattleSkipped, clubBattleUpcoming, clubBattleOpenMatch, clubBattleClubIdle, clubBattleEmptyTitle, clubBattleEmptyBody, clubBattleNoClubTitle, clubBattleNoClubBody, clubBattleNoClubAction`

Сводка по языкам: **kk: +17 (шаблон), ru: +17, en: +17** — расхождений нет.

## Плюрализация — проверено по требованию промпта

- `clubBattleFans` — kk: `one`/`other` дают одинаковую строку (`{count} жанкүйер`/`{count} жанкүйер`) — соответствует конвенции репозитория: после числительного в казахском существительное не ставится во множественное число. Тот же приём уже используется в `fantasyTransfersMade`, `leagueMembers`, `placeChangeUp/Down`, `transfersCostExplained` (`app_kk.arb`) — этап не изобретает новое, а следует установленному паттерну.
- `clubBattleFans` — ru: `one/few/many/other` заданы полно и грамматически корректно (1 болельщик / 2 болельщика / 5 болельщиков / 1.5 болельщика).
- `clubBattleSkipped` — тот же паттерн в обоих языках, тоже полный набор форм в ru (`one/few/many/other`, каждая — «нужно не меньше N сыгравшего/сыгравших болельщика/болельщиков», падеж выдержан: genitive singular для one, genitive plural для few/many/other).
- en — `one`/`other` (`fan`/`fans`) стандартно.

## Качество казахского (шаблонная локаль) — отдельно от технических находок

Казахский писал не носитель — по просьбе промпта разбираю формулировки отдельно, это не технический баг, а предложение на вычитку носителем:

| # | Ключ | Строка | Замечание |
|---|------|--------|-----------|
| 1 | `clubBattleSkipped` | `Кездесу өтпеді: клубқа ойнаған кемінде {threshold} жанкүйер қажет` | Неестественный порядок слов: причастие «ойнаған» (сыгравший) стоит сразу после «клубқа», оторвано от определяемого им «жанкүйер» вставкой «кемінде {threshold}». Естественнее: «Клубқа кемінде {threshold} ойнаған жанкүйер қажет» (причастие вплотную перед определяемым словом, как в ru-версии «сыгравших болельщиков»). Не блокер, но на вычитку носителем стоит вынести. |
| 2 | `clubBattleTitle`, `clubBattleTable`, `clubBattleRoundMeetings` | «Клубтар шайқасы», «Серия кестесі», «Тур кездесулері» | Изафет 2-го типа без явного генитива (не «Клубтардың шайқасы» и т.п.) — стилистически приемлемо и совпадает с духом спортивной терминологии («Азия ойындары»), но стоит свериться с уже принятым в проекте стилем подписей разделов (например, как оформлен «Лига кестесі»/аналогичные заголовки в standings), чтобы не разойтись в изафетной форме между экранами. Не флагую как ошибку — только на сверку единообразия. |

Остальные kk-строки (`clubBattleEntryBody`, `clubBattleMyMeeting`, `clubBattleOtherMeetings`, `clubBattleUpcoming`, `clubBattleOpenMatch`, `clubBattleClubIdle`, `clubBattleEmptyTitle/Body`, `clubBattleNoClubTitle/Body/Action`) грамматически корректны (падежи, изафет, причастные обороты на месте) и по духу совпадают с существующими соседними ключами фэнтези-раздела.

## Осознанно не переводится
- Ничего в этом дифе — все пользовательские строки экрана идут через ARB. Буква W/D/L на `ResultBadge` — международное обозначение, одинаковое во всех локалях (осознанно, как и раньше у `form_badges.dart`), скринридер-подпись переведена отдельным ключом.
- Идентификаторы роутов (`club-battle`), имена провайдеров/классов, `OutcomeEnum.*` — не пользовательская копия, техническая часть.

## Что смотрел
Все новые/изменённые `.dart`-файлы этапа (построчно, включая комментарии-обоснования), диф трёх ARB против `08da19f`, диф `arb_completeness_test.dart`, использование каждого из 17 новых ключей по всему `mobile/lib`, `core/football/points_format.dart` (локалезависимое форматирование чисел), прецедент `matchScore` для сверки конвенции по числовым плейсхолдерам без `NumberFormat`, существующие kk-плюрали в ARB для сверки конвенции one/other.
