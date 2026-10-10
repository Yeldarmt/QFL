# pro-review — этап 6b, раунд 3 (stage, база `bce434d`)

Вердикт: Approve with comments. 🔴0 / 🟠0 / 🟡2 / ⚪3, отброшено 4 (утечка `TextPainter` — `dispose` есть; пересчёт на скролле — `LayoutBuilder` снаружи `ListView`; дубль листа — аналогов нет; ×2 — многоточие без overflow).

| Sev | Где | Находка | Исход |
|---|---|---|---|
| 🟡 | `fixture_difficulty_screen.dart:151` | мерка `TextPainter` без `MediaQuery.boldTextOf` — при «Жирном шрифте» iOS самое длинное имя в многоточие | починено; тест не ловит (тестовый шрифт одной ширины в обоих начертаниях — проверено мутацией) → проверка на iPhone |
| 🟡 | `match_lineups.dart:325-383` | (a) метки под именем, а AC — «слева от имени»; (b) `TextDirection.rtl` у меток → чтец читает «вышел» раньше «вошёл» у гостей | (a) текст AC приведён к коду (как у хозяев, под именем); (b) rtl убран, порядок меток как у хозяев, колонка прижата вправо выравниванием |
| ⚪ | `match_lineups_test.dart` | допуск 32 dp у номера хозяев | починено: номер в ячейке `xl`, центр ±1 |
| ⚪ | `match_lineups.dart:278,371` | `Alignment.centerRight`/`EdgeInsets.only(right:)` | → `AlignmentDirectional`/`EdgeInsetsDirectional` |
| ⚪ | `app_kk.arb:2317` | описание `@clubBattleHowItWorks` устарело | починено |

AC-6b.4 PASS (`match_lineups.dart:243-300`), AC-6b.7 PASS (`club_battle_screen.dart:60-74`, `explanation_sheet.dart`), AC-6b.8 PASS (`fixture_difficulty_screen.dart:139-170,355-358`).
