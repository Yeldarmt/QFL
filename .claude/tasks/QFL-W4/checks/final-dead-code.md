# Dead code — QFL-W4, финальная проверка всей ветки

База сравнения: `git diff 135c234..HEAD` (8 коммитов, шесть этапов), рабочее дерево чистое.
Прогоны по этапам уже закрыли диф каждого отдельного коммита
(`.claude/tasks/QFL-W4/checks/stage-{3,4,5,6}-dead-code.md`; этапы 1–2 дед-код отдельно не
прогонялись). Здесь — то, что видно только на пересечении этапов: символы, пережившие
переезд между модулями, поля/константы «под будущее», не подобранные ни одним из шести
этапов, и связки capabilities → движок.

## Итог

**1 удалить / 0 под вопросом.**

## Найдено — удалить

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `FantasySeries.rounds_total` (property) | `backend/apps/fantasy/models.py:63–66` | Заведена на этапе 1 с докстрингом «От этого зависит доступность Wildcard (§4.1)» — то есть под конкретного будущего потребителя. Этот потребитель появился на этапе 5 (`transfers.py`) и реализован **другой** формулой: `FantasyRound.objects.filter(series=series).count() >= WILDCARD_MIN_ROUNDS`, а не `end_round − start_round + 1`. Решение прямо запротоколировано в `STAGES.md` (kickoff этапа 5, 2026-08-30): «доступность Wildcard считается по числу фактически созданных туров серии, а не по `end_round − start_round + 1`» — расписание серии пропускает туры, уже идущие на момент её старта. Формула, которую вычисляет `rounds_total`, для назначенной ей задачи оказалась неверной, и другого потребителя у неё не появилось ни на одном из шести этапов | `grep -rn "rounds_total"` по всему репозиторию (backend, mobile, docs, `.claude/`) — единственное **производственное** обращение к свойству модели отсутствует; есть омоним `apps.matches.services.rounds_total(season)` — не связанная функция другого приложения, экспортируемая через `/config/` и используемая mobile (`config.dart`, тесты) — не путать. Обращение к `FantasySeries.rounds_total` ровно одно: `backend/tests/test_fantasy_models.py:98`, тест самого свойства. В `admin.py` (`FantasySeriesAdmin.list_display`) не используется — там `start_round`/`end_round` напрямую. В `transfers.py`, `schedule.py`, `recalculation.py` — нигде. `ruff`/`mypy --strict` это не ловят (публичный property модели, class-level атрибут доступа не через F401/F841) | Высокая |

Правка тривиальна: удалить property и её единственный тест, либо (если сохраняется как
общая характеристика серии для будущего экрана) переписать докстринг так, чтобы он не
утверждал устаревшую связь с Wildcard, и явно пометить, что решение о доступности Wildcard
живёт в `transfers.py`.

## Проверено пунктами из задания — не осиротело

- **`RuleCode.SECOND_YELLOW`** (`backend/apps/providers/capabilities.py`, добавлен этой
  веткой вместе с `RULE_REQUIREMENTS[RuleCode.SECOND_YELLOW]`) — читается движком:
  `apps/fantasy/rules.py:75` (`RULE_ORDER`), `apps/fantasy/scoring.py:54`
  (`MatchEvent.EventType.SECOND_YELLOW: RuleCode.SECOND_YELLOW`), покрыт
  `test_providers.py::test_every_scoring_rule_of_the_spec_has_a_code`. Сам
  `MatchEvent.EventType.SECOND_YELLOW` — не часть дифа этой ветки (в `backend/apps/matches/`
  нет изменений между `135c234` и `HEAD`), существовал до недели 4.
- **Все остальные ключи `RuleCode`/`RULE_REQUIREMENTS`** (`APPEARANCE` … `OWN_GOAL`) и все
  шесть флагов `ProviderCapabilities` — каждый читается либо в `RULE_ORDER`
  (`apps/fantasy/rules.py`), либо в `RULE_REQUIREMENTS`, либо напрямую в
  `apps/fantasy/scoring.py`, `tests/test_providers.py`, `tests/test_fantasy_models.py`.
  `active_rule_codes`/`inactive_rule_codes` вызываются из `rules.required_rules()` и
  `rules.forbidden_rules()`, обе — из `validate_rules()`, вызываемой из
  `ScoringRules.clean()`. Ни одного «объявлено, но не читается движком» — grep по каждому
  символу в `backend/apps` и `backend/tests`.
