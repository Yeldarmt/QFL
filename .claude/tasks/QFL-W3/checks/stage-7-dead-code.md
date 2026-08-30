# Dead code — QFL-W3, этап 7 «Экран Матч»

База сравнения: рабочее дерево (staged+unstaged+untracked) против `0786a44`.
Диф: `mobile/` — 29 файлов, +2620/-55.

## Итог

**0 удалить / 0 под вопросом.** Осиротевшего кода этап не оставил.

## Что смотрел

1. **Перенос `fact_row.dart`** из `features/catalog/widgets/` в `core/widgets/` (git rename, diff пустой).
   - Старый путь `features/catalog/widgets/fact_row.dart`: `ls` → файла нет (чистый `git mv`, не копия).
   - grep `catalog/widgets/fact_row` по всему `mobile/`: 0 хитов — нигде не остался старый импорт.
   - `FactRow` используется в `team_screen.dart`, `player_screen.dart` (обновили импорт на `core/widgets/fact_row.dart`) и в новых `match_facts.dart`, `match_lineups.dart`.

2. **Вынос `_positionOrder`/`_groupByPosition` из `squad_list.dart` в `core/football/positions.dart`** (`positionOrder`/`groupByPosition<T>`, обобщённая на дженерик).
   - grep `_positionOrder|_groupByPosition` (старые приватные имена) по `mobile/lib` и `mobile/test`: 0 хитов — старая копия не осталась нигде.
   - grep `groupByPosition|positionOrder`: используется в `positions.dart` (объявление), `squad_list.dart` (состав клуба) и `match_view.dart` (составы матча) — ради этого второго call-site вынос и делался, дублирования не возникло.
   - `core/football/` содержит только этот файл, барреля нет — публичный экспорт не требуется, импортируется по прямому пути.

3. **28 новых ARB-ключей** (фактически 27 новых top-level ключей в `app_en.arb`/`app_ru.arb`; в `app_kk.arb` diff больше из-за добавленных `@key` description-блоков к существующим `statGoals/statAssists/statYellowCards/statRedCards`, это не новые ключи).
   - Список новых ключей: `matchScore, matchTitle, matchSectionSummary, matchSectionTimeline, matchSectionLineups, matchFactStadium, matchFactReferee, matchFactAttendance, matchFreeEntry, matchTickets, matchProtocol, externalLinkFailed, matchPenaltyShootout, timelineEmptyTitle, timelineEmptyBody, eventVoided, eventAssist, lineupsEmptyTitle, lineupsEmptyBody, lineupStarters, lineupSubstitutes, lineupFormation, lineupCoach, lineupCaptain, substitutionIn, substitutionOut, statSubstitutions`.
   - Проверено: `grep -rn "\.<key>\b" mobile/lib` — все 27 имеют ≥1 обращение через `AppL10n.of(context).<key>` (в `match_screen.dart`, `match_header.dart`, `match_facts.dart`, `match_timeline.dart`, `match_lineups.dart`, `external_link_button.dart`).
   - `app_en.arb`, `app_ru.arb`, `app_kk.arb` содержат один и тот же набор ключей (diff всех трёх сверен построчно) — сироты в одной локали при полном наборе в другой не найдены.
   - `mobile/test/core/l10n/arb_completeness_test.dart` тоже тронут этим этапом (+8 строк) — тест сверяет три файла между собой, что закрывает риск рассинхрона на будущее.

4. **Зависимость `url_launcher`** — добавлена в `pubspec.yaml`, используется в новом `core/widgets/external_link_button.dart` (`import 'package:url_launcher/url_launcher.dart'`, вызов `launchUrl`). Не сирота — единственное место использования и есть причина добавления.

5. **Недостижимый код в изменённых функциях.**
   - `match_card.dart`: `Container` → `Material`+`InkWell`+`Padding` (добавлен переход по тапу), структура `Column` внутри не изменилась, веток не появилось.
   - `matches_repository.dart`, `matches_providers.dart`: только новые методы/провайдеры (`cachedMatch`, `fetchMatch`, `matchProvider`, `MatchController`, `liveMatchProvider`) — старые методы (`_matchesKey`, `_store`, `_decodeMatch`) остаются на своих call-site, не тронуты.
   - `app_router.dart`/`app_routes.dart`: только добавление нового `GoRoute`/`matchPattern`/`match()`, существующие роуты не менялись.
   - Целиком удалённых функций/веток в этом дифе (кроме п.1–2) нет.

6. **Статическая проверка** — `flutter analyze` (very_good_analysis, включает `unused_import`/`unused_element`/`unused_field`): `No issues found!` — подтверждает отсутствие неиспользуемых символов и импортов во всём пакете, не только в дифе.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `MatchesRepository._matchesKey`, `_store`, `_decodeMatch` и соответствующий приватный кеш-слой списка матчей — не трогались этим этапом, продолжают обслуживать список тура (`RoundMatchesController`), не дублируют новые `cachedMatch`/`fetchMatch`/`_matchKey`/`_decodeMatchDetail` для деталей одного матча.
- `AppColors.yellowCard` — новый токен темы, использован в `match_timeline.dart`/`match_lineups.dart` для карточек в таймлайне; не дублирует `accent`/`error` по дизайн-решению, зафиксированному в doc-комментарии.
- `core/football/positions.dart` без barrel-экспорта — сознательно: пакет использует прямые импорты по пути (`package:qfl/core/...`), общего barrel-файла в `core/` в проекте нет ни для одного модуля, поэтому это не отступление от конвенции.
