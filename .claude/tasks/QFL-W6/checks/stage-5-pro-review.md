# pro-review — QFL-W6, этап 5 «Выбор игроков, трансферы, фишки»

База сравнения: `git diff d1b5cb1` + untracked (`git status --short`).
Рубрики: A) `CLAUDE.md` (§11 ТЗ, конвенции Python/Dart), B) senior best practices —
проектного `.claude/skills/pro-review/SKILL.md` в репозитории нет.

## Сводка по severity
- 🔴 critical: 0
- 🟠 major: 0
- 🟡 minor: 0
- ⚪ nit: 1

## Находки
- ⚪ nit — `mobile/lib/l10n/arb/app_ru.arb:302,312` (`fantasyTransfersMade`, `fantasyTransferCost`): ICU-плюрал для `ru` задаёт только `one/few/other`, без `many` — Intl упадёт на `other` для чисел вида 8, 12, 16, 20 (категория CLDR `many`). Численно проверено: `other`-текст («очков»/«трансферов») для этих чисел совпадает с грамматически верной формой, поэтому видимого дефекта нет и сейчас, но совпадение случайное (для нецелых чисел `other` означало бы другую форму) и хрупкое при будущей правке строки. Фикс: добавить явный клоз `many{...}` с тем же текстом, что и `other`, чтобы не полагаться на совпадение.

## Что проверено
- Прочитаны целиком все изменённые/новые файлы диффа этапа: backend (`serializers.py`, `teams.py`, `test_fantasy_my_team_api.py`, `docs/openapi.yaml`) и mobile (`squad_assembly.dart`, `price_catalog.dart`, `pick_refusal_label.dart`, `transfer_preview.dart`, `price_list_repository.dart`, `price_list_providers.dart`, `squad_assembly_providers.dart`, `squad_summary_providers.dart`, `squad_draft.dart`, `squad_draft_providers.dart`, `fantasy_screen.dart`, `my_team_providers.dart`, `my_team_repository.dart`, `squad_field.dart`, `squad_selection_bar.dart`, `team_header.dart`, `positions.dart`, `assembly_field.dart`, `chips_sheet.dart`, `player_picker_sheet.dart`, все новые/изменённые тесты, три ARB).
- Адверсариально перепроверены рискованные места: мутация `draft.playerIds..remove(replacing)` (getter вычисляемый, безопасно), формула `TransferPreview` построчно сверена с бэкендовой `price_transfers`/`_accumulate` (числа совпадают на всех кейсах: обычный трансфер, Wildcard, сбор команды, «туда-обратно», превышение потолка бесплатных), константы-дубли §4.1 (`maxPlayersPerClub=3` ⟷ `MAX_PLAYERS_PER_CLUB`, `transferPenalty=4` ⟷ `TRANSFER_PENALTY`, `squadScheme`/`squadSize` — переиспользованы, не продублированы), безопасность `Position.fromJson` при `$unknown` (`json` null — guard есть), корректность `$valuesDefined` для `ChipEnum` в `chips_sheet.dart`.
- Дедуп по инвентарю этапов 1–4b: новые файлы не пересекаются с перечисленными экспортами (`Money`, `SquadDraft`, `MyTeamRepository`, `UnsavedChanges`, `AccountGuard` и т.д.) — только легитимный реюз через импорт/вызов. Общий `PositionRow`/`SquadSlot` вынесен из `SquadField` и переиспользован `AssemblyField` вместо копирования вёрстки линии поля.
- Рефакторинг `SquadDraft.replace`, `SquadAssembly`, `refuseToPick` — правило §4.1 применяется в одном месте (модель, не виджет), как того требует §11.
- ARB: все три локали (`kk/ru/en`) заполнены для новых ключей; `arb_completeness_test.dart` учитывает новые исключения (`fantasyTransferSummary`, `fantasyChipWildcard`) обоснованно.
- Команды прогнаны вживую (не только предположительно):
  - `flutter analyze` — 0 issues.
  - `flutter test` (весь mobile) — все зелёные, 1 skip (как в baseline).
  - `flutter test test/features/fantasy/*` — 93/93 passed, включая все новые файлы (`squad_assembly_test.dart`, `transfer_preview_test.dart`, `player_pick_test.dart`, `transfers_and_chips_test.dart`).
  - `docker compose exec web pytest tests/test_fantasy_my_team_api.py` — 23/23 passed.
  - `docker compose exec web pytest` (полный набор) — все зелёные.
  - `docker compose exec web ruff check` и `mypy` на изменённых backend-файлах — чисто.
- Контракт: `transfer_baseline` аддитивное поле, `/api/v1` не сломан, `docs/openapi.yaml` и `mobile/lib/api/models/my_team.dart` синхронны (сгенерированный файл не трогали руками) — сверка не входит в задачу ревью по условию промпта, только формально проверено на соответствие.
- Backend-докстроки объясняют выбор `transfer_baseline` vs `free_transfers` (не дублируют друг друга, разное назначение) — соответствует §11 (источник истины — бэкенд, тест сверяет клиентскую формулу с реальным ответом `PUT`).

## Вердикт
**Approve.**
