# pro-review — QFL-W12, этап 3 «Битва клубов — экран»

Дата: 2026-09-25. Контекст: mobile. База сравнения: `08da19f` (конец этапа 2);
изменения этапа на момент проверки — незакоммиченное дерево `mobile/`.

## Вердикт: Approve

Критичных, мажорных и минорных находок нет.

## Что проверено

- Целиком прочитаны новые и изменённые файлы: `data/club_battle.dart`,
  `data/club_battle_repository.dart`, `club_battle_providers.dart`,
  `club_battle_screen.dart`, `widgets/{club_battle_table,club_meeting_card,club_meeting_row}.dart`,
  `core/football/match_result.dart`, `core/widgets/result_badge.dart`,
  `standings/widgets/form_badges.dart`, роутер и маршруты, `home_screen.dart`,
  `leagues_screen.dart`, оба тест-файла, диф трёх ARB и `arb_completeness_test.dart`.
- `flutter analyze` — 0 issues (совпадает с базлайном).
- `flutter test` — 661 passed (базлайн 639), регрессий нет.
- ARB-паритет: 17 новых ключей `clubBattle*` одинаковым набором в kk/ru/en.

## Дедуп против reuse_baseline

- `ClubBattleTable` против `StandingsTable` и `LeagueStandingsTable` — не дубль:
  другие колонки, другие данные строки, нет горизонтальной прокрутки. Решение
  задокументировано в докстринге виджета.
- `ResultBadge`/`MatchResult` — корректная экстракция общего кода: прежняя
  реализация в `form_badges.dart` (`_Result`/`_Badge`) удалена целиком, мёртвого
  кода не осталось.
- `BattleRound.of` против `RoundOpponents.of` — тот же приём разрешения
  идентификаторов через справочник, но другой тип данных; обобщать не за что.

## Проверено по фактам, а не по докстрингам

- Отсутствие ветки `team_not_found` в клиенте подтверждено чтением
  `backend/apps/fantasy/views.py:414-437`: вьюха действительно отвечает встречами
  и пустым `my_club` тому, у кого команды нет.
- `roundToShow(...)!` безопасен: вызывается только после проверки `rounds.isEmpty`.
- `liveClubBattleProvider` — тот же приём, что `liveRoundPointsProvider`, с
  задокументированным отличием источника статуса (серия, а не ответ битвы).
- `club-battle` объявлен в роутере раньше `:id` — иначе был бы прочитан как
  идентификатор лиги.
- Бизнес-логики в виджетах нет: весь разбор ответа в `data/club_battle.dart`.

## Nit (не исправляется намеренно)

`club_battle_screen.dart`, `_Standings`: `ref.watch(teamsProvider).value?.value ?? const <Team>[]`
— ветка с пустым списком недостижима, родитель `_Round` уже гарантирует `AsyncData`
справочника. Оставлено ради консистентности: это устоявшийся в репозитории приём
(`my_team_providers.dart`, `player_picker_sheet.dart`).
