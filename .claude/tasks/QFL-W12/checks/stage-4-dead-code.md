# Dead code — QFL-W12, этап 4 «Фазы рейтинга»

База сравнения: `git diff 9d4a60d` (working tree, этап не закоммичен) + untracked-файлы этапа.

## Итог

**0 удалить / 0 под вопросом.** Всё, на что указывали подозрения оркестратора, подтверждено
живым — осиротевшего кода этот этап не оставил.

## Проверено по пунктам подозрений

1. **`mobile/lib/core/widgets/round_strip.dart`** (`StatefulWidget` → обёртка над `ChipStrip`).
   Прочитан весь файл после правки: `RoundStrip` — чистый `StatelessWidget`, ни `State`, ни
   `_chipKeys`, ни `initState`/`didUpdateWidget`/`_scrollToSelectedAfterFrame` не осталось —
   вся эта механика переехала в `ChipStrip` целиком, а не продублирована. Импорт
   `app_spacing.dart` убран вместе с использованием (`AppSpacing.lg/.sm` теперь только в
   `chip_strip.dart`, где и живёт разметка). Осиротевших импортов/полей нет.

2. **`mobile/test/support/fixtures.dart`**: `fantasySeries()` и `fantasyPhase()`.
   - `fantasySeries()`: grep по `mobile/test` — 8 вызовов в 7 файлах
     (`club_battle_screen_test.dart`, `home_screen_test.dart`, `player_pick_test.dart`,
     `points_screen_test.dart`, `player_panel_test.dart`, `transfers_and_chips_test.dart`,
     `share_flow_test.dart`; `leagues_test.dart` — отдельный прямой вызов). В каждом из 7
     файлов старая инлайн-карта (`'season': 2026, 'start_round': 23, 'wildcard_available': …,
     'injuries_supported': …`) в дифе идёт минусом — локальных копий не осталось, все прошли
     через общий строитель. Локальные обёртки `_series()`/`_series({...})` в этих файлах не
     дублируют карту — тонкой прослойкой зовут `fantasySeries()` и сами вызываются в файле
     (проверено grep на использование `_series(` вне определения — везде есть вызов).
   - `fantasyPhase()`: 2 вызова, оба в `leagues_test.dart`. Живой.

3. **ARB-ключи `leaguePhaseWholeSeries` / `leaguePhaseRounds`.** Grep по `mobile/lib` — оба
   используются в `mobile/lib/features/leagues/widgets/phase_switch.dart` (строки 48 и 63).
   Сгенерированные `app_l10n_*.dart` соответствуют ARB. Неиспользуемых ключей нет.

4. **`leagueTableProvider`: `int` → `LeagueTableQuery`.** Grep `leagueTableProvider(` по
   `mobile/lib`, `mobile/test`, `mobile/integration_test` — все вызовы либо через
   record-переменную (`_query`, `query`, `table`), либо (в `session_scoped_data_test.dart`)
   через явный `const table = (league: 1, phase: null);`. Голого `int`-аргумента нигде не
   осталось; `integration_test/` этот провайдер не трогает вовсе. `_Table.leagueId` в
   `league_screen.dart` заменено на `_Table.query: LeagueTableQuery` без остатка старого поля.

5. **Backend `leagues.py`: `_scored_total`, `_played_rounds`, `phases_of`, `phase_of`.**
   Grep по `backend/apps` и `backend/tests`:
   - `_scored_total` — 2 вызова внутри `standings()`/`_previous_place()`, плюс само
     определение; старое инлайн-выражение `Coalesce(Sum(...), 0)` в `standings` и в
     `_previous_place` убрано дифом (не задублировано).
   - `_played_rounds` — вызывается из `_last_scored_round` и `_previous_scored_round`; в обеих
     функциях прежний инлайн-фильтр `FantasyRound.objects.filter(...)` заменён вызовом, не
     оставлен рядом.
   - `phases_of` — вызывается из `serializers.py` (`FantasySeriesSerializer.get_phases`) и из
     нового `setup_fantasy_phases.py`.
   - `phase_of` — вызывается из `views.py` (`LeagueStandingsView._phase`).
   Новые импорты (`Exists`, `OuterRef`, `datetime`, `FantasyPhase`) все используются в файле —
   без импортов «на всякий случай».

## Дополнительно проверено (не входило в список подозрений, но затронуто этапом)

- `mobile/lib/features/leagues/league_screen.dart`: `_Table.leagueId` полностью заменён на
  `_Table.query`, старого поля не осталось; `PhaseSwitch` из нового
  `widgets/phase_switch.dart` реально вставлен в дерево виджетов (не осиротевший файл).
- `mobile/lib/api/clients/v1_client.dart`, `export.dart`, `models/fantasy_series.dart` —
  сгенерированные правки клиента согласованы с сериализатором (`phase`/`phases`), не
  трогались руками сверх генерации.
- `backend/apps/fantasy/migrations/0016_fantasyphase.py` и
  `management/commands/setup_fantasy_phases.py` — новые файлы, целиком аддитивные; сироте
  взяться неоткуда (не из чего было выродиться).

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `mobile/lib/core/widgets/round_strip.dart` продолжает существовать как отдельный тонкий
  виджет поверх `ChipStrip`, хотя логику полностью делегирует ему, — это не мёртвый код: у
  тура своя подпись (`l10n.roundLabel`), и вызывающий код (`RoundStrip(rounds: ..., selected:
  ..., onSelected: ...)`) остаётся прежним публичным интерфейсом на экранах матчей/очков —
  переписывать вызовы на `ChipStrip` напрямую не входило в этот этап.
- Локальные `_series()`-обёртки в семи тестовых файлах (`club_battle_screen_test.dart` и др.)
  выглядят как кандидат на дальнейшее объединение с `fantasySeries()`, но живые — держат
  дефолты, специфичные для сценария файла (`wildcard`, `injuries`), и это не дублирование
  данных, а параметризация; трогать не входит в мандат «мёртвый код».
