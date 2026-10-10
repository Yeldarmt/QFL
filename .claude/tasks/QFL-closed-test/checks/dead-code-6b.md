# dead-code — этап 6b

База: HEAD `5b28f56` + незакоммиченный диф этапа. `unused_code` в конфиге нет — грепом + `flutter analyze` (unused/dead — 0).

Итог: 0 удалить / 1 под вопросом.

## Под вопросом
- `mobile/lib/features/fantasy/home_screen.dart:31` — комментарий ссылается на `roundToShow`, дом теперь на `lastPlayedRound`; то же в `mobile/test/features/fantasy/home_screen_test.dart:137`. Сам `roundToShow` жив: `points_screen.dart:103,125`, `club_battle_screen.dart:85`, `round_choice.dart:19`.

## Осиротевшего нет
- `MatchLineup` — 0 ссылок, всё на `MatchLineups`; `FactRow` жив (player/team screen), импорт из `match_lineups` убран.
- ARB: ключи не удалялись, 4 новых используются; прогон по всем ключам `app_ru.arb` — неиспользуемых нет.
- `ClubFilterChip`, `SortFilterChip`, `ClubFilterRow`, `chooseFilterClub`, `chooseClub`/`ClubChoice`, `ChoiceOption.leading`/`footer` — живы.
- `ZoneLegend` (`standings_screen:168`, footer), `TeamList`, `ScrollableStatus`, `DataAgeBanner`, `AppSizes.clubLogoRow` — живы.
- Импорты 6 изменённых файлов используются; недостижимых веток нет. Бэкенд-диф сирот не оставляет.
