# Dead code — QFL-W10, финальная проверка перед PR

База сравнения: `git diff $(git merge-base main HEAD)...HEAD` = `git diff e2ddc2a...HEAD`
(96 файлов, +7348/-722), ветка `feature/QFL-W10-fpl-squad-screen`.
Контексты: backend (этапы 1–2) + mobile (этапы 3–5) + оба (этап 6).

Область: сумма всех шести этапов — то, что не смотрел ни один поэтапный dead-code-отчёт
(`stage-{2,3,4,5}-dead-code.md`), а именно потребление добавлений одного этапа в следующих и
финальное состояние файлов, изменявшихся несколькими этапами подряд (`squad_field.dart`,
`fantasy_screen.dart`, `my_team_providers.dart`, ARB).

## Итог: **0 удалить / 0 под вопросом.**

Главный кандидат по плану («полоса действий `SquadSelectionBar`, ключ `fantasyPlayerSelected`»)
подтверждён как чисто убранный, а не осиротевший: файл, оба call-сайта и ARB-ключ во всех трёх
локалях исчезли одним диффом этапа 4, хвостов не осталось.

## Проверено

| # | Что | Где | Почему могло осиротеть | Как проверено | Уверенность |
|---|-----|-----|------------------------|----------------|-------------|
| 1 | `SquadSelectionBar` (класс и файл) | `mobile/lib/features/fantasy/widgets/squad_selection_bar.dart` (удалён этапом 4) | Замена панелью игрока — главный кандидат по плану | `grep -rn "SquadSelectionBar\|squad_selection_bar" mobile/` по всей ветке (не только диф этапа 4) — 0 хитов; импорт в `fantasy_screen.dart` и ссылка в `squad_edit_test.dart` убраны тем же коммитом | высокая |
| 2 | ARB-ключ `fantasyPlayerSelected` | `app_{kk,ru,en}.arb` (все три) | Строка полосы действий, заменённой панелью | `git diff e2ddc2a...HEAD` по всем трём ARB: ключ есть только в `-` строках диффа (реально удалён, не переименован); `grep -rn "fantasyPlayerSelected" mobile/` по всей ветке — 0 хитов, включая сгенерированные `app_l10n_*.dart` | высокая |
| 3 | `SquadEditing.onTap` | `mobile/lib/features/fantasy/widgets/squad_field.dart` | Тап переехал с `SquadEditing` на новый `SquadField.onPlayer` (этап 4) | `grep -n "class SquadEditing" -A 15` — поля только `selectedId`/`canSwap`/`onSwap`, `onTap` в определении нет; `grep -rn "SquadEditing(" mobile/lib mobile/test` — 2 хита (определение + один конструктор в `fantasy_screen.dart:241`), ни один не передаёт `onTap` | высокая |
| 4 | `_onTap(int playerId)` (старый метод `_TeamState`) | `fantasy_screen.dart` | Заменён на `_onPlayer(SquadPlayer)` + `_openPanel` (этап 4) | Прочитан диф целиком: старый метод и его сигнатура отсутствуют в финальном файле, единственный вызывающий (`SquadEditing.onTap`) убран тем же диффом — не может остаться недостижимым, потому что убран вместе со своим единственным call-сайтом | высокая |
| 5 | `squadRow(...)` в `mobile/test/support/fixtures.dart` — «под вопросом» из `stage-3-dead-code.md` (на момент этапа 3 имел 0 вызывающих кроме своего определения) | `fixtures.dart` + 8 тестовых файлов | Этап 3 добавил билдер, ни один тест на него не переключился — открытый вопрос «черновик или задел на будущий этап» | `grep -rn "squadRow(" mobile/test mobile/lib` по финальному состоянию ветки — 7 хитов: определение + 6 живых вызывающих (`points_screen_test.dart`, `squad_edit_test.dart`, `my_team_test.dart`, `share_flow_test.dart`, `player_panel_test.dart`, `transfers_and_chips_test.dart`). Вопрос закрыт последующими этапами (4–5): билдер доразведён по тестам, а не забыт | высокая |
| 6 | `kitImageUrl` / `clubKitImagesEnabled` в Dart-моделях — этап 2 пометил «потребление вне области, следующий этап того же тикета» | `mobile/lib/api/models/{team,team_short,config}.dart` | Поля контракта без потребителя в UI на момент этапа 2 | `grep -rn "kitImageUrl\|clubKitImagesEnabled"` по финальному `mobile/lib` — читаются в `config_provider.dart` (гейт), `club_kit.dart`, `squad_field.dart:825`, `squad_rows.dart:161`, `squad_share_card.dart:69`. Обещание этапа 2 выполнено, поля не остались непотреблёнными | высокая |
| 7 | ARB-ключ `fantasyBenchOrderSemantics` — числится и в удалённых, и в добавленных строках диффа | `app_{kk,ru,en}.arb` | Похоже на удаление при поверхностном grep по `^-` | Ключ переставлен по файлу (переезд секции), не удалён: присутствует в финальном ARB всех трёх локалей и используется в двух местах — `squad_field.dart:858`, `squad_rows.dart:257` (второе появилось этапом 5, после переезда подписи в `SquadRows`) | высокая |
| 8 | Недостижимые ветки в местах, изменённых больше чем одним этапом (`_FilledSlot`, `SquadField.build`, `_TeamState.build`, `my_team_providers.dart`) | `squad_field.dart`, `fantasy_screen.dart` | Несколько последовательных правок одного места — риск, что более ранняя ветка «всегда выигрывает» | Диф каждого файла целиком прочитан от `e2ddc2a` до HEAD (не только последний этап); все новые ветки (`mode == SquadViewMode.list`, `round != null && assembly == null && !layout.isEmpty`, `selected == null` в `_onPlayer`) взаимоисключающие и достижимые; подтверждено также прогоном `flutter test` (611 passed, 1 skipped — нет упавших сценариев, которые указывали бы на выигрывающую раньше ветку) | высокая |
| 9 | Management-команда `setup_team_short_names` (новая, backend) | `backend/apps/catalog/management/commands/setup_team_short_names.py` | Новый файл без явного вызова из Makefile — похоже на неподключённый черновик | `grep -rn "setup_team_short_names"` — вызывается из `seed_mock.py:61` (`call_command`), покрыт `test_catalog_team_short_names.py` (74 строки, новый тестовый файл этого же дифа), задокументирован в `TEST-PLAN.md`. Живая — просто не нуждается в отдельной Makefile-цели по своей природе (одноразовая команда внутри `seed-mock`) | высокая |
| 10 | Makefile: `KIT_SOURCE`, цель `seed-kit-images` | `Makefile` | Новая переменная/цель без явного потребителя | `git diff` подтверждает аддитивность (не заменяет существующую цель); `seed-kit-images` вызывает `seed_team_kit_images --source $(KIT_SOURCE)` — команда живая (см. `stage-2-dead-code.md` пункт 6), добавлена в `.PHONY` | высокая |

