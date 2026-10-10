# dead-code — этап 6b, догоняющие правки

База: HEAD `ca26b93` + неотслеживаемые `player_short_name.dart`, `fixture_cell.dart`. `unused_code` в конфиге нет — грепом по lib/test/integration_test + `flutter analyze` (чисто).

Итог: 0 удалить / 0 под вопросом.

- `OpponentLabel` (в т.ч. `isTight`, `style`) — живой: `squad_field.dart:1083-1087`, `squad_rows.dart:213`, `player_facts.dart:281-283`.
- `ScaleBadge` — живой: `result_badge.dart:26`, `opponent_label.dart:97`; импорт из `fixture_difficulty_screen.dart` убран.
- `_roundColumnWidth` — удалена вместе с использованием; импорта `SectionTitle` в экране нет.
- `readableOn` — 5 call-site'ов; `readableOnFill` — только `fixture_cell.dart:65` и тест (другое правило: контраст WCAG вместо порога яркости).
- ARB `fixtureDifficultyExplainedTitle/ExplainedBody/Easy/Hard/ExplainTooltip`, `fantasyOpponentDifficulty`, `valueMissing` — используются во всех трёх локалях.
- `AppSizes.fixtureClubColumn`, `AppSizes.legendSegment` — используются.
