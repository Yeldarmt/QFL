# Dead code — QFL-W10, этап 3 («Карточка места на поле по раскладке FPL»)

База сравнения: `git diff 1ce0959 -- mobile/` + untracked:
`mobile/lib/core/widgets/club_kit.dart`, `mobile/lib/features/fantasy/data/round_opponents.dart`,
`mobile/lib/features/fantasy/data/round_opponent_label.dart`, `mobile/test/features/fantasy/round_opponents_test.dart`.

## Итог

**0 удалить / 1 под вопросом.**

## Находки

Пусто — ни одного подтверждённого случая осиротевшего символа/файла/ключа ARB/ассета.

## Под вопросом

| # | Что | Где | Почему подозрительно | Что не подтверждено |
|---|-----|-----|----------------------|----------------------|
| 1 | `Map<String, Object?> squadRow(...)` — новый строитель строки состава | `mobile/test/support/fixtures.dart:460-484` | Добавлен этим дифом как общий строитель (рядом с `fantasyRound`/`roundFixture`, которые восемь файлов действительно зовут), но `grep -rn "squadRow(" mobile` даёт единственное вхождение — саму дефиницию. Ни один из восьми переведённых на `fantasyRound` тестов не переключил на него ручную сборку `'player': {...}` — она в них осталась инлайн (см. `_player`/`_row` в `my_team_test.dart`, `player_pick_test.dart` и др.) | Не мёртв в смысле «осиротел», а не подключён с рождения: не ясно, забыли ли доразвести вызовы по восьми файлам в рамках этого этапа, или строитель — задел на следующий этап (аннотация над ним говорит только про раунд/пары клубов, не про строку состава). `flutter analyze` не ловит — публичная top-level функция, `unused_element` на такие не срабатывает. Решать оставляю оркестратору/автору этапа: удалить как забытый черновик или доразвести вызовы. |

## Осознанно оставлено

- **`PlayerAvatar`** (`mobile/lib/core/widgets/player_avatar.dart`) — из `_FilledSlot` в `squad_field.dart` ушёл, но остаётся публичным виджетом с тремя живыми вызывающими вне карточки поля: `features/catalog/widgets/squad_list.dart:84`, `features/catalog/player_screen.dart:116`, `features/fantasy/widgets/player_picker_sheet.dart:467` — плюс свой тест `test/core/widgets/player_avatar_test.dart`. Панель игрока (куда ведёт тап по карточке) по-прежнему показывает фото — это явно указано в новом doc-комментарии `_FilledSlot`.
- **`AppSizes.squadSlotPhotoRatio`** — переименован в этом же дифе в `squadSlotKitRatio`/`squadSlotKitRatioCompact`; grep по `squadSlotPhotoRatio` даёт 0 совпадений в `mobile/`, старое имя нигде не осталось — переименование чистое, не полу-сделанное.
- **`SquadPlayer.player.photoUrlAvatar` / `PlayerShort.photoUrlAvatar`** — поле контракта, из карточки поля больше не читается, но остаётся частью модели `PlayerShort`/`Player`/`PlayerWithSeasonStats` (генерируемые `.freezed.dart`/`.g.dart`, часть контракта OpenAPI) и живым публичным API, которым пользуются `PlayerAvatar`-вызовы выше. Удалять поле контракта — не в объёме этого этапа.
- **Локальные хелперы `_round(...)`** в `round_breakdown_test.dart` (строит `RoundPoints`) и `round_choice_test.dart` (строит `FantasyRoundShort`) — тёзки по имени `fantasyRound`/`_round` в `squad_field_test.dart`, но это другие функции, у каждой свои вызывающие внутри своего файла; не задеты переходом на общий строитель тура.

## Как проверено

- `git diff 1ce0959 -- mobile/` целиком (1620 строк) прочитан построчно; отдельно подняты все 20 diff-хедеров.
- Untracked-файлы (`club_kit.dart`, `round_opponents.dart`, `round_opponent_label.dart`, `round_opponents_test.dart`) прочитаны целиком.
- `PlayerAvatar`: `grep -rn "PlayerAvatar" mobile/lib mobile/test` — 3 живых вызывающих в lib + отдельный тест-файл; символ не осиротел.
- `squadSlotPhotoRatio`: `grep -rn "squadSlotPhotoRatio" mobile/lib mobile/test` — 0 совпадений (переименование, не сирота).
- `squadSlotKitRatio`/`squadSlotKitRatioCompact`: `grep -rn` — оба использованы в `squad_field.dart`, оба не мертвы.
- `photoUrlAvatar`: `grep -rn "photoUrlAvatar" mobile/lib mobile/test` — используется тремя живыми виджетами и генерируемыми моделями контракта; не сирота.
- `squadRow`: `grep -rn "squadRow(" mobile/test mobile/lib` — единственное вхождение (определение); занесено в «под вопросом».
- ARB (kk/ru/en): диф добавляет только новые ключи (`fantasySlotOpponentHome/Away` + `...Semantics` ×2 в каждой из трёх локалей), ни один существующий ключ не убран; все четыре новых ключа читаются из `round_opponent_label.dart` (`label`/`semanticsLabel`).
- `flutter analyze` в `mobile/` — 0 замечаний (very_good_analysis, включая `unused_import`/`unused_local_variable`; не ловит неиспользуемые public top-level функции вроде `squadRow`).
- `flutter test` в `mobile/` — 587 passed, 1 skipped (было 571 на baseline main; рост согласуется с новыми тестами этапа: `round_opponents_test.dart` + сценарии в `squad_field_test.dart`/`my_team_test.dart`/`share_cards_test.dart`), провалов из-за осиротевшего кода нет.
- Недостижимых веток внутри изменённых функций (`_FilledSlot.build`, `SquadShareCard.imageUrls`) не найдено — оба места дифа читаются линейно, `if (!isCompact && opponents.isNotEmpty)` — новая, а не осиротевшая ветка.
