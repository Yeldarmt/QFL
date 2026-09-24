# QFL-W11 — финальный pro-review (whole-branch, ae0c152..HEAD)

Область: вся ветка `feature/QFL-W11-transfers-fantasy-home`, 9 коммитов, 101 файл.
Дерево на HEAD (`8ba7088`) чистое кроме docs (`STAGES.md`/`STAGES-ARCHIVE.md`, не код).
Прогнанные проверки (ruff/mypy/pytest/flutter analyze/flutter test/drive) приняты как есть,
повторно не гонялись.

## Находки

🟠 **Major** — `mobile/lib/features/fantasy/fantasy_screen.dart:140-158,419-424` и
`mobile/lib/features/fantasy/transfers_screen.dart:103-117,311-317` — дублирована логика
заморозки экрана по дедлайну тура.
Проблема: `_lockedNow()` (расчёт «дедлайн уже прошёл» через `remainingUntil` + `clockProvider`),
`initState` (`_isLocked = _lockedNow()`) и `didUpdateWidget` (пересброс на смену тура) в обоих
файлах побайтово идентичны. `transfers_screen.dart` — новый файл этой недели (этап 1) и скопировал
паттерн заморозки с уже существующего `fantasy_screen.dart`, вместо того чтобы вынести его в общий
класс/миксин — ровно тот вид дубля, который стягивается по этапам одной задачи и не виден
`--stage`-ревью, видящему только свой диф. Сценарий: если завтра логика заморозки поменяется
(например, будет учитывать серверный флаг вместо только клиентских часов), поправить придётся в
двух местах, и разъехаться они смогут молча — тесты у каждого экрана свои.
Фикс: вынести `_isLocked`/`_lockedNow()`/`initState`/`didUpdateWidget` в общий миксин
(`RoundLockState<T extends StatefulWidget>` с абстрактным `round` и колбэком смены тура) или в
общий `ChangeNotifier`/провайдер `roundLockedProvider(round)`, и подключить оба экрана к нему.
`home_screen.dart` держит третий, более простой вариант того же флага (без `_lockedNow()`/
`didUpdateWidget`, потому что там от заморозки зависит только одна кнопка) — при выносе стоит
сверить, ложится ли он в тот же примитив, а не плодить второй похожий.

## Проверено адверсариально и подтверждено чистым (по фокусу задачи)

- **Цена правки и остаток бюджета — одна формула.** `TransferPreview` (не менялся) и
  `affordableProvider`/`draftBudgetLeftProvider` (`squad_summary_providers.dart`) — единственные
  источники; `transfer_diff.dart` берёт цену готовой у `TransferPreview` и своей арифметики не
  считает (см. докстринг `TransferDiff` — явно объясняет, почему второй формулы нет). Второй
  формулы штрафа/остатка нигде не завелось.
- **Итог тура — из `FantasyRoundScore.total`, не пересчитывается.** `apps/fantasy/rounds.py:
  summary_of` читает `FantasyRoundScore` группировкой и `LIMIT 1`-выборкой максимума, докстринг
  модуля прямо документирует, почему второй формулы быть не должно (расхождение на штрафах и
  ручных корректировках). Клиентская сторона (`round_summary_repository.dart`,
  `home_screen.dart`) только отображает пришедшие с бэкенда числа.
- **Соперник — единственная точка отрисовки.** `OpponentLabel` (`widgets/opponent_label.dart`)
  используется во всех трёх местах (`squad_field.dart:981`, `squad_rows.dart:214`,
  `player_panel_sheet.dart:478`), второй копии `Semantics`+`ExcludeSemantics`+плашки нет.
  `RoundOpponents.of` корректно берёт сложность со СТОРОНЫ клуба (`home_difficulty` →
  сопернику-гостю кладётся в список хозяина), не перепутаны `home`/`away`.
- **`IsAuthenticated`-эндпоинты и `protected_paths.dart`.** `rounds/{n}/summary/` присутствует и
  в `_protectedPaths` (`core/auth/protected_paths.dart:32`), и в тесте
  (`protected_paths_test.dart:18`) — грабля этапа 3 (401 всем) на финале не воспроизводится.
  Сверка со всеми `permission_classes = (IsAuthenticated,)` в `apps/fantasy/views.py` — расхождений
  нет.
