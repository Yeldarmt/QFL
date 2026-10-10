# i18n-sweep — этап 6b, догоняющие правки

База: HEAD `ca26b93` + `player_short_name.dart`, `fixture_cell.dart`. Механизм — Flutter ARB (kk — шаблон).

| # | Находка | file:line | Класс | Решение |
|---|---|---|---|---|
| 1 | `playerShortName` берёт `lastName`/`firstName` (форма источника), а не локализованное `name` | `player_short_name.dart:11-17` | формат без локали (мягкая) | принято: тот же приём, что на поле (`squad_field.dart:1028`), `squad_rows.dart:181`, `round_share_card.dart:100` |
| 2 | инициал без `toUpperCase()` | `player_short_name.dart:17` | формат | починить |

Проверено: 3 новых ключа + изменённый `fixtureDifficultyExplainedBody` во всех трёх ARB; Semantics ячейки — через ARB-плейсхолдеры (запятая-разделитель в коде — пауза озвучки, не находка); kk-тексты естественны; en «colour» — сверить орфографию со словарём; ручной плюрализации нет; даты — с локалью.
