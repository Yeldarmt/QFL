# QFL-W10 · этап 3 · pro-review

База: `git diff 1ce0959 -- mobile/` + untracked (`club_kit.dart`, `round_opponents.dart`,
`round_opponent_label.dart`, `round_opponents_test.dart`).

## Находки

🟡 Minor — `mobile/test/support/fixtures.dart:460` (`squadRow`) — добавленный в этом
этапе общий строитель строки состава нигде не используется.
Проблема: `squadRow` заведён с явной целью дедупа («находка этапов 1 и 2» — та же
мотивация, что у `fantasyRound`/`roundFixture`), но ни один из восьми тестовых файлов
на него не переведён. При этом два файла, изменённых в ЭТОМ ЖЕ дифе —
`mobile/test/features/fantasy/squad_edit_test.dart:34` и
`mobile/test/features/fantasy/transfers_and_chips_test.dart:34` — держат собственные
локальные `_row`, почти буквально совпадающие по форме с `squadRow` (тот же набор
полей `player`/`is_starter`/`bench_order`/`is_captain`/`is_vice_captain`). Отдельно,
`mobile/test/features/fantasy/my_team_test.dart:706` (`_club`) и
`mobile/test/features/share/share_flow_test.dart:1449` (`_club`) заводят почти
одинаковый JSON-фикстур клуба (id/name/short_name/logo_url/kit_primary_color/
kit_secondary_color/kit_image_url) каждый у себя — тоже не через общий модуль,
хотя оба файла правились в этом дифе для перевода `round` на `fantasyRound()`.
Дедуп сделан наполовину: инфраструктура (`fantasyRound`, `roundFixture`, `squadRow`)
появилась, но `squadRow` — мёртвый код, а новая клубовая фикстура успела
задублироваться повторно вместо того, чтобы попасть в `fixtures.dart`.
Фикс: либо перевести `squad_edit_test.dart`/`transfers_and_chips_test.dart` на
`squadRow`, а `my_team_test.dart`/`share_flow_test.dart` — на общий строитель клуба
рядом с `squadRow`/`roundFixture`, либо (если `squadRow` пока не нужен) убрать его —
не тащить в `main` неиспользуемый экспорт с чужим намерением в докстринге.

## Проверено

- `mobile/lib/core/widgets/club_kit.dart`, `mobile/lib/features/fantasy/data/round_opponents.dart`,
  `round_opponent_label.dart`, `round_opponents_test.dart` — прочитаны целиком (новые файлы).
- `mobile/lib/features/fantasy/widgets/squad_field.dart` — прочитан целиком (не только ханки):
  `SquadSlot`/`_FilledSlot`, замена `PlayerAvatar` на `ClubKit`, добавление строки соперника,
  `MergeSemantics`, раскладка `Column` с `width: double.infinity` внутри (пересчитано —
  констрейнты от родительского `Container(width: width)` делают это безопасным, не баг).
  `AppSizes.squadSlotKitRatio`/`squadSlotKitRatioCompact`, `squad_share_card.dart`,
  `squad_share_button.dart`, `my_team_providers.dart` (`roundOpponentsProvider`),
  `config_provider.dart` (`clubKitImagesEnabledProvider`) — прочитаны целиком.
- Контракт: `round_fixture.dart` (сгенерирован в этапе 1) отдаёт `home`/`away` id — свой
  разбор в `RoundOpponents` не дублирует то, что уже отдаёт контракт напрямую;
  `Team.shortName`/`kitImageUrl`, `TeamShort.kitImageUrl`, `Config.clubKitImagesEnabled` —
  сгенерированы в предыдущих (уже закоммиченных) этапах W9/этап2, в этом дифе только
  используются — модели руками не правились.
  Ложная тревога снята: `ref.read(roundOpponentsProvider)` в `squad_share_button.dart`
  — корректный разовый read в обработчике действия, не в build.
- Дедуп против `reuse_baseline`: `ClubKit` — третий виджет того же паттерна
  (`ClubLogo`/`PlayerAvatar`), дублирует структуру `Image.network` с
  `loadingBuilder`/`frameBuilder`/`errorBuilder`/`webHtmlElementStrategy` — но это
  осознанное, задокументированное в самом файле повторение того же паттерна, что уже
  дважды в кодовой базе, не новый дубль этой задачи — не флагую отдельно.
- `flutter analyze` — 0 issues (baseline 0, соблюдён).
- `flutter test` по затронутым файлам (`round_opponents_test.dart`, `squad_field_test.dart`,
  `my_team_test.dart`, `share_cards_test.dart`, `share_flow_test.dart`) — 59/59 passed.
- i18n: три ARB (`en`/`kk`/`ru`) заведены синхронно для всех четырёх новых ключей
  (`fantasySlotOpponentHome/Away` + `…Semantics`), сгенерированные `app_l10n_*.dart`
  (gitignored) уже содержат новые геттеры — `make gen-api`/`gen-l10n` прогнаны.
- Компактный холст шеринга (`isCompact`) действительно не показывает строку соперника
  (код + тест `соперник тура на холст не выносится и не ломает его`, `tester.takeException()`
  проверен зелёным).
- Правил начисления очков, вьюх DRF, бэкенда в этом этапе нет — не применимо.

## Вердикт

**Approve with comments.** Реализация корректна, тесты покрывают сдвоенный тур,
отсутствие соперника, рубильник форм, компактный холст и семантику — с запасом
относительно похожих этапов. Единственная находка — минорный недоделанный дедуп в
тестовой инфраструктуре (мёртвый `squadRow` + повторный дубль клубовой фикстуры),
не блокирует мерж, но стоит подчистить до или сразу после PR.
