# Dead code — QFL-W8, этап 7

База сравнения: `git diff 57730be` (рабочее дерево, диф этапа не закоммичен).

## Удалить

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `pause(WidgetTester, Duration)` | `mobile/integration_test/support/picker_flow.dart:68` | Хелпер держал «окно оператора», чтобы вручную остановить бэкенд — этим пользовался только удалённый `player_picker_offline_test.dart` (офлайн-сценарий кеша витрины). Оставшийся `player_picker_flow_test.dart` его не зовёт. | `grep -rn "\bpause\b" --include="*.dart" mobile/` → единственное вхождение — само определение; `grep -rln "support/picker_flow" mobile` → импортирует файл только `player_picker_flow_test.dart`, и в нём `pause(` не встречается. | высокая |

## Проверено, не осиротело

| Что | Где | Почему остаётся | Как проверено |
|---|---|---|---|
| `_Metric` | `player_picker_sheet.dart:754` | Используется в некомпактной ветке `_Metrics.build()` (`for (final metric in values) _Metric(...)`, строка 702) | grep по файлу — единственный call-site, ветка жива (не `compact`) |
| `_ownershipShare` | `player_picker_sheet.dart:785` | Вызывается при построении списка `values` (строка 670), общего для обеих плотностей | grep по файлу |
| `plainPoints` / `averagePoints` | тот же файл, строки 658/663 | Тоже часть общего списка `values`, ветвление на `compact` не убирает их вызов | чтение диффа: список `values` строится один раз до `if (compact)` |
| `HAND_MATCH` / `HAND_POINTS` (старые имена) | `backend/scripts/verify_fantasy_round.py` | Переименование полное — старых имён не осталось нигде, кроме генерического упоминания `HAND_POINTS` в докстринге `backend/tests/test_fantasy_verification.py:9` (текст, не код, написан на этапе 6 недели 4, этим дифом не тронут) | `grep -rn "HAND_MATCH\b\|HAND_POINTS\b" backend/` — только докстринг-упоминание; `grep -rln "HAND_MATCH_22\|HAND_POINTS_22\|HAND_ANCHORS\|owned_only\|check_player_points\|pick_unowned\|UNOWNED_SIZE" backend/` — все новые имена используются в том же файле |
| `HAND_ANCHORS`, `owned_only`, `check_player_points`, `pick_unowned`, `UNOWNED_SIZE` | `backend/scripts/verify_fantasy_round.py` | Все вызываются из `verify()`/`check_hand_table()`/`create_round()` в том же файле | чтение диффа: `check_hand_table` берёт анкор из `HAND_ANCHORS[round_number]`, `verify()` зовёт `pick_unowned`, `owned_only`, `check_player_points` |
| `fantasyPickDensityToggle` (ключ ARB, kk/ru/en) | `mobile/lib/l10n/arb/app_*.arb` | Используется как `tooltip` переключателя плотности (`player_picker_sheet.dart:287`) и в рантайм-тесте (`player_picker_flow_test.dart`, тапы по `l10n.fantasyPickDensityToggle`) | grep по `mobile/` |
| `waitGone`, `closeSheet`, `screenState`, `waitForRows`, `sheetRows`, `visibleTexts`, `waitForOrReport` (`picker_flow.dart`) | там же | `waitGone`/`closeSheet`/`waitForRows` вызываются напрямую из `player_picker_flow_test.dart`; `screenState`/`sheetRows`/`visibleTexts`/`waitForOrReport` используются внутри самого `picker_flow.dart` (`openPicker`, `signInIfNeeded`) — их вызовы живы транзитивно | grep по каждому имени в `integration_test/` |

## Осознанно оставлено

- `enum PriceRowDensity`, поле `_density`, `_CompactMetric`, ключ `fantasyPickDensityToggle` — весь механизм переключателя плотности прямо помечен автором как ВРЕМЕННЫЙ (докоммент над `PriceRowDensity`, строки 60–69): решение о виде строки принимается заказчиком по кадрам `03/04-picker-*` из рантайм-теста, и код уезжает вместе с решением, не сейчас. Не мёртвый код — активно используется (тест, тултип, обе ветки `_Metrics`).
- `mobile/integration_test/`, `mobile/test_driver/`, `mobile/ios/.../swiftpm/` — новые файлы этапа (инфраструктура рантайм-теста), диф их только добавил, осиротеть они не могли по определению скилла.

## Под вопросом

Нет пунктов, требующих дополнительной проверки за пределами уже выполненной.

Побочное наблюдение (не дед-код, для сведения pro-review, не входит в счётчик): докоммент `player_picker_flow_test.dart:16` всё ещё говорит «кеш витрины проверяет соседний файл `player_picker_offline_test.dart»`, хотя этот файл по условию задачи удалён — ссылка на несуществующий файл в комментарии, не в счёте находок дед-кода.

---

**Итог: 1 удалить / 0 под вопросом.**
