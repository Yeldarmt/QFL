# Dead-code — QFL-W12, этап 3 «Битва клубов — экран»

База сравнения: `08da19f` (диф этапа — uncommitted, `git status --short mobile/`).

## Результат

Осиротевшего кода не найдено. 0 удалить / 0 под вопросом.

## Что смотрел

1. **`form_badges.dart` — вынос `_Result`/`_Badge`.**
   `git diff 08da19f -- mobile/lib/features/standings/widgets/form_badges.dart` подтверждает: приватные
   `_Result` (enum) и `_Badge` (виджет) удалены целиком, заменены на `MatchResult` (`mobile/lib/core/football/match_result.dart`)
   и `ResultBadge` (`mobile/lib/core/widgets/result_badge.dart`). Ключи локалей `formLetterWin/Draw/Loss` и
   `formWin/formDraw/formLoss` не осиротели — они мигрировали в `ResultBadge._letter`/`_label`
   (`mobile/lib/core/widgets/result_badge.dart:40-51`), grep по всем трём ARB и по `lib/` подтверждает
   единственную точку использования каждого ключа. `arb_completeness_test.dart` не менялся для этих ключей —
   ожидаемо, набор ключей тот же.
   Как проверено: `git diff` файла, `grep -rn "formLetterWin\|formWin..." mobile/lib mobile/test` — все шесть
   ключей используются ровно из `result_badge.dart` (плюс сгенерированные `app_l10n_*.dart`, которые не трогаем).

2. **Новый публичный API `club_battle.dart` / `club_battle_providers.dart`.**
   Каждый публичный символ грепнут отдельно по `mobile/lib` и `mobile/test`:
   - `BattleMeeting.sideOf` — вызывается в продакшен-коде: `BattleRound.of` (`club_battle.dart:145`), плюс в тестах. Живое.
   - `BattleMeeting.resultFor` — вызывается в `club_meeting_card.dart:170` (`_Score`), плюс тесты. Живое.
   - `BattleStanding`, `battleStandings` — используются в `club_battle_screen.dart:232` (`_Standings`) и
     в `club_battle_table.dart` (тип полей `rows`/`standing`). Живое.
   - Поля `BattleRound` (`round`, `threshold`, `myClub`, `mine`, `others`) — все читаются в
     `club_battle_screen.dart` (`_Meetings`, `_rounds`) и в `club_battle_providers.dart` (`round` в
     `RoundClubBattleController`). Живое.
   - `ClubBattleRepository` (`fetchRound`, `fetchStandings`) — оборачивается провайдером
     `clubBattleRepositoryProvider` и вызывается из `RoundClubBattleController._load` /
     `ClubBattleStandingsController._load` в том же файле. Живое.
   - Провайдеры `club_battle_providers.dart` (`clubBattleRepositoryProvider`, `roundClubBattleProvider`,
     `clubBattleStandingsProvider`, `liveClubBattleProvider`) — все читаются/наблюдаются из
     `club_battle_screen.dart`. Живое.
   Как проверено: `grep -rn "<symbol>" mobile/lib mobile/test`, с исключением совпадений внутри
   объявляющего файла, чтобы отличить внутреннее использование от внешнего — везде нашёлся реальный
   call site вне теста (кроме `sideOf`, у которого и продакшен-, и тестовый call site).

3. **`ClubBattleRow.averageTotal`.**
   Подтверждено намеренно не показывается: комментарий в `club_battle_table.dart:23-26` явно объясняет
   решение (шестой показатель увёл бы таблицу в горизонтальный скролл на телефоне). Поле остаётся в
   сгенерированной модели (`lib/api/models/club_battle_row.dart` — источник правды контракта, не трогаем) и
   используется в тесте (`club_battle_test.dart:201`) для сборки фикстуры. Не дефект, отмечено как
   осознанное решение, а не находка.

4. **Ключи ARB `clubBattle*`.**
   Все 17 новых ключей (`clubBattleTitle` … `clubBattleNoClubAction`) грепнуты по `l10n\.<key>\b` в `mobile/lib`
   — у каждого минимум одно использование (`clubBattleScore`/`clubBattleUpcoming` — по два, в карточке своей
   встречи и в строке чужой). Ноль неиспользуемых.
   Как проверено: цикл `grep -rn "l10n\.$key\b" lib` по каждому ключу.

5. **Недостижимый код / вставленные `return`/`throw` в изменённых функциях.**
   Изменённые файлы (`form_badges.dart`, роутер, `home_screen.dart`, `leagues_screen.dart`) просмотрены дифом
   целиком — новых ранних `return`/веток, обесценивающих хвост функции, нет. `leagues_screen.dart` diff
   содержит только переформатирование отступов и добавление `_ClubBattleCard()` в список детей `ListView`.

6. **Ассеты / barrel-файлы.** Задача не добавляла ассетов; в mobile нет единого barrel-экспорта для
   `features/fantasy` — импорты идут точечно по файлам, что и подтвердили grep'ы выше.

## Дополнительно

- `flutter analyze` — 0 замечаний (очищает неиспользуемые импорты и приватные unused_element, но не публичный
  API — публичные символы проверены вручную грепом, см. выше).
- `flutter test test/features/fantasy/club_battle_test.dart test/features/fantasy/club_battle_screen_test.dart test/features/standings` — 40/40 passed.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `ClubBattleRow.averageTotal` — поле контракта есть, на экране намеренно не показывается (см. п.3),
  используется тестом как часть фикстуры. Не мёртвый код, а нереализованная (по дизайну) UI-проекция поля.
