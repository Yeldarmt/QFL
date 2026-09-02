# pro-review — QFL-W6, этап 7 «Лиги — список, создание, вступление по коду, таблица»

База сравнения: `git diff 37ef492` (uncommitted, включая untracked) — 23 пути (backend + mobile).

## Прогон
- `ruff check` + `ruff format --check` (leagues.py, seed_fantasy_rivals.py, оба тестовых файла) — чисто.
- `mypy` (те же 4 файла) — 0 ошибок.
- `pytest tests/test_fantasy_rivals_seed.py tests/test_fantasy_leagues_api.py` — 25 passed.
- `flutter analyze` (весь mobile) — 0 issues.
- `flutter test test/features/leagues test/features/profile/favorite_club_test.dart test/core/l10n/arb_completeness_test.dart` — 15 passed.
- ARB kk/ru/en — по 336 ключей в каждом, состав совпадает.

## Точечная проверка специфики этапа
1. **`PLAYED_STATUSES`** (`backend/apps/fantasy/leagues.py:263`) — `FantasyRound.Status` всего 5 значений (`upcoming/locked/live/provisional/final`); в кортеж включены `live/provisional/final`, `upcoming` и `locked` исключены — ровно то, что требовалось. Других вызывающих `_last_scored_round`/`_previous_scored_round` в кодовой базе нет — радиус изменения замкнут на файл. Тест `test_open_round_is_not_the_round_the_table_counts_points_for` воспроизводит ровно баг из докстроки (строка итога у `upcoming`-тура с ценой трансферов) и проверяет и `round_points`, и `total`, и `place_change`.
2. **`seed_fantasy_rivals`** — состав собирается и проверяется (`_assert_legal`) константами и функцией из `apps.fantasy.lineup` (`SQUAD_SCHEME`, `MAX_PLAYERS_PER_CLUB`, `BENCH_SIZE`, `SQUAD_SIZE`, `formation_is_valid`), правила нигде не продублированы вручную. Идемпотентность — по ключу (`RIVAL_PHONE_PREFIX` + индекс для команд, `get_or_create`/`exists()`-проверки для лиг, участий и составов), не по порядку строк; подтверждено тестом `test_second_run_adds_neither_teams_nor_squads_nor_entries`.
3. **`ProfileRepository.setFavoriteClub`** — да, отправляет все три поля профиля намеренно и это задокументировано и покрыто тестом (`favorite_club_test.dart`): `PatchedMe.toJson()` не фильтрует `null` (`includeIfNull` не выставлен), а `_api.v1.v1MePartialUpdate` жёстко принимает `PatchedMe` — партиального патча текущим сгенерированным клиентом не выразить без обхода `QflApi` (её `Dio` приватен, `qfl_api.dart`/`v1_client.dart` — целиком сгенерированный код). В проекте уже есть прецедент решения того же класса проблемы иначе — `TeamNameSerializer`/`PatchedTeamName` (узкий контракт на одно поле) для переименования команды. Сейчас side-effect безопасен: `language` меняется только локально (`languageProvider`, SharedPreferences, на сервер не летит), `display_name` нигде в UI не редактируется — но если один из них станет редактируемым независимо, resend-all превратится в lost-update. См. finding ниже.

## Находки

🔴 Critical: 0
🟠 Major: 0
🟡 Minor: 2
⚪ Nit: 0

- 🟡 `backend/apps/fantasy/leagues.py:270` (`_last_scored_round`) — докстрока отдельно называет `locked` как случай, который не должен считаться сыгранным («дедлайн прошёл, но матчи не начинались»), но тестом покрыт только случай `upcoming` (`test_open_round_is_not_the_round_the_table_counts_points_for`). Фикс: добавить тест с туром в статусе `FantasyRound.Status.LOCKED` и `FantasyRoundScore`, проверяющий, что он не становится `last`/`previous`.
- 🟡 `mobile/lib/features/profile/data/profile_repository.dart:28` — read-modify-write всех трёх полей `Me` в `setFavoriteClub` безопасен только пока `language`/`display_name` нигде больше не пишутся на сервер независимо (сейчас так и есть, подтверждено кодом и тестом). Задокументировать это как явное предусловие (или завести тикет) и на будущей неделе, если появится редактирование имени/языка на сервере, перейти на узкий сериализатор по образцу `TeamNameSerializer`/`PatchedTeamName`, а не резать проблему в этот PR (контракт по решению kickoff в этом этапе не менялся, и это правильно).

## Дедуп с этапами 1–6 (mobile)
Новые файлы (`features/leagues/**`, `features/profile/data/profile_repository.dart`, `features/profile/widgets/favorite_club_selector.dart`) сверены с переданным инвентарём core/fantasy/auth компонентов — пересечений нет. Экраны лиг переиспользуют существующие `StatusView`, `ScrollableStatus`, `LoadFailureView`, `BusyFilledButton`, `ClubLogo`, `SectionTitle`, `error_labels.dart` вместо копий. `ProfileRepository` — не дубль: раньше `meProvider` дёргал `callApi` напрямую без репозитория; новый файл, наоборот, приводит `profile` к тому же паттерну (`xxx_repository.dart`), что уже есть у `fantasy`.

## Вердикт
**Approve.** Обе целевые правки этапа (фильтр `PLAYED_STATUSES`, дев-фикстура `seed_fantasy_rivals`) корректны, заимствуют правила у `lineup`, идемпотентны по ключу и покрыты тестами один в один с описанием дефекта/критерия. Воркэраунд с `PatchedMe` — осознанное, задокументированное и протестированное решение в рамках объявленного скоупа этапа (контракт не трогаем); риск отложенный, а не текущий. Оба minor-замечания не блокируют мёрж.

Проверено: весь диф этапа (23 пути) прочитан целиком, включая untracked-файлы (`git status --short`, а не только `git diff --stat`, который untracked не показывает); backend lint/type/test и mobile analyze/test прогнаны точечно по изменённым файлам; радиус изменения `leagues.py` проверен на других вызывающих; дедуп сверен с инвентарём этапов 1–6.
