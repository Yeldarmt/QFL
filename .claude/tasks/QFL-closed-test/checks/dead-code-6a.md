# dead-code, этап 6a (QFL-closed-test)

Итог: 0 удалить / 0 под вопросом. Осиротевшего диф не оставил.

Тул unused_code в конфиге не объявлен; работа грепом + `flutter analyze` (lib/features/fantasy, matches, core/cache, test/features/fantasy, matches): No issues found (неиспользуемые импорты/элементы/поля были бы пойманы).

| Проверено | Где | Вывод | Как |
|---|---|---|---|
| `_Breakdown` | points_screen.dart | удалён целиком, ссылок нет | grep по mobile/lib, test |
| импорты player_points_tile / round_total_card / section_title / app_spacing | points_screen.dart | убраны в диффе; оставшиеся импорты (StatusView, ScrollableStatus, round_breakdown, round_choice) используются | чтение файла |
| PlayerPointsTile, RoundTotalCard, SectionTitle | widgets/, core/widgets | живы: round_points_body.dart + прочие экраны, тест points_screen_test | grep |
| roundToShow | round_choice.dart | жив: points_screen, club_battle, home_screen, round_choice_test | grep |
| lastPlayedRound | round_choice.dart | жив: fantasy_screen (2 места) + roundToShow | grep |
| ARB fantasyNoRoundTitle/Body | arb | нужны: fantasy_screen `_NoOpenRound`, points_screen, home, club_battle, transfers | grep |
| ARB pointsNoSquadTitle/NotCountedYet/Starters/Bench | arb | живы в round_points_body.dart (+ home_screen, squad_field) | grep |
| ARB fantasySlotPointsSemantics, AppSizes.squadSlotPointsIcon | arb, app_spacing | новые, используются в squad_field.dart | grep |
| CacheFirstLoad.refresh / _refresh / _onRefreshFailed / _scheduleRetry / _adopt / _fetchOrNull / _retriesLeft / _retry | cache_first_load.dart | все вызываются; публичный refresh держат свайп, опрос, fantasy_screen._refresh | grep, трассировка |
| NetworkPatience, patienceFor, matchNetworkPatience | cache_first_load, matches_providers | живы (+ тест) | grep |
| MatchController.refresh в match_screen | match_screen.dart | вызов заменён на reopen; refresh остаётся публичным (reopen для завершённых, свайп, опрос) | grep |
| Недостижимый код в изменённых функциях | cache_first_load, round_choice | не найден: `rounds.first` fallback только в roundToShow, lastPlayedRound чистый | чтение |
| Тестовые хелперы (_showList, _open, openMyTeamWith, reopenCold, openMatch) | test/ | все вызываются | grep по диффу |

## Осознанно оставлено
- `MatchController.refresh()` (унаследованный из mixin) — не мёртв, см. выше.
- Комментарии в club_battle_screen/home_screen, ссылающиеся на roundToShow — актуальны.

Пре-существующий долг не искался (вне области).
