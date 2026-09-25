# QFL-W12 — этап 4 «Фазы рейтинга» — pro-review

База сравнения: `git diff 9d4a60d` + untracked (этап не закоммичен).

## Сводка

- 🔴 Critical: 0
- 🟠 Major: 0
- 🟡 Minor: 1
- ⚪ Nit: 1

## Находки

[🟡 Minor] `backend/apps/fantasy/models.py:FantasyPhase.clean()` (около строки 285) — нет проверки пересечения фаз одной серии.
  Проблема: `clean()` проверяет только «своя серия» и «границы не переставлены», но не запрещает завести вторую фазу, чьё окно дедлайнов пересекается с уже существующей (например, «Қазан»: туры 23–26 и «Қараша»: туры 25–27 в той же серии). Поскольку окно дедлайнов — единственный источник правды принадлежности тура фазе, пересекающиеся фазы дадут два разных «начавшихся» варианта таблицы для одного и того же тура, и `phases_of`/`phase_of` не отличат этот случай от корректного.
  Фикс: в `clean()` добавить проверку на пересечение с соседними `FantasyPhase` той же серии (по `first_round.deadline_at`/`last_round.deadline_at`), аналогично проверке границ, — либо явно задокументировать (и написать тест), что пересечение — ответственность администратора и продукт с этим мирится. Не блокер: `setup_fantasy_phases` пересечений не создаёт по построению (группировка по месяцам), риск только при ручной правке в админке.

[⚪ Nit] `backend/apps/fantasy/admin.py:FantasyPhaseAdmin` — выпадающие списки `first_round`/`last_round` не отфильтрованы по выбранной `series`, полагаются целиком на `clean()` при сохранении. Не блокер (тот же паттерн допустим и в других формах проекта), но `formfield_for_foreignkey`, сузивший список турами нужной серии, снял бы саму возможность ошибки на вводе, а не только ловил бы её после.

## Адверсариально перепроверено и не подтвердилось

- Фильтр `?phase=` действительно сужает ВСЕ три колонки (`total`, `round_points`, `previous_place`) — `_scored_total` единая функция для суммы и для точки отсечения `_previous_place`; воспроизведено тестом `test_round_points_and_place_change_are_counted_inside_the_phase`.
- Границы фазы везде считаются по дедлайну, не по номеру тура: `phases_of` (Exists с `OuterRef`), `_last_scored_round`/`_previous_scored_round`/`_scored_total` (все через `phase.window`/`deadline_at__range`), `setup_fantasy_phases.planned_phases` (группировка по месяцу локального дедлайна). Грепом по `round__round` в изменённых файлах ничего не найдено — только два предсуществующих непричастных места (`ownership.py`, `transfers.py`), не относящихся к этапу.
- «Фаза началась» = есть тур `PLAYED_STATUSES` с итогами внутри окна, а не «прошёл дедлайн» — проверено тестом `test_phase_without_a_played_round_is_not_offered_and_not_found` с турами, у которых итог уже есть, но дедлайн ещё впереди.
- Докстрока модуля `leagues.py` по-прежнему перечисляет ЧЕТЫРЕ места правила «1, 1, 3» — пятое не появилось; `standings()`/`_previous_place` продолжают переиспользовать существующий `Rank()`, отдельного места ранжирования этап не добавил.
- `round_strip.dart` — публичный API (`rounds`, `selected`, `onSelected: ValueChanged<int>`) не изменился, три существующих потребителя (`matches_screen.dart`, `points_screen.dart`, `club_battle_screen.dart`) не тронуты этим дифом и продолжают компилироваться и работать без изменений — виджет стал тонкой обёрткой над `ChipStrip`, поведение (прокрутка к выбранному через `Scrollable.ensureVisible`, построение чипов не лениво) сохранено.
- `mobile/test/support/fixtures.dart` — общий `fantasySeries()`/`fantasyPhase()` действительно устранил дублирование карточки серии в семи файлах тестов; расхождений между копиями (побайтово через дифф) не найдено.
- Дублирования с инвентарём предыдущих этапов (`battle.py`, `ClubBattle*`) не найдено — новые символы (`ChipStrip`, `PhaseSwitch`, `phases_of`, `phase_of`, `_scored_total`, `_played_rounds`) не пересекаются по имени и назначению.

## Что проверено

- Полное чтение изменённых/untracked файлов: `leagues.py`, `models.py`, `serializers.py`, `views.py`, `admin.py`, `setup_fantasy_phases.py`, `migrations/0016_fantasyphase.py`, `test_fantasy_phases.py`, `chip_strip.dart`, `round_strip.dart`, `phase_switch.dart`, `league_screen.dart`, `leagues_providers.dart`, `leagues_repository.dart`, `fixtures.dart`, ARB-файлы трёх языков, `openapi.yaml`, `v1_client.dart`/`export.dart`/`fantasy_series.dart`.
- Прогнано и зелено: `ruff check` + `ruff format --check` (изменённые backend-файлы), `mypy .` (0 ошибок), `pytest tests/test_fantasy_phases.py` (10/10), `pytest -k fantasy` (весь пакет, без регрессий), `makemigrations --check --dry-run` (нет расхождений), `flutter analyze` (0 issues), `flutter test` по затронутым директориям (124 passed, один некритичный hit-test warning в `player_pick_test.dart`, не связанный с этим этапом).
- Специфика ТЗ проверена явно: границы-по-дедлайну везде без остатка «по номеру», сужение всех трёх колонок таблицы, «началась» = есть сыгранный тур с итогами, неизменность трёх потребителей `round_strip.dart`, общий строитель фикстур.

## Вердикт

**Approve.** Реализация корректно и последовательно проводит решение kickoff (границы по дедлайну, не по номеру тура) через весь стек — модель, сервис, вьюху, наполняющую команду и тесты; все команды baseline проекта зелёные. Единственная находка (minor) — отсутствие проверки пересечения фаз в `clean()` — не блокер и не входит в критерии приёмки этапа, но стоит либо закрыть тестом/валидацией, либо явно принять как компромисс в журнале STAGES.md.
