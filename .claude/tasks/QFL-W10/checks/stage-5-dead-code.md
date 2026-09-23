# Dead code — QFL-W10, этап 5 (переключатель Pitch/List, подписи амплуа на скамейке)

База сравнения: `d8d7de2` ↔ рабочее дерево (uncommitted).
Файлы вне индекса читались с диска: `core/widgets/position_label.dart`,
`features/fantasy/squad_view_providers.dart`,
`features/fantasy/widgets/squad_rows.dart`.

## Результат: 0 удалить / 0 под вопросом

Осиротевшего кода из-за этого дифа не найдено.

## Что смотрел и как проверял

1. **`PositionRow` в `squad_field.dart`** — диф заменил внутреннюю разметку
   (инлайн `ExcludeSemantics`+`Text`) на `PositionLabel`, но сам класс
   `PositionRow` остался. Проверено: `grep -rn "PositionRow" mobile/lib
   mobile/test` → используется в `widgets/assembly_field.dart:63` (экран
   сборки состава) и покрыт тестом в `squad_field_test.dart:578`. Не сирота —
   живая ветка для другого экрана, не в скоупе этого дифа.

2. **Импорт `enum_labels.dart` (расширение `.label()`) в `squad_field.dart` и
   `squad_rows.dart`** — после переезда подписи в `PositionLabel` могло
   остаться неиспользуемым. Проверено `grep -n "\.label("` по обоим файлам:
   `squad_field.dart:849` (`player.player.position.label(l10n)` в
   `_FilledSlot`) и `squad_rows.dart:161` — оба всё ещё зовут расширение
   напрямую, импорт живой.

3. **`AppSizes.squadRowKit` (новый токен в `app_spacing.dart`)** — grep по
   `mobile/lib`: 2 ссылки в `squad_rows.dart` (`_SquadRow`, ширина и высота
   `ClubKit`). Не сирота.

4. **`SquadViewMode` / `squadViewModeProvider` (`squad_view_providers.dart`)**
   — grep подтвердил использование в `fantasy_screen.dart` (`_TeamState`,
   `_ViewModeSwitch`) и `squad_field.dart` (параметр `mode`), плюс в тестах
   `squad_field_test.dart` и `squad_edit_test.dart`. Не сирота.

5. **`squad_rows.dart` и `position_label.dart` как файлы целиком** — оба
   новые, но не осиротевшие: первый импортируется единственным местом,
   `squad_field.dart` (`SquadRows(...)` в ветке `mode == SquadViewMode.list`),
   второй — четырьмя местами (`squad_field.dart` дважды, `squad_rows.dart`
   дважды). Файл, который задача только добавила, осиротеть не может (по
   методичке) — упомянул для полноты подтверждения импортёров.

6. **Ключи локалей `app_{kk,ru,en}.arb`** — диф только добавил
   `fantasySquadViewPitch`/`fantasySquadViewList` во всех трёх файлах, ничего
   не удалил. Новые ключи используются в `_ViewModeSwitch`
   (`l10n.fantasySquadViewPitch/List`). Осиротевших ключей от удалённой копии
   нет — удалённой копии в этом дифе не было (заменена разметка внутри
   `PositionRow.build`, а не строка перевода).

7. **Недостижимые ветки в изменённых функциях** — трассировал
   `_TeamState.build` (новая ветка `if (round != null && assembly == null &&
   !layout.isEmpty)` перед `_ViewModeSwitch`) и `SquadField.build` (новая
   ветка `else if (mode == SquadViewMode.list)` перед `else [...]` с газоном).
   Обе ветки достижимы, взаимоисключающие условия не перекрываются логикой
   выше по функции.

8. **Статическая проверка** — `flutter analyze` по всем шести изменённым/новым
   файлам (`position_label.dart`, `squad_view_providers.dart`,
   `squad_rows.dart`, `squad_field.dart`, `fantasy_screen.dart`,
   `app_spacing.dart`): «No issues found!» — `unused_import`/`unused_element`
   не сработали.

9. **Тесты** (`squad_field_test.dart`, `squad_edit_test.dart`) — диф в обоих
   только аддитивный (`git diff` не показал удалённых строк), новые сценарии
   ссылаются на новые публичные символы (`SquadViewMode`, `PositionLabel`,
   `SquadSlot`). Осиротевших фикстур/хелперов не найдено.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- **`PositionRow` (`squad_field.dart`)** — выглядит похоже на `PositionLabel`,
  но это не дубль-сирота: живая ветка для экрана СБОРА состава
  (`assembly_field.dart`), где подпись линии обязана стоять поверх пустых
  мест (комментарий в коде это объясняет явно, со ссылкой на решение kickoff
  этапа 5 недели 9).
- **Тесты без выделенных `*_test.dart` на новые файлы** (`squad_rows.dart`,
  `position_label.dart`, `squad_view_providers.dart` не имеют одноимённых
  тестовых файлов) — не дефект мёртвого кода: поведение покрыто через
  `squad_field_test.dart`/`squad_edit_test.dart` (виджет-тесты нового
  представления списком и переключателя). Вне скоупа этого чекера
  (тестовое покрытие — не «мёртвый код»).