- **§11.** Пороги FDR и цветовые зоны — только в БД (`FixtureDifficultyLevel`,
  `setup_fixture_difficulty.py` — идемпотентный seed, дальше правится админкой, миграция
  `0005_fixturedifficultylevel.py` схемная, без данных). Правила начисления очков этой неделей не
  тронуты. Валидация состава осталась на бэкенде (клиентские проверки — тот же `squad_draft`,
  что и раньше, предупреждение, не источник истины). `docs/openapi.yaml` и Dart-модели
  (`round_summary.dart`, `fixture_difficulty_level.dart`, `round_fixture.dart` с
  `home_difficulty`/`away_difficulty`) перегенерированы в тех же коммитах, что и сериализаторы
  (`81f9ed9`, `a613579`).
- **Роутинг — один путь на экран.** `/fantasy` → дом, `/fantasy/team`, `/fantasy/points[/:team]`,
  `/fantasy/transfers` — вложенные роуты без дублей; диплинк `qfl://fantasy/team` корректно
  разбирается `deepLinkLocation` в `/fantasy/team` (host съедает первый сегмент, ровно как
  описано в докстринге). Все шесть пушей о дедлайне обновлены на `qfl://fantasy/team`
  (`push_events.py`).
- **Заголовки экранов не задублированы.** `TeamHeader`, `TransfersHeader` и тройка на
  `home_screen.dart` собраны из общего `HeaderFact` с разным набором фактов — не три копии
  вёрстки, а три разных набора одного строительного блока.
- **Известный, осознанно отложенный дубль (не новый).** `FixtureDifficultyLevel` структурно
  повторяет `StandingZone` (диапазон мест, цвет, три имени) — замечено ещё pro-review этапа 4,
  осознанно оставлено без абстракции на двух примерах (докстринг модели сам называет условие
  выноса — третий такой справочник). На финале это не ухудшилось и не размножилось, обозначаю
  как открытый долг, не как новую находку.
- **Стенд-скрипты (этап 5).** `stand_calendar.shift_details` отдельно сдвигает протоколы матчей
  (`apply_match_details`) — фикс дефекта, найденного pro-review этапа 5 («весь календарь одной
  дельтой», а протокол уезжал мимо сдвига), на месте и работает по коду. Дубль дат в
  `seed_mock.py._provider` (`load_fixtures()` вызывается дважды — в `handle()` и в `_provider()`)
  — не баг, обе загрузки детерминированы из одного и того же JSON, но лишняя работа; не поднимаю
  выше nit, чинить не обязательно.

## Вердикт

**Approve with comments.** Задача целиком реализована по плану, ключевые контракты (единая
формула цены, единый источник итога тура, единая точка отрисовки соперника, права API) держат
инвариант «один источник — три экрана» без расхождений, которого неделя и добивалась. Единственная
находка — дублированная лестница «заморозка по дедлайну» между `fantasy_screen.dart` и
`transfers_screen.dart` (Major, DRY, без риска для прод-поведения прямо сейчас, но риск разъезда
при следующей правке). Мержить можно, дубль стоит убрать этим же PR или сразу следующим мелким.

**Что проверено:** полный диф `ae0c152..HEAD` (101 файл) прочитан по изменённым mobile/backend
файлам целиком (не только хунками); прицельно — `TransferPreview`/`affordableProvider`/
`TransferDiff`, `rounds.py`/`RoundSummaryView`/сериализаторы, `OpponentLabel`/`RoundOpponents`,
`protected_paths.dart` + тест, роутер/диплинки/пуши, FDR-модель/команда/сериализатор/админка,
`stand_calendar.py`/`seed_mock.py`. Не перепроверялись: ranger команд ruff/mypy/pytest/flutter
(приняты по прогону оркестратора), рантайм на эмуляторе/iOS (принят по user-review этапов и
прогону сценариев).
