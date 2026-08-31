# Pro-review — QFL-W5, этап 4 «Эндпоинты фэнтези — моя команда, состав, фишки, очки, прайс-лист»

База сравнения: `git diff 23126d9 -- backend/` (uncommitted, этап ещё не закоммичен).

## Прогон инструментов (в контейнере `web`)
- `ruff check . && ruff format --check .` — чисто.
- `mypy .` (strict) — `Success: no issues found in 153 source files`.
- `pytest -q` — все тесты зелёные (без failures/errors; после очистки зависшего процесса `pytest`, оставшегося от предыдущего прогона и державшего `test_qfl`).

## Находки

🔴 Critical: нет.

🟠 Major (1):
- `backend/apps/fantasy/views.py:52-57` (`active_series()`) — буквальный дубль guard-логики, уже написанной в `SeriesCurrentView.get()` (тот же файл, строки ~103-114, код не менялся этим этапом): оба места независимо проверяют `series_selectors.current_series() is None` и бросают `NotFound("Активной серии сейчас нет.", code="series_not_started")` с идентичным текстом и кодом. Это не унаследованный долг — `active_series()` заведена этим этапом и должна была заменить собой инлайн-проверку в `SeriesCurrentView`, а не повторить её. Риск: правка сообщения/кода в одном месте (например, при локализации отказа или смене критерия «активности» серии) не долетит до другого — ровно тот класс расхождений, который CLAUDE.md и этот скилл просят ловить.
  Фикс: `SeriesCurrentView.get` → `return Response(FantasySeriesSerializer(active_series()).data)`, убрать локальный `if series is None: raise NotFound(...)`.

🟡 Minor: нет (после адверсарной проверки несколько кандидатов отброшены — см. ниже).

⚪ Nit: нет.

## Отброшенные после адверсарной проверки
- «`@extend_schema(parameters=...)` на классе у `PlayerPriceListView` и `RoundPointsView`, а не на методе» — похоже на анти-паттерн, из-за которого в проекте уже есть тест `test_operations_declare_only_parameters_they_read` и `@extend_schema_view` в `matches/views.py`. Но там анти-паттерн — это утечка параметров списка в СОСЕДНИЕ действия одного вьюсета (`list` → `retrieve`/`live`/`rounds`). Оба класса этапа 4 — `generics.ListAPIView`/`views.APIView` с ровно одним HTTP-методом (`get`), соседних действий, которым не предназначенные параметры могли бы утечь, попросту нет. Функционально идентично декорированию метода. Не Major, выкинуто.
- «Гонка между `current_round()` (по статусу) и наступившим дедлайном» — уже осознанно описана в докстроках `series.py`/`models.py.assert_open`, и `assert_open()` в движке (`lineup.set_squad`, `transfers.play_chip/cancel_chip`) перепроверяет её на запись; конкретного сценария потери данных не строится.
- «Утечка приватных полей соперника (`budget_left`, `chips_used`) через `RoundPointsSerializer`» — сериализатор явно ограничен `TeamRefSerializer` (id, name) и не содержит этих полей; сценарий не подтверждается.

## Проверено
- Владение командой везде выводится из `request.user` (`own_team`), ни в путях, ни в телах `MyTeamSquadView`/`MyTeamChipView` идентификатора команды нет; тест `test_foreign_team_id_in_the_body_is_ignored` подтверждает, что лишний `team_id`/`team` в теле не действует.
- `permission_classes` явно выставлены на каждом классе (`AllowAny` — `SeriesCurrentView`, `PlayerPriceListView`; `IsAuthenticated` — `MyTeamView`, `MyTeamSquadView`, `MyTeamChipView`, `RoundPointsView`); тесты `test_my_team_paths_are_closed_to_anonymous` и `test_points_are_closed_to_anonymous` покрывают инвариант «забытый `IsAuthenticated`».
- Чужой состав/расшифровка в `RoundPointsView._requested_team` отдаётся только когда `fantasy_round.assert_open()` бросает `RoundLockedError` (дедлайн прошёл); до дедлайна — `PermissionDenied(code="squad_hidden")`. Логика инверсии (try/except с `raise` после `try`) прочитана и прогнана по сценарию вручную — верна; тест `test_a_foreign_squad_is_hidden_until_the_deadline` проверяет оба состояния.
- Бизнес-правил в `views.py`/`teams.py` не заведено: `set_squad`, `play_chip`, `cancel_chip`, `free_transfers_for`, `chip_of_round`, `series_players` (через `set_squad`), `assert_open`, `assert_same_series`, `previous_in_series` — вызываются как есть, движок недели 4 не продублирован (сверено построчно с `lineup.py`/`transfers.py`/`models.py`).
- Доменные отказы (`TeamExistsError`, `RoundLockedError`, `FormationError`, `SquadError`, `ChipError`) — все наследники `FantasyError → DomainError`, конвертируются `qfl_exception_handler` в `{code, detail, fields}`; отказы DRF (`NotFound`, `PermissionDenied` с явным `code=`) идут тем же обработчиком. Проверено по коду `config/exceptions.py` и подтверждено тестами (`team_exists`, `round_locked`, `squad_scheme`, `formation_invalid`, `squad_duplicate`, `budget_exceeded`, `squad_hidden`, `team_not_found`, `round_not_found`, `invalid_parameter`, `series_not_started`).
- Дедуп с этапами 1-3: новый `active_series()`/`own_team()`/`open_round()` не пересекаются по смыслу с `errors.py`, `series.py` (`current_series`, `current_round`), `query_params.py` (`int_param`, `choice_param` переиспользованы как есть, `decimal_param` — новый, не копия существующих). Единственный найденный дубль — Major выше, локальный (внутри одного файла этого же этапа), не пересечение с предыдущими этапами.
- `docs/openapi.yaml` перегенерирован и содержит все пять путей (`my-team/`, `my-team/squad/`, `my-team/chip/`, `players/`, `rounds/{round}/points/`) с ожидаемыми кодами ответов (401/400/403/404), включая `403` у `rounds/{round}/points/` — соответствует изменению серилизаторов в этом же PR (CLAUDE.md: OpenAPI — источник правды).
- Тесты этапа (`test_fantasy_my_team_api.py`, `test_fantasy_players_api.py`, `test_fantasy_points_api.py`) целиком прочитаны: покрывают IDOR, анонима, дедлайн (состав и фишка), некорректные составы с различимыми кодами, перерасход бюджета, наследование состава между турами, чужую расшифровку до/после дедлайна, чужую серию, несуществующий тур, фильтры/сортировку/пагинацию прайс-листа, замороженные клуб/позицию. Фикстура `series_roster` в `conftest.py` даёт отдельный клуб на игрока (не триггерит лимит «три из одного»), бюджет и цены согласованы с проверяемыми числами (100.0 / 5.0 × 15 = 25.0 остатка).

## Вердикт
**Approve with comments.** Инварианты входа (владение из токена, дефолтный `AllowAny`, дедлайн для чужого состава, отсутствие бизнес-логики во вьюхах, конверт доменных ошибок) держатся и подтверждены тестами; `ruff`/`mypy --strict`/`pytest` чисты. Единственное реальное замечание — дублирование guard'а «активной серии нет» между `active_series()` и `SeriesCurrentView.get()` в одном файле; чинится одной строкой, мержу не мешает, но стоит поправить до/в рамках этого PR, чтобы не разошлись коды/сообщения при следующей правке.
