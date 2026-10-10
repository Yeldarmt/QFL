# pro-review этап 6a (stage mode, база HEAD, без закоммиченного)

Вердикт: Approve with comments. 🔴0 🟠0 🟡3 ⚪2; отброшено при перепроверке: 6.

## Находки
- 🟡 squad_field.dart:1151 — литерал '—' вместо `l10n.valueMissing` (ключ уже есть в ARB kk/ru/en). Фикс: `l10n.valueMissing`.
- 🟡 fantasy_screen.dart:~503 (`_NoOpenRound`) — ошибка загрузки серии (rounds == null, не loading) молча даёт «Ашық тур жоқ», свайп серию не перечитывает (`_refresh` только читает её). Фикс: AsyncError серии → `LoadFailureView` с `ref.invalidate(fantasySeriesProvider)`; тест на ветку.
- 🟡 round_points_body.dart:~98 — `isLocked: false` у поля замороженного тура: `layout.isInherited` (teams.py `squad_of`: у тура без своих строк состав берётся из прошлого с is_inherited=true) нарисует плашку «останется таким, если не менять» на уже сыгранном туре — ложное обещание по комментарию самого SquadField. Фикс: на поле очков не показывать плашку наследования (параметр/`isLocked`-подобный флаг) либо проверить, что у замороженного тура is_inherited всегда false (заморозка `carry_over_squads` материализует строки). Тестов с is_inherited=true нет.
- ⚪ cache_first_load.dart `_awaitNetwork` — `settled == true` при успешном ответе, пришедшем между срабатыванием таймаута и продолжением, трактуется как отказ (свежие данные теряются, лишний повтор). Практически недостижимо; чинить не обязательно (можно держать результат в переменной, а не только флаг).
- ⚪ `_adopt`: ответ запроса, ушедшего до `reopen()`/invalidateSelf, может записать state поверх нового билда (ref.mounted true) — данные не хуже, самоисцеляется следующей сборкой.

## Проверено без замечаний
CacheFirstLoad: запись state не раньше возврата build (retry в settled-ветке планируется в build, `_adopt` — только когда сеть ещё в полёте), таймер отменяется ref.onDispose и при invalidateSelf, счётчик повторов сбрасывается `refresh()` (внешний вызов) и `_awaitNetwork`, у завершённого матча повторов нет (patienceFor == null). Правил начисления на клиенте нет: SquadPoints раскладывает готовый reckoning (множитель из `captainMultiplier`). Дублей с PlayerPointsTile/PriceCatalog/roundToShow нет (`lastPlayedRound` вынесен из `roundToShow`). nginx: `access_log` внутри server заменяет унаследованный — дубля строк нет. Бэкенд: цвет и CIEDE2000-тест корректны (эталонная пара Sharma, старая пара ловится). Миграция 0004 держит старый цвет намеренно (снимок).

## AC
- AC-6a.1 PASS — points_screen_test.dart:347-390 (поле по умолчанию, ×2 на карточке, «—»), round_breakdown_test.dart:292-350 (сумма зачёта); loading/error — прежние тесты экрана; итог == `points` на виджете напрямую не сверяется.
- AC-6a.2 PASS — points_screen_test.dart:410-450 (поле 25-тура, «Ашық тур жоқ», live 10→18); ветки loading/error `_NoOpenRound` без теста.
- AC-6a.3 PASS — прежние тесты fantasy_screen (редактирование) зелёные; специального нового теста нет.
- AC-6a.4 PASS — match_screen_test.dart:361-493 (700 мс, плашка, 3×5 с, снятие плашки, повторный вход, завершённый из кеша); ветка «ответ после grace → отказ» (`_adopt`→`_onRefreshFailed`) не покрыта.
- AC-6a.5 PASS — deploy/nginx/qfl.conf:15-21,32-34, журнал STAGES.md (2026-10-10).
- AC-6a.6 PASS — backend/tests/test_standings_zones.py:105-125.
