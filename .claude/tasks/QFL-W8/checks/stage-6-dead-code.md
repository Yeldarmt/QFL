# Dead code — QFL-W8, этап 6 «Карточка игрока в шите выбора»

База сравнения: `git diff 219c294` + untracked (`availability_origin_enum.dart`,
`availability_status_enum.dart`, `form_sparkline.dart`, `test/support/picker.dart`).

## Результат

Осиротевшего кода не найдено. 0 удалить / 0 под вопросом.

## Что смотрел (удалённые/заменённые куски дифа)

1. **`backend/apps/fantasy/availability.py` — `Origin` стал `models.TextChoices`.**
   Проверено: `grep -rn "Origin" backend --include=*.py` (кроме `middleware.py`, где
   `Origin` — заголовок CORS, не наш класс) — все обращения (`availability.py`,
   `serializers.py`, `config/schema.py`, `test_fantasy_availability.py`,
   `test_fantasy_players_api.py`, `test_fantasy_price_list.py`) используют
   `Origin.MANUAL/DERIVED/SOURCE` как и раньше через сравнение и передачу в
   `Availability(origin=...)` — `TextChoices`-член остаётся строкой, обращения как к
   «обычному классу» нигде не осталось. Рядом с классом не осталось параллельного
   словаря подписей или дублирующих строковых констант — labels теперь несёт сам
   `TextChoices` (второй элемент кортежа), отдельного компаньона для этого не было.

2. **`AvailabilitySerializer.status/origin` — `CharField` → `ChoiceField`.**
   Проверено: `grep -rn "\.status ==\|\.origin ==\|'fit'\|'doubtful'\|'injured'\|'suspended'"
   mobile/lib` — совпадения только в сгенерированных `*.freezed.dart` (стандартный
   боилерплейт equality/hashCode, не считается осиротевшим по инструкции) и в самом
   generated enum `availability_status_enum.dart` (`@JsonValue`). Ручных сравнений
   `availability.status == 'injured'` или подобных строковых литералов в клиентском
   коде и тестах не осталось — тесты (`player_pick_test.dart`) гоняют статус через
   JSON-фикстуры (`'status': 'suspended'`), что ожидаемо (это вход HTTP-фейка, не
   сравнение в Dart-коде), а на выходе сверяют локализованные подписи текстом
   (`'Турды өткізеді'`, `'Жарақат'`).

3. **`player_picker_sheet.dart` — `_PlayerRow`: `Stateless` → `Stateful`, `onTap` `ListTile` → `InkWell`.**
   Проверено чтением полного дифа: старое тело `ListTile` (leading/title/subtitle/
   trailing) не продублировано и не осталось мёртвым — оно перенесено внутрь нового
   `InkWell > Column > ListTile`, `refusal`-ветка подписи сохранена. `enabled: refusal
   == null` на `ListTile` оставлен намеренно (задаёт визуальное disabled-состояние и
   семантику для скринридера) — не орфан, тап уже снят на `InkWell`. Новых
   вспомогательных классов (`_MissesRound`, `_Metrics`, `_Metric`, `_PlayerCard`,
   `_ownershipShare`) — у каждого есть ровно один call site в этом же файле
   (grep по имени класса/функции в файле подтверждает единственное использование
   вне объявления).

4. **`_offered` вырос с 3 до 9 сортировок; удалён комментарий-заглушка "подписи
   появятся позже".** Проверено: старый `switch` для меток `_SortFilter` содержал
   catch-all ветку `Sort.minusPoints || Sort.points || ... => l10n.unknownCode` —
   она полностью заменена явными ветками с новыми ARB-ключами, catch-all не
   продублирован и не остался мёртвым кодом ниже по функции (структура `switch`
   исчерпывающая, недостижимых веток за новыми `case` нет).

5. **Новые токены `AppSizes.sparklineHeight` и `AppSizes.rowMarkIcon`.**
   Проверено: `grep -rn "sparklineHeight\|rowMarkIcon" mobile/lib mobile/test` —
   у каждого ровно один call site (`sparklineHeight` → `form_sparkline.dart:32`,
   `rowMarkIcon` → `player_picker_sheet.dart:541`, внутри `_MissesRound`).

6. **22 новых ключа ARB (en/ru/kk).** Проверено скриптом по каждому ключу —
   `grep -rl "l10n.<key>" mobile/lib` — у каждого из 22 ключей ровно один call site
   в коде; во всех трёх ARB-файлах ключи присутствуют синхронно (`arb_completeness_test.dart`
   покрывает полноту). Два ключа (`fantasyPickFormLabel`, `availabilityStatusSuspended`)
   добавлены в allowlist теста «kk == ru — осознанный футбольный заимствованный
   термин» — это не мёртвый код, а ожидаемое исключение теста на полноту.

7. **`averagePoints()` в `points_format.dart`.** Новая функция, единственный
   call-site — `player_picker_sheet.dart` (`_Metrics`, метка формы). Не орфан
   (добавлена и тут же используется).

8. **Тестовые правки (`player_pick_test.dart`, `transfers_and_chips_test.dart`,
   `test/support/picker.dart`).** `_series()` получил параметр `injuries` вместо
   жёстко зашитого `false` — старое поведение (`injuries_supported: false` по
   умолчанию) сохранено значением по умолчанию параметра, ни один вызывающий тест
   не потерял смысл. `scrollPickerTo` — новый общий хелпер, используется в обоих
   изменённых тестовых файлах (не дубль-копия по комментарию в самом файле).

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `ListTile.enabled` в `_PlayerRowState` — визуальный/семантический флаг остался,
  хотя нажатие переехало на `InkWell`: это не дублирующая логика, а разделение
  ответственности (вид vs жест), явно откомментированное в самом коде.
- `mobile/lib/api/**` (сгенерированные `availability_origin_enum.dart`,
  `availability_status_enum.dart`, правки `export.dart`) — бойлерплейт
  `make gen-api`, по правилам задания не разбирается на осиротевшие call-site.
- `source_status` в `AvailabilitySerializer`/`Availability` остался `CharField`/`str`,
  а не перечислением — согласно комментарию в дифе это осознанное решение (поле для
  разбора, не для витрины), не пропущенный рефакторинг.
