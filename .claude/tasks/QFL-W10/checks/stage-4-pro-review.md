# pro-review — QFL-W10, этап 4 «Панель игрока вместо полосы действий»

База: `git diff a7e4032` (mobile/) + untracked (player_calendar.dart, player_facts.dart,
player_panel_sheet.dart, player_panel_test.dart) + удаление squad_selection_bar.dart.

## Прогон
- `flutter analyze` — 0 issues (baseline 0, соответствует).
- `flutter test` (весь mobile) — 598 passed, 1 skipped (live), 0 failed. Baseline был 571 passed —
  рост за счёт новых тестов этапа (player_panel_test.dart + расширенные squad_edit/squad_field/
  share_cards), регрессий нет.
- ARB kk/ru/en — ключи в трёх локалях идентичны (сверено скриптом), `fantasyPlayerSelected` удалён
  из всех трёх, новые `fantasyPanel*` добавлены во все три.
- Дедуп с `reuse_baseline` этапов 1-3 (`club_kit.dart`, `round_opponents.dart`,
  `round_opponent_label.dart`, `round_fixture.dart`) — новые файлы этапа их ИМПОРТИРУЮТ, а не
  реализуют заново (`player_calendar.dart` строит `RoundOpponents.of(...)`, `player_panel_sheet.dart`
  использует `RoundOpponentLabel.label/semanticsLabel`). Дублей не найдено.
- `_PlayerCard`/`_Metrics` из `player_picker_sheet.dart` вынесены в `player_facts.dart`
  (`PlayerFacts`/`PlayerMetrics`) один раз и используются из обоих мест (список и панель) — ровно
  то, что требовало решение kickoff («вынести, а не скопировать»).
- Радиус изменения `Armband` (добавлен `onKit`, default `false`) — единственный внешний импортёр
  вне этого дифа: `lib/features/fantasy/widgets/player_points_tile.dart`; поведение не меняется
  (аналайз зелёный, тест не нужен — сигнатура только расширена).

## Находки

Критических и major не найдено.

🟡 Minor:
- `mobile/lib/features/fantasy/widgets/player_panel_sheet.dart:325-330` — кнопка «Толық профиль»
  единственная из пяти действий панели навигирует напрямую через контекст самого шита
  (`close(() => context.push(AppRoutes.player(playerId)))`), а не через стабильный контекст
  `_TeamState` (как это сделано для `onCaptain`/`onViceCaptain`/`onSwap`/`onReplace` — те дергают
  методы `_TeamState`, которые сами открывают свои файлы через `_TeamState.context`). `close()`
  сначала вызывает `Navigator.of(context).pop()` для того же контекста, а затем тем же `context`
  делает `push` — в моменте между pop и push элемент панели формально ещё смонтирован (закрытие
  анимировано), поэтому в проде это скорее всего сработает, но это единственное место, где решение
  полагается на тайминг разборки виджета, а не на переживающий шит контекст экрана. Ни один тест
  эту кнопку не нажимает (`grep` по `fantasyPanelFullProfile`/`AppRoutes.player` в
  `player_panel_test.dart` — пусто).
  Фикс: либо добавить виджет-тест, нажимающий «Толық профиль» и проверяющий переход/закрытие
  панели, либо (надёжнее) прокинуть навигацию через `_TeamState` так же, как остальные четыре
  действия (например, добавить `onOpenProfile` в `PlayerPanelActions` и вызвать
  `context.push(...)` из `_TeamState`, где context переживает шит).

⚪ Nit:
- `mobile/lib/features/fantasy/my_team_providers.dart:285-300` — `playerCalendarProvider` (обычный
  `Provider.family`, без `autoDispose`) держит запись на каждую когда-либо открытую панель игрока
  до конца жизни приложения; комментарий в коде («открытых панелей одна») читается так, будто
  семейство само чистит неактуальные ключи — это не так для `Provider.family` без `autoDispose`.
  Не блокер: остальные `*.family` провайдеры фичи (`pricesProvider`,
  `AsyncNotifierProvider.family` в `price_list_providers.dart`, `catalog_providers.dart`) сделаны
  тем же способом — это существующий паттерн проекта, а не новое отклонение этого этапа, и рост
  ограничен количеством игроков сезона (~500 записей на всё приложение). Можно поправить
  комментарий или завести `autoDispose` отдельной задачей на весь фичевый слой, но точечно чинить
  только этот провайдер значило бы разойтись с соседями.

## Соответствие критериям приёмки этапа (STAGES.md, «Этап 4»)
Сверено по коду и тестам — выполнены все десять пунктов: панель открывается тапом с полем на
экране; на скамейке кнопки повязок недоступны со словесным объяснением
(`fantasyCaptainFromStarters`); капитан/вице закрывает панель и метит состав изменённым
(`player_panel_test.dart:265-282`); повязка и очередь автозамены — в противоположных углах плитки
поверх формы (`squad_field_test.dart:288-322`); холст шеринга перемерен — строка соперника
вернулась, кроме сдвоенного тура (`share_cards_test.dart`, оба теста); обмен из панели ведёт в тот
же `showPlayerPicker`; закрытый тур — панель без действий, `NoticeCard` с `fantasyRoundLocked`;
отсутствие сведений о готовности — `fantasyPanelAvailabilityUnknown`/`fantasyPickInjuriesUnknown`
по признаку `injuriesSupported`; локали kk/ru/en синхронны; `SquadSelectionBar` и её тесты удалены,
а не оставлены зелёными вхолостую.

## Вердикт
**Approve.** Реализация точно следует решениям kickoff, дедуп с прошлыми этапами и общим ядром
(`Armband`) сделан переносом, а не копированием, тесты и локали в порядке, `flutter analyze`/
`flutter test` чисты. Единственное реальное замечание — некритичная навигационная кнопка без
теста (minor), не блокирует мерж; исправить по возможности в этом же этапе или отдельным пунктом
перед PR.

Что проверено: полный diff (`git diff a7e4032` + untracked/deleted файлы) построчно, все 4 новых и
10 изменённых mobile-файлов целиком (не только хунки), `flutter analyze`, `flutter test` (весь
mobile-набор, 598/598), полнота трёх ARB-локалей скриптом, дедуп новых файлов против
`reuse_baseline` этапов 1-3 из промпта, радиус изменения `Armband`/`SquadField`/`SquadEditing` по
всем импортёрам в репозитории.
