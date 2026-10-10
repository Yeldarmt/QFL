# pro-review 6b (stage mode, база HEAD 5b28f56, 19 файлов + 3 новых)

Вердикт: Approve with comments. Critical/Major: 0. Minor: 3. Nit: 2. Отброшено при перепроверке: 6.

## Находки
- 🟡 mobile/lib/features/standings/standings_screen.dart:~47 — `bottom: PreferredSize(Size.fromHeight(buttonHeight=48))`, а содержимое = SegmentedButton 48 + Padding снизу 8 = 56. Замер временным виджет-тестом: AppBar 104 dp (56+48), SegmentedButton занимает y=48..96 (заходит на 8 dp в строку заголовка); при textScaler 2.0 кнопка 72 dp, y=24..96 — перекрывает заголовок «Таблица». Фикс: preferredSize = buttonHeight + AppSpacing.sm и учесть textScaler (высота = max(48, scaled) + sm) либо убрать нижний Padding.
- 🟡 mobile/lib/features/fantasy/widgets/price_filter_chips.dart:9 и mobile/lib/features/profile/widgets/club_sheet.dart:24 — два одинаковых построения `ChoiceOption` с `ClubLogo` (label/leading/size). Фикс: общая `List<ChoiceOption<int?>> clubOptions(List<Team>)` в club_sheet.dart (или рядом с choice_sheet).
- 🟡 mobile/lib/features/fantasy/price_list_screen.dart:~252 — локальный `_filter` в `_FilterSheet` рассинхрона с родителем не даёт (родитель получает каждый `onChanged`, лист закрыт к моменту следующего чтения `filter` в `_FilterBar`), но регресс-теста на «после выбора клуба строка показывает новое значение» нет (price_filter_chips_test тестирует ClubFilterRow изолированно с фикс. selected). Фикс: виджет-тест листа фильтров прайс-листа.
- ⚪ price_filter_chips.dart:~72 — «Клуб · значение» склеено в коде (`'${title} · ${value}'`); разделитель — не из ARB. Приемлемо, можно параметризованным ключом.
- ⚪ zone_legend/ARB — ARB-описания для fantasyFilterClubTitle/SortTitle только в kk (как заведено в проекте) — ок, замечаний нет.

## Особые проверки
- `_FilterSheet._filter`: setState+widget.onChanged; Slider.onChangeEnd берёт `filter` из последней сборки (setState на onChanged слайдера пересобирает) — устаревшего замыкания нет; «Сбросить» сохраняет sort и закрывает лист. Рассинхрона нет.
- `_LastRound`/`lastPlayedRound` (home_screen.dart:288-312, round_choice.dart:28): серия без туров — StatusView (rounds.isEmpty); серия без прошедших туров — SizedBox.shrink, тур назван один раз секцией «N тур» из `team.round`; между сериями (team.round == null) — только «Итоги N тура» последнего тура серии, ниже кнопки; тур 23 между 28 и 29 — порядок по списку, не по номеру, корректно. Если бэкенд оставит current_round == lastPlayed, будут два раздела с разными заголовками — допустимо.
- `IntrinsicHeight` (match_lineups.dart `_Pair`): ~25 строк, глубина один уровень, внутри нет LayoutBuilder/baseline — intrinsic поддерживается; цена линейная, не квадратичная. FittedBox не искажает intrinsic-высоту (ужатие по ширине, высота строки по другой клетке). Тест 360 dp ×1 и ×2 без исключений.
- Контраст `#D9453D`: 3,97:1 к #171C22, 3,41:1 к #212932, 4,31:1 к #FFFFFF (пересчитано независимо). Прежний #B23A3A — 2,90:1 (тест его ловит). Золото «Чемпиона» на белом 2,42:1, но светлой темы нет и тест проверяет остальные зоны только на тёмной строке — осознанно. Миграция 0004 хранит старый цвет, стенд обновляется командой `setup_standing_zones` (update_or_create) — в журнале этапа не забыть про деплойную команду.
- Дубли с инвентарём прошлых этапов (notification_channels, push_navigation, squad_points, round_points_body, apple_auth, squad_field): пересечений нет; `choice_sheet` заменил приватный `_ClubSheet` (дубль убран, не добавлен).

## AC
AC-6b.1 — PASS (виджет-тест: легенда ниже 16-й строки standings_screen_test.dart «легенда зон…», footer в standings_table.dart:58-84; контраст — test_standings_zones.py:~140-156; user-review ждёт)
AC-6b.2 — PASS (price_filter_chips_test.dart: Улытау на 360×640 ×2, 9-й порядок «По фамилии», MenuAnchor отсутствует; единый showChoiceSheet choice_sheet.dart:41; ClubFilterRow price_filter_chips.dart:52; user-review ждёт)
AC-6b.3 — PASS (home_screen.dart:303-311; home_screen_test.dart: «до дедлайна первого тура…» и «25-тур қорытындысы»/«26-тур»)
AC-6b.4 — PASS (match_lineups.dart:55-100 `_Pair`+FittedBox в `_LineupCell`; match_lineups_test.dart 360 dp ×1/×2)
AC-6b.5 — не проверено визуально (user-review); код: standings_screen.dart:~44-70, но см. minor про высоту bottom
AC-6b.6 — не проверено визуально (user-review); код: fixture_difficulty_screen.dart:136-146, 326-333 (один Divider, vertical xs)
AC-6b.7 — не проверено визуально (user-review); код: club_battle_screen.dart `_HowItWorks`, ключ clubBattleHowItWorks kk/ru/en без числа порога

Проверено: весь диф + 3 новых файла целиком, flutter test по 5 затронутым файлам — 35 зелёных; backend pytest не запускался (нет python в песочнице), контраст пересчитан вручную.
