# pro-review — этап 6b, догоняющие правки (stage, база `ca26b93`)

Вердикт: Approve with comments. 🔴0 / 🟠0 / 🟡3 / ⚪3, отброшено при перепроверке 4.

| Sev | Где | Находка | Исход |
|---|---|---|---|
| 🟡 | `player_short_name.dart:11` | фамилия/имя — форма источника, не локализованное `name` | принято осознанно (как поле состава), записано в докстринг |
| 🟡 | `hex_color.dart:43` | `readableOnFill` рядом с пороговым `readableOn`; у `readableOn` на средних заливках (`#F03E3E`) белый 4,4:1 — в `ScaleBadge`, `club_monogram`, `team_emblem`, `squad_field` | не чинилось в 6b: смена `readableOn` меняет цвет текста в 5 местах — отдельным решением |
| 🟡 | `fixture_difficulty_screen.dart:52-80` | лист ⓘ без прокрутки, kk ×2 на 360 dp — overflow | починено: `isScrollControlled` + `SingleChildScrollView`, тест ×2 |
| ⚪ | `app_spacing.dart:196`, тест :176 | «пять колонок по ~48» — устарело (полоса 3 тура, ~80) | починено |
| ⚪ | `hex_color.dart:32-34` | шум форматирования `readableOn` | откатано |
| ⚪ | `fixture_difficulty_screen.dart:52` | лист локально в экране | оставлено (короткий, одноразовый) |

Отброшено: дубль `FixtureCell`↔`OpponentLabel`/`ScaleBadge` (общие `Opponent.label`/`semanticsLabel`); текст `fixtureDifficultyExplainedBody` верен (`standings/difficulty.py`); `fixtureClubColumn` + `Expanded`; шапка гостей `isEnd`.
AC-6b.4 PASS (`match_lineups.dart:74,121,267-276`); AC-6b.8 PASS (`fixture_cell.dart:58-95`, `fixture_difficulty_screen.dart:40,225-229,318-406`).
