# Dead code — QFL-W5, этап 5 «Лиги»

База сравнения: `git diff a01f2d4` (uncommitted + staged + untracked, `git status`).

## Итог

**0 удалить / 0 под вопросом.** Осиротевшего кода из-за этого дифа не найдено.

## Что смотрел

1. **Переименование `KindEnum` → `TournamentKindEnum` в mobile-клиенте** (повод для запуска).
   - `mobile/lib/api/models/kind_enum.dart` удалён, в `export.dart` строка `export 'models/kind_enum.dart'`
     заменена на экспорты `league.dart`, `league_*`, `tournament_kind_enum.dart`.
   - `grep -rn '\bKindEnum\b'` по `mobile/lib` и `mobile/test`, исключая `TournamentKindEnum`/`LeagueKindEnum` — 0 совпадений.
   - `grep -rn 'kind_enum.dart'` — только корректные `tournament_kind_enum.dart` / `league_kind_enum.dart` в export.dart и импортах `tournament.dart`/`league.dart`.
   - `find mobile -iname 'kind_enum*'` — пусто, никаких осиротевших `.freezed.dart`/`.g.dart` (у enum'ов их и не бывает — `part`-файлов у `kind_enum.dart` не было).
   - `flutter analyze` в `mobile/` — `No issues found!`.

2. **`apps/fantasy/leagues.py` — публичные функции сервиса.** Проверил вызывающих для каждого символа (views.py, urls.py, serializers.py, management-команда, тесты), включая символы, используемые только внутри модуля:
   - `leagues_of`, `create_mini_league`, `card_of`, `join_by_code`, `standings`, `is_member` — вызываются из `apps/fantasy/views.py` через `league_services.*`.
   - `setup_series_leagues` — вызывается из `apps/fantasy/management/commands/setup_fantasy_leagues.py` и из тестов.
   - `generate_invite_code`, `LeagueCodeError`, `MINI_LEAGUE_LIMIT`, `INVITE_CODE_ALPHABET`, `INVITE_CODE_LENGTH` — импортируются напрямую в `tests/test_fantasy_leagues_api.py`.
   - `LeagueCard` — импортируется в `apps/fantasy/serializers.py` (`from apps.fantasy.leagues import LeagueCard`).
   - `member_teams`, `normalize_invite_code`, `series_clubs`, `INVITE_CODE_ATTEMPTS` — 0 внешних вызовов, но используются внутри модуля (`is_member`/`standings`/`card_of`/`_auto_league_cards` зовут `member_teams`; `join_by_code` зовёт `normalize_invite_code`; `setup_series_leagues` зовёт `series_clubs`; `_unique_invite_code` зовёт `INVITE_CODE_ATTEMPTS`) — не сироты, приватная часть публичного модуля.
   - `LeagueForeignSeriesError`, `LeagueFullError` — не импортируются во view напрямую, но наследуют `FantasyError → DomainError` (`apps/fantasy/errors.py`, `config/exceptions.py`) и ловятся общим exception-handler'ом; коды `league_full` / `league_foreign_series` подтверждены в `tests/test_fantasy_leagues_api.py:251,290` — живые.
   - `LeagueSetup.created` — читается в `setup_fantasy_leagues.py` (`mark = "создана" if setup.created else "уже была"`, `sum(1 for setup in setups if setup.created)`).

3. **Диффы остальных изменённых backend-файлов** (`models.py`, `serializers.py`, `urls.py`, `views.py`, `recalculation.py`, `admin.py`, `config/pagination.py`) — прогнал `git diff a01f2d4 -- <файл> | grep '^-[^-]'`: у `serializers.py`, `urls.py`, `views.py` удалённых строк нет вовсе (чисто аддитивные правки — сироте неоткуда взяться); у `models.py` удалены только строки докстрингов; у `recalculation.py` и `admin.py` — тоже только аддитивные изменения (новая функция `_ranks`, новое поле `rank` в апсерте, новые колонки в admin).

4. **Ruff/mypy** — `docker compose exec web sh -c "ruff check apps config tests && mypy ."`: `All checks passed!` / `Success: no issues found in 156 source files`.

5. **Следы удалённого `apps/fantasy/checks.py`** (написан и убран в ходе этапа).
   - Файла нет: `ls apps/fantasy/checks.py` → No such file.
   - `git log --all --oneline -- backend/apps/fantasy/checks.py` — пусто, в истории репозитория файл никогда не коммитился.
   - `apps/fantasy/apps.py` — минимальный `AppConfig` без `ready()`/`register(...)`, в отличие от `apps/accounts/apps.py` и `apps/providers/apps.py`, у которых есть `from django.core.checks import register` + импорт своего `checks.py` (образец, по которому модуль мог бы быть подключён, но не подключён).
   - `grep -rn 'fantasy.checks\|fantasy import checks'` по `apps`, `config`, `tests` — 0 совпадений.
   - Единственное упоминание строки `checks.py` в репозитории — `.claude/tasks/QFL-W5/STAGES.md:483`, но это запись журнала **этапа 3** про `apps/accounts/checks.py` (проверка конфигурации SMS/Apple), к `apps/fantasy` отношения не имеет.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `apps/fantasy/leagues.py::member_teams`, `normalize_invite_code`, `series_clubs`, `INVITE_CODE_ATTEMPTS` — не имеют вызовов снаружи модуля, но используются внутри него (см. п.2) — приватная часть публичного сервисного модуля, а не сироты.
- `apps/fantasy/leagues.py::LeagueForeignSeriesError`, `LeagueFullError` — не импортируются во view явно, ловятся общим механизмом `DomainError` (существовал до этого этапа), подтверждены тестами по коду ответа.