## Статические/динамические прогоны (по всей ветке, не по этапу)

- `flutter analyze` в `mobile/` — «No issues found!» (0 замечаний; не ловит неиспользуемые публичные top-level символы, отдельно проверены грепом).
- `flutter test` в `mobile/` — **611 passed, 1 skipped** (baseline `main` — 571 passed, 1 skipped; прирост согласуется с новыми тестами шести этапов, ни одного провала).
- Backend-тесты/lint/mypy не перегонялись в этом финальном проходе повторно — они уже прогонялись и подтверждались построчно на каждом backend-этапе (`stage-1-pro-review.md`: ruff 218/0, mypy 0, pytest 17 passed на `test_fantasy_series_api.py`; `stage-2-dead-code.md`: аналогично для этапа 2); диф backend с этапа 2 по этап 6 не менялся.

## Под вопросом

Пусто. Единственный перенесённый из этапных отчётов открытый пункт (`squadRow` в
`fixtures.dart`, `stage-3-dead-code.md`) закрыт последующими этапами — см. пункт 5 таблицы
выше.

## Осознанно оставлено

- **`PlayerAvatar`** (`mobile/lib/core/widgets/player_avatar.dart`) — ушёл из карточки поля
  (этап 3), но остаётся публичным виджетом с живыми вызывающими вне скоупа этой задачи:
  `features/catalog/widgets/squad_list.dart`, `features/catalog/player_screen.dart`,
  `features/fantasy/widgets/player_picker_sheet.dart` (плюс свой тест). Публичный API виджета,
  не сирота (см. `stage-3-dead-code.md`).
- **`PositionRow`** (`squad_field.dart`) — похож на новый `PositionLabel`, но это отдельная
  живая ветка для экрана СБОРА состава (`assembly_field.dart`), вне скоупа этой задачи (см.
  `stage-5-dead-code.md`).
- **`SquadPlayer.player.photoUrlAvatar` / `PlayerShort.photoUrlAvatar`** — поле контракта
  (генерируемая модель, часть OpenAPI), из карточки поля больше не читается, но остаётся
  частью публичного API, используемого `PlayerAvatar`. Удаление поля контракта — не в объёме
  этой задачи.
- **`player_picker_sheet.dart` (`_Header`, `_Filters`, `_ClubFilter`, `_SortFilter`,
  `_PlayerRow`, `_MissesRound`)** — файл похудел на ~170 строк (вынос `PlayerFacts` в этап 4),
  но эти приватные классы не входят в удалённые/заменённые куски дифа и не анализировались —
  вне области задачи (не тронуты этим тикетом ни разу за шесть этапов).
- **Поля `kitImageUrl`/`clubKitImagesEnabled` (Dart-модели, этап 2 → потребитель этап 3/5)** —
  не «осознанно оставлено» в смысле мёртвого кода, а подтверждённое сквозное потребление;
  упомянуто здесь для прослеживаемости обещания из `stage-2-dead-code.md`.
- **Упоминания `SquadSelectionBar`/`fantasyPlayerSelected` в архивных отчётах
  `.claude/tasks/QFL-W9/checks/*` и в самих файлах `.claude/tasks/QFL-W10/checks/stage-*.md`** —
  документируют состояние кода на момент своего прогона, задним числом не редактируются и не
  считаются мёртвым кодом репозитория.

## Что не проверялось (вне области)

- Пре-существующий код `player_picker_sheet.dart`, не задетый удалением/заменой в этом дифе
  (см. выше) — по методичке не наша добыча.
- Backend lint/mypy/pytest не перезапускались физически в этом финальном проходе (нет
  изменений backend-диффа с этапа 2) — использованы зафиксированные в `stage-1`/`stage-2`
  отчётах результаты as-is.
