# Dead code — QFL-W3, этап 6 (Клуб, состав, карточка игрока)

База сравнения: `git diff 119d153` (рабочее дерево + untracked, т.к. HEAD == 119d153).

## Найдено — под вопросом (0 подтверждённых «удалить»)

| # | Что | Где | Почему подозрительно | Как проверено | Уверенность |
|---|-----|-----|----------------------|----------------|-------------|
| 1 | ARB-ключ `teamSquadTitle` | `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` (добавлен этим дифом, есть и в сгенерированных `app_l10n*.dart`) | Ключ добавлен в этом же дифе вместе с 26 остальными новыми, но нигде не читается: `_Squad`/`SquadList` в `mobile/lib/features/catalog/team_screen.dart` и `mobile/lib/features/catalog/widgets/squad_list.dart` рисуют список состава без заголовка секции — `l10n.teamSquadTitle` не встречается ни разу | `grep -rn "teamSquadTitle" mobile` — совпадения только в трёх ARB-файлах и в сгенерированных `app_l10n*.dart`/`app_l10n.dart` (интерфейс + реализации), ни одного вызова `l10n.teamSquadTitle` в `lib/**` или `test/**`. Прочитал `team_screen.dart` целиком — секции «Состав» с заголовком в вёрстке нет вовсе, `_Squad`/`_TeamHeader` не используют эту строку. Не под вопросом — это не «не нашёл call-site за разумное время», а подтверждённое отсутствие: ARB — не barrel и не динамический реестр, вызов был бы текстовым `l10n.teamSquadTitle` | Высокая, но оставляю как «под вопросом», а не «удалить» — ключ мог быть намеренно оставлен под заголовок секции, который решили не рисовать в этом PR (не баг дизайна, а неиспользованная строка) |

Пункт не переведён в «удалить», потому что это не осиротевший (был использован и перестал), а **не подключённый с рождения** ключ — граница ответственности чекера здесь мягкая. Формально его удаление безопасно (0 ссылок), но решение — рисовать ли заголовок секции «Состав» или ключ лишний — продуктовое/UX, а не dead-code-факт. Технически он подходит под критерий «строка вне ARB не используется в UI», поэтому фиксирую отдельно.

## Осознанно оставлено (проверено — живое)

- `ComingSoonView` (`mobile/lib/core/widgets/coming_soon_view.dart`) — остался востребован: используется в `features/leagues/leagues_screen.dart` и `features/fantasy/fantasy_screen.dart` (табы недели 6+7, ещё не реализованы). Не осиротел от переноса `team_screen.dart`.
- ARB-ключ `teamTitle` — не осиротел: используется как fallback заголовка AppBar на время загрузки клуба (`team_screen.dart:35`, `switch (team) { AsyncData => value.value.name, _ => l10n.teamTitle }`), плюс упомянут в `arb_completeness_test.dart`.
- `Player.country_name` (модель, `backend/apps/catalog/models.py:108`) — не осиротел: сериализатор передаёт его как `source_name`-фолбэк в `localized_country_name(obj.country_code, obj.country_name)` (`serializers.py:192`) для кодов вне справочника `COUNTRY_NAMES`; поле также заполняется парсером (`providers/kff/parsers.py:250,360`) и мок-фикстурами.
- `backend/apps/catalog/countries.py`: оба публичных имени используются — `localized_country_name` из `serializers.py:17,192`, `COUNTRY_NAMES` — внутри самого модуля (`countries.py:321`). Отдельного теста на модуль нет, но это не dead code (импортируется и вызывается).
- `mobile/lib/features/teams/` — директория полностью удалена вместе со старым `team_screen.dart` (заглушка `ComingSoonView` + `TeamScreen`); проверено — новых ссылок на `features/teams` в `lib/**` и `test/**` не осталось (`grep -rn "features/teams"` — 0 совпадений), путь не всплывает в роутере (`app_router.dart` импортирует новый `features/catalog/team_screen.dart`).
- `mobile/lib/features/matches/widgets/data_age_banner.dart` → `mobile/lib/core/widgets/data_age_banner.dart` (git-rename): старый путь нигде не остался — импорты в `matches_screen.dart`, `standings_screen.dart`, новых `team_screen.dart`/`player_screen.dart` и тестах ведут на новый путь.
- `TeamSerializer.stadium`, `StadiumSerializer` — не осиротели: `stadium` в клубе стал `allow_null=True` (не удалён), сериализатор продолжает использоваться в `matches/serializers.py:98` для матчей.
- Остальные 26 новых ARB-ключей (`standingsSegmentTable/Clubs`, `teamsEmptyTitle/Body`, `teamCity`, `teamFounded`, `squadEmptyTitle/Body`, `playerTitle`, `playerLegionnaire`, `playerCitizenship`, `playerJerseyNumber`, `playerPosition`, `playerSeasonStatsTitle`, `playerNoStatsTitle/Body`, 10× `stat*`) — каждый проверен `grep -rn "\.<key>\b" mobile/lib`, у всех есть ровно один живой call-site в `team_screen.dart`, `player_screen.dart`, `squad_list.dart` или `season_stats_table.dart`.
- Новые Riverpod-провайдеры `catalog_providers.dart` (`teamsProvider`, `teamProvider`, `squadProvider`, `playerProvider`, `clubLogosEnabledProvider`) — все подключены из `team_screen.dart`/`player_screen.dart`/`club_logo.dart`/`standings_screen.dart`.
- Новые фикстуры `fullTeam`, `player`, `seasonStats` (`mobile/test/support/fixtures.dart`) — используются в `team_screen_test.dart` и `player_screen_test.dart`.
- `ProviderPageMissingError` (использован в `mock.py` при `KeyError` на `get_match_details`/`get_team`) — не новый символ, существовал до этого дифа (`base.py`, используется в `kff/client.py`, `backfill_season.py`); дифом добавлены только новые call-site в `mock.py`, не связано с осиротением.

## Итог

**0 удалить / 1 под вопросом.**

Осиротевших от переноса `features/teams/` → `features/catalog/` и `features/matches/widgets/data_age_banner.dart` → `core/widgets/` символов не найдено — оба переноса выполнены чисто, старые импорты не остались. Единственная находка — новый, не осиротевший, а изначально не подключённый ARB-ключ `teamSquadTitle`.