- **`scoring.series_positions`** — переезд трёх копий формулы позиции (этап 4) прошёл
  чисто: единственное определение (`scoring.py:267`), три вызывающих —
  `scoring.round_awards`, `recalculation._team_scores` (через
  `recalculation.py:209`), `lineup.set_squad`/`effective_squad` (`lineup.py:216`),
  `transfers.diff_positions` (`transfers.py:278`). Второй копии запроса
  `PlayerPrice.objects.filter(series_id=...).values_list(...)` в репозитории не осталось —
  `grep -rn "PlayerPrice.objects.filter"` даёт одно совпадение.
- **`FantasyRound.assert_open` / `RoundLockedError`** (переезд из `lineup.py` на этапе 5) —
  докстринг `tasks.lock_fantasy_round`, помеченный «под вопросом» в
  `stage-5-dead-code.md` как стале-ссылка на старое имя `assert_round_open`, на финальном
  состоянии ветки уже исправлен: `tasks.py:75` ссылается на `` `FantasyRound.assert_open` ``
  — не открытый хвост, закрыт до PR.
- **`tasks.recalculate_round_points`** — на этапе 3 был помечен «под вопросом» (Celery-задача
  объявлена, но без вызывающей стороны). На финальном состоянии ветки вызывающая сторона
  появилась этапом позже, чем ожидалось при разработке: `admin.py:31,107`
  (`FantasyRoundAdmin.recalculate_rounds` → `recalculate_round_points.delay(round_id)`).
  Вопрос стадии 3 закрыт следующим этапом той же недели — не выносится сюда повторно.
- **`admin.py` докстринг `FantasyTeamAdmin`**, ссылающийся на `` `transfers.free_transfers_for` `` —
  символ существует (`transfers.py:185`), не переименован; отличается от соседнего
  `free_transfers_by_team` (тоже существует, `transfers.py:200`, для пакетного расчёта) —
  ссылка не стале, просто похожие имена двух разных публичных функций одного модуля.
- **`PlayerPrice.price_history`** — поле объявлено и нигде не читается/не пишется во всех
  шести этапах. Не новая находка: `STAGES.md`, раздел «Не включено в план», прямо называет
  это намеренным («поле и админка на этапе 1; выставление цен по статистике сезона делает
  администратор, динамическое ценообразование вне MVP») — см. список «ждёт неделю 5» ниже,
  не dead code.
- **`FantasyLeague`/`FantasyLeagueEntry`** целиком (модели, админка, миграция) — не
  используются никаким из шести этапов вне регистрации в `admin.py`, но это тоже прямо
  названный пункт «Не включено в план» (§4.4, наполнение и вступление по коду — неделя 5) —
  не dead code, см. список ниже.
- **`FantasyTeam.user`** — используется только тестовыми фабриками
  (`conftest.py::fantasy_team_factory`), реальная привязка к аккаунту — неделя 5 по тому же
  разделу STAGES.md.
- Полный `ruff check apps/fantasy apps/ingest apps/providers scripts tests` и
  `mypy .` (strict, 120 файлов) в контейнере `web` — чисто, unused imports/names/типы не
  всплыли нигде в дифе ветки.
- `pytest` — 338 тестов зелёные (табличное значение из журнала этапа 6, перепроверено).
- `makemigrations --check --dry-run` — без изменений: модели и миграции синхронны на
  финальном состоянии ветки.
- `docs/fantasy-rules.md`, `docs/fantasy-verification.md` — пути, команды и импортируемые
  символы уже сверены построчно на этапе 6 (`stage-6-dead-code.md`); после этапа 6 в ветке
  не было коммитов, трогающих код или эти файлы (только запись хеша в журнал) — повторная
  сверка не требуется, состояние то же.

## Под вопросом

Пунктов нет. Единственное сомнение этапа 3 (`recalculate_round_points` без вызывающей
стороны) снято следующим этапом той же недели и не пережило до финала.

## Осознанно оставлено

