# Pro-review — QFL-W8, этап 6 «Карточка игрока в шите выбора»

База сравнения: `git diff 219c294` + 4 неотслеженных файла (`availability_origin_enum.dart`,
`availability_status_enum.dart`, `form_sparkline.dart`, `test/support/picker.dart`).

Проектный `.claude/skills/pro-review/SKILL.md` в репозитории отсутствует — ревью велось по
рубрике A (`CLAUDE.md` этого репо) и рубрике B (senior best practices).

## Сводка по severity
- 🔴 critical: 0
- 🟠 major: 0
- 🟡 minor: 0
- ⚪ nit: 2

## Находки
- ⚪ nit — `mobile/lib/features/fantasy/widgets/player_picker_sheet.dart:154` (`itemBuilder`) — `_PlayerRow` в `ListView.builder` создаётся без `key:`, хотя это теперь `StatefulWidget` с собственным `_expanded`. Сегодня это не баг: смена сортировки/фильтра меняет аргумент `pricesProvider(_filter)`, `switch` на секунду уходит в ветку `AsyncLoading` (`CircularProgressIndicator`), весь `ListView.builder` размонтируется и состояние `_expanded` сбрасывается у всех строк одинаково — проверено эмпирически временным виджет-тестом (открыть карточку игрока 1 → сменить сортировку на ответе с другим порядком → развёрнутых строк не остаётся ни у кого, никакая чужая карточка не подхватывает открытое состояние). Риск живой только на будущее: если экран получит «мягкое» обновление списка без ухода в `AsyncLoading` (например, `keepPrevious`/`copyWithPrevious` для устранения мигания при пересортировке), тот же код станет реальным багом «раскрылась не та карточка». Правка дешёвая уже сейчас — `key: ValueKey(price.player.id)` в вызове `_PlayerRow(...)`.
- ⚪ nit — `mobile/lib/core/l10n/enum_labels.dart` — правка вперемешку с чисто форматтерной перестройкой отступов во ВСЕХ существующих `switch`-выражениях файла (`MatchStatusLabel`, `PlayerPositionLabel`, `MatchEventLabel`, `FieldTypeLabel`, `TournamentKindLabel`, `ChipLabel`, `FantasyRoundStatusLabel` — ни одна из них логически не менялась в этом этапе). Диф этапа раздут неймингом-нейтральным шумом форматтера; функционально не опасно, но следующему ревьюеру придётся заново отделять реальную правку (новые `AvailabilityStatusLabel`/`AvailabilityOriginLabel` в хвосте файла) от переформатирования.

## Что проверено
Полный дифф прочитан файл-в-файл (не только хунки): backend (`availability.py`, `serializers.py`,
`config/schema.py`, `config/settings/base.py`, `docs/openapi.yaml` — контракт `status`/`origin`
из `CharField` в `ChoiceField` с именованными enum'ами, соответствует решению kickoff 1 и
существующей конвенции `ChoiceField` в этом же файле для `position`/`chip`/`kind`); mobile
(`player_picker_sheet.dart` целиком — строка, разворот, сортировки на 9 пунктов, `_MissesRound`,
`_Metrics`/`_Metric`, `_PlayerCard`; сверено с решениями kickoff этапа 6 1–7 — тап берёт игрока,
разворот кнопкой, форма числом в строке, плашка в шапке вместо прочерков, `note` не выводится,
фильтр пропуска не добавлен, 9 сортировок); новый `form_sparkline.dart` и `_Metric`/`_Metrics`
сверены на дубли с `reuse_baseline` (`points_line.dart`, `round_strip.dart`, `place_change.dart`,
`fact_row.dart`) — совпадений по назначению/layout нет, дублирования не найдено; сгенерированный
`mobile/lib/api/**` сверен со схемой (`docs/openapi.yaml`), расхождений нет; ARB на 3 языках —
переводы не скопированы, ключи полные. Прогнаны и зелёные: `ruff check`/`ruff format --check`,
`mypy .` (0 ошибок), `pytest` (весь backend, exit 0), `flutter analyze` (0 issues), `flutter test`
(весь mobile-набор, все зелёные + 1 skip, включая новые тесты этапа на очки/форму/владение/
пропуск/разворот/сортировку по форме). Гипотеза о реальном баге с потерей `key` у `_PlayerRow`
проверена адверсариально отдельным виджет-тестом и не подтвердилась как живой дефект (см. nit
выше) — отчёт её не завышает до major.

## Вердикт
**Approve.**
