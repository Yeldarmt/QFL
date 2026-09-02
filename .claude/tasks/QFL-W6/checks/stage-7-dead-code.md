# Dead code — QFL-W6, этап 7 «Лиги»

База сравнения: `git diff 37ef492` (+ untracked новые файлы этапа: `mobile/lib/features/leagues/{data/,widgets/,join_league_screen.dart,league_screen.dart,leagues_providers.dart}`, `mobile/lib/features/profile/{data/,widgets/favorite_club_selector.dart}`).

## Находки

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | `static const leaguePattern = '/leagues/:id'` | `mobile/lib/core/router/app_routes.dart:36` | Задумана как путь для регистрации роута таблицы лиги (по образцу `teamPattern`/`matchPattern`/`playerPattern`), но роутер (`app_router.dart`) регистрирует этот экран вложенным ОТНОСИТЕЛЬНЫМ путём `':id'` внутри ветки `/leagues` — с явным комментарием «родительским в AppRoutes.league/leagueTeamPoints» — вместо ссылки на константу. Константа объявлена и нигде не читается. | grep по всему `mobile/` на `leaguePattern\b` — единственные вхождения: объявление и упоминание в своём же doc-комментарии (`[leaguePattern]`). Сверено с реально используемыми `teamPattern`/`matchPattern`/`playerPattern`, которые встречаются вторым разом как `path: AppRoutes.teamPattern` в `app_router.dart:114` — у `leaguePattern` второго вхождения нет. | Высокая |
| 2 | `static const leagueTeamPointsPattern = '/leagues/:id/points/:team'` | `mobile/lib/core/router/app_routes.dart:45` | Та же ситуация: роутер регистрирует вложенный роут литералом `'points/:team'`, константа не читается нигде. | grep по `mobile/` на `leagueTeamPointsPattern\b` — только объявление, ноль вызовов. | Высокая |

## Под вопросом

Нет пунктов — обе находки подтверждены полным grep по `mobile/` без остатка неисследованного.

## Осознанно оставлено (не мёртвый код)

- `ComingSoonView` (`mobile/lib/core/widgets/coming_soon_view.dart`) и ключи ARB `comingSoonTitle`/`comingSoonBody` — после этого этапа последний вызывающий (`leagues_screen.dart`) убран, вызывающих в `mobile/lib` не осталось (grep подтвердил: только определения и генерированные `app_l10n_*.dart`). Это ожидаемо и по плану снимается этапом 8 (вторая и последняя заглушка `/fantasy` уже снята этапом 4) — не дефект этапа 7.
- `JoinLeagueScreen({this.code, ...})` — параметр `code` пока не передаётся ни одним вызывающим (роутер этапа 7 создаёт `const JoinLeagueScreen()` без кода); используется только сам класс с `code == null`. Это подготовка под диплинк этапа 8 (см. комментарии в файле и в `app_router.dart` про `join/:code`), а не сирота — параметр объявлен и обрабатывается внутри (`_JoinForm(code: code)`, автофокус зависит от него).
- 45 новых ключей ARB (`app_kk.arb`/`app_ru.arb`/`app_en.arb`) — все 45 проверены по одному grep'ом `\.<key>\b` по `mobile/lib` и `mobile/test`: у каждого ≥1 вызывающий. Осиротевших нет.
- `backend/apps/fantasy/leagues.py`: `PLAYED_STATUSES`, `_last_scored_round`, `_previous_scored_round` — все используются (`_last_scored_round`/`_previous_scored_round` вызываются из функции построения таблицы лиги, `PLAYED_STATUSES` — в обеих). Ничего не осиротело при введении константы.
- Новые общие виджеты, на которые опирается экран лиг (`LoadFailureView`, `ScrollableStatus`, `StatusView`, `SectionTitle`, `BusyFilledButton`, `ClubLogo`, `error_labels.dart`) — все существовали ДО этапа 7 и не изменены, дублирования не внесено.
- `backend/apps/fantasy/management/commands/seed_fantasy_rivals.py` и `mobile/test/features/leagues/*`, `mobile/test/features/profile/favorite_club_test.dart` — новые файлы этапа, точки входа (management command, тесты) сами по себе не могут осиротеть; вне области этой проверки (дублей/мёртвых веток внутри них не искал — не входило в фокус задания).

## Итог

**2 удалить / 0 под вопросом.**
1. `AppRoutes.leaguePattern` — `mobile/lib/core/router/app_routes.dart:36` — не используется роутером (тот берёт относительный литерал `':id'`) — grep по монорепо 0 живых ссылок.
2. `AppRoutes.leagueTeamPointsPattern` — `mobile/lib/core/router/app_routes.dart:45` — не используется роутером (литерал `'points/:team'`) — grep по монорепо 0 живых ссылок.