- `transfers.play_chip`, `transfers.cancel_chip`, `lineup.set_squad` — публичные точки входа
  без вызывающей стороны в production-коде этой недели, но заявленные в FEATURE-MAP/STAGES
  как API «на вырост» для эндпоинтов недели 5; покрыты тестами приёмки этапов, где заведены.
- `transfers.series_rounds`, `transfers.chip_of_round`, `transfers.free_transfers_by_team`,
  `transfers.price_transfers`, `lineup.formation_is_valid`, `EffectiveSquad`, `Substitution` и
  константы вида `STARTING_SIZE`/`GOALKEEPERS_ON_PITCH`/`MIN_DEFENDERS`/`MIN_FORWARDS`,
  `FREE_TRANSFERS_PER_ROUND`/`FREE_TRANSFERS_CAP`/`WILDCARD_MIN_ROUNDS` — внутренние
  строительные блоки модулей `transfers.py`/`lineup.py`, каждый вызывается минимум один раз
  соседней функцией внутри своего файла — не сироты.
- `backend/scripts/verify_fantasy_round.py` — собственная копия констант §4.2
  (`FULL_TIME`, `CLEAN_SHEET_FROM`, `RULE_*`, `POSITION_*` и т.д.): намеренный дубль,
  задокументированный докстрингом модуля — скрипт не импортирует проверяемый движок по
  конструкции DoD недели 2. Проверено этапом 6, состояние не изменилось.
- `apps.ingest.aggregation.live_events`/`conceded_while_on_pitch` — сделаны публичными этим
  дифом ради движка фэнтези, у обоих остаётся и прежний потребитель (сезонная статистика) —
  не дублирование, две разные формулы нужны разным видам наград (закрыто на этапе 3,
  перепроверено: оба вызывающих на месте на финальном состоянии).

## Ждёт неделю 5 (не находка, для ревьюера PR)

Из `.claude/tasks/QFL-W4/STAGES.md`, раздел «Не включено в план» — публичные символы этой
недели без вызывающей стороны в проде **по плану**, а не по ошибке:
- Эндпоинты фэнтези и валидация состава на API (`lineup.set_squad`, `transfers.play_chip`,
  `transfers.cancel_chip` останутся без HTTP-обвязки до недели 5).
- `FantasyTeam.user` и вся привязка к аккаунту — регистрация и JWT приходят неделей позже.
- `FantasyLeague`, `FantasyLeagueEntry` и наполнение лиг (§4.4) — модели заведены на этапе 1,
  вступление по коду и таблицы — неделя 5.
- `PlayerPrice.price_history` — динамическое ценообразование вне MVP.

## Что смотрел

- Полный `git diff 135c234..HEAD` постатейно (56 файлов) и `git diff --stat` для карты
  затронутых модулей.
- Все точки, названные в задании: `assert_round_open`/`RoundLockedError` (переезд этапа 5),
  `scoring.series_positions` (сборка этапа 4), публичные функции `apps/fantasy/{lineup,
  scoring,recalculation,transfers,schedule,tasks}.py` и `setup_fantasy_schedule.py`, поля
  моделей `apps/fantasy/models.py`, `docs/fantasy-rules.md`/`docs/fantasy-verification.md`,
  ключи `apps/providers/capabilities.py`.
- Диффы вспомогательных файлов вне `fantasy/`: `apps/ingest/{aggregation,mappers,alerts}.py`,
  `config/settings/base.py`, `.env.example`, `pyproject.toml` — все изменения аддитивны,
  ничего не заменяет прежний код так, чтобы что-то осиротело.
- Диф стадии 1→2 (`git diff 8f14a34..c1e5225`) отдельно, поскольку дед-код для этих этапов
  не прогонялся индивидуально — только добавления и расширения докстрингов, ничего не
  удалено и не заменено.
- `ruff check`, `mypy --strict`, `pytest`, `makemigrations --check --dry-run` в контейнере
  `web` — все четыре чисто/зелёные на финальном состоянии ветки.
- Четыре предыдущих отчёта `stage-{3,4,5,6}-dead-code.md` — сверено, что их «под вопросом»
  закрыты или остаются в силе на финале (закрыт один: `recalculate_round_points`).
