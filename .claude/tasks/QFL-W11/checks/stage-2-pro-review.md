# pro-review — QFL-W11, этап 2 «Сводка тура — среднее и максимум»

> Записано оркестратором со слов чекера: субагент сообщил, что сохранил отчёт по этому пути,
> но файла не создал (проверено `find` сразу после прогона). Ниже — его итоговый отчёт
> дословно, без дополнений. Сам диф чекер читал в своём контексте.

Дата: 2026-09-23
Область: `d95d992` → рабочее дерево (этап не закоммичен на момент прогона).

Проверено: `backend/apps/fantasy/{rounds.py (новый),views.py,serializers.py,urls.py}`,
`backend/tests/test_fantasy_round_summary.py` (новый), `docs/openapi.yaml`,
`mobile/lib/api/{clients/v1_client.dart,export.dart}` (генерат — не ревьюился по содержимому,
только консистентность с OpenAPI), `mobile/lib/features/fantasy/points_screen.dart`,
`mobile/lib/features/share/widgets/share_card.dart`, переименование
`round_summary.dart` → `round_total_card.dart`, `.claude/tasks/QFL-W11/STAGES.md`.
Каждый файл прочитан целиком.

## Вердикт: Approve

Сводка по severity: 🔴 0 · 🟠 0 · 🟡 0 · ⚪ 0 — находок нет.

## Что подтверждено адверсариально

- Агрегат живёт модулем предметной области `apps/fantasy/rounds.py` (`summary_of`), вьюха
  (`RoundSummaryView`, `views.py:388`) только вызывает сервис и сериализует — бизнес-логики во
  вьюхе нет, директория `services/` не заведена (§11 соблюдён).
- **Второй формулы итога нет:** `average`/`highest` считаются `Sum` и `order_by("-total", …)`
  по `FantasyRoundScore.total` — тому же единственному числу, которое читают `leagues.py` и
  `teams.py`. Сверено грепом по `rank`/`order_by` во всех модулях fantasy: переиспользуется
  хранимое поле `rank` (пишет `recalculation._write_scores`), а не пересчитывается заново.
  Дублей с `teams.py`, `leagues.py`, `series.py`, `recalculation.py` не найдено.
- Дом контракта: пустая выборка → `average`/`highest`/`highest_team` = `null`, не 0
  (`test_round_without_results_says_so_instead_of_zero`). Одна команда → среднее = максимум =
  её итог. Команда без строки итога не тянет среднее вниз — отдельный тест.
- Фиксированное число запросов при 1 и 51 команде — тест на `CaptureQueriesContext` сравнивает
  разницу, а не абсолютное число, то есть устойчив к правкам соседнего кода.
- Округление half-up через `Decimal`, а не `float`/банковское — тест 42,5 → 43.
- Равный максимум разводится детерминированно (`rank`, затем `pk`) — тест на повторных вызовах.
- Штраф за трансферы и ручная корректировка входят в среднее (материал — `total`, не `points`).
- Доступ `IsAuthenticated` + поиск команды через `team_services.team_of`, а не `own_team`:
  посетитель без команды получает 200 с `my_total: null`, а не 404. Решение задокументировано
  и в докстроке, и в STAGES.md.
- Схема и Dart-клиент реально перегенерированы в этом же дифе: путь, `RoundSummary` в
  `components.schemas`, `v1FantasyRoundsSummaryRetrieve` в `v1_client.dart`, экспорт модели в
  `export.dart` — всё синхронно с сериализатором и вьюхой.
- Переименование `round_summary.dart` → `round_total_card.dart` — не рефакторинг ради
  рефакторинга, а разрешение конфликта имён с генерируемой моделью `RoundSummary`
  (`ambiguous_import` в `flutter analyze`); функциональных изменений в файле нет, только имя
  класса. Сверка с добавленным этапом 1 (`transfers_screen.dart`, `transfer_diff.dart`,
  `header_fact.dart` и прочие) — дублей нет, эти файлы этап не трогал.
- Прогнано вживую в контейнере `web`: `ruff check` и `ruff format --check` — чисто на
  изменённых файлах; `mypy` (strict) — 0 ошибок на изменённых файлах;
  `pytest tests/test_fantasy_round_summary.py` — 11/11; `pytest -k test_api_auth_contract` —
  11/11 (подтверждает, что параметризованный auth-тест сам закрыл новый путь проверкой 401).
- `round`-параметр (затенение встроенного имени), `# type: ignore[arg-type]` на `request.user`,
  приём `_round_by_number` — всё повторяет уже принятые в репозитории конвенции
  (`RoundPointsView`), новыми запахами не являются.

## Не проверялось

- Содержимое сгенерированных файлов построчно (`round_summary.dart`, тело `v1_client.dart`,
  `openapi.yaml`) — генерат, сверена только согласованность контракта.
- Полный прогон 962-тестового сьюта (чекер ограничился точечными) и whole-branch ревью всего
  тикета — вне области этапа. Полный сьют прогнан оркестратором отдельно: 962 passed.
