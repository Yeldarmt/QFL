# pro-review — QFL-W6, этап 6 «Экран очков с расшифровкой по игроку»

База сравнения: `git diff a3fe9ca` + untracked (весь диф этапа 6).

## Проверено

- Прочитаны целиком: `backend/apps/fantasy/{models,recalculation,serializers,series}.py`,
  миграция `0011_fantasyroundscore_captain_and_more.py`, `backend/apps/fantasy/lineup.py`
  (не изменён в этапе — сверен инвариант), все новые/изменённые тесты бэкенда
  (`test_fantasy_points_api.py`, `test_fantasy_recalculation.py`, `test_fantasy_series_api.py`,
  `conftest.py`).
- Прочитаны целиком: `mobile/lib/features/fantasy/data/round_breakdown.dart`,
  `round_choice.dart`, `round_points_repository.dart`, `round_points_providers.dart`,
  `points_screen.dart`, `widgets/round_summary.dart`, `widgets/player_points_tile.dart`,
  `core/widgets/armband.dart`, `core/football/points_format.dart`, `core/l10n/rule_labels.dart`,
  `core/l10n/enum_labels.dart` (диф), `api/models/{reckoning,substitution,round_points,
  fantasy_series}.dart`, роутер (`app_router.dart`/`app_routes.dart`), правки
  `chips_sheet.dart`/`squad_field.dart`/`fantasy_screen.dart`/`matches_screen.dart`, все три
  новых теста мобайла (`round_breakdown_test.dart`, `points_screen_test.dart`,
  `round_choice_test.dart`) и правки существующих (`arb_completeness_test.dart`,
  `player_pick_test.dart`, `transfers_and_chips_test.dart`).
- Прогнаны (не пересказ STAGES.md, реальный прогон в этой сессии):
  - `docker compose exec -T web sh -c "ruff check . && ruff format --check ."` → чисто.
  - `docker compose exec -T web mypy .` → 0 ошибок, 164 файла.
  - `docker compose exec -T web pytest -q` → всё зелёное, без падений (дважды).
  - `docker compose exec -T web python manage.py makemigrations --check --dry-run` → No changes
    detected (только предупреждение про пустой `QFL_APPLE_CLIENT_IDS`, не по этапу).
  - `flutter analyze` → No issues found.
  - `flutter test` → 391 passed (совпадает с числом из STAGES.md).
- Целевой инвариант `lineup.effective_squad` («эффективный состав вычисляется каждый раз
  заново») — проверен явно: `_write_scores` пишет `counted_ids/captain/captain_multiplier/
  substitutions` как ВЫХОД (после вызова `effective_squad`), `apply_adjustments` эти поля не
  читает и не использует как вход — правит только `adjustment/total/rank`. Ничто во входных
  данных `effective_squad`/`_team_scores` не читает `FantasyRoundScore`. Подтверждено тестом
  `test_the_reckoning_is_rewritten_on_every_run_not_accumulated` (правка заявки между двумя
  прогонами меняет расклад, а не дополняет прежний).
- Сходимость арифметики (расклад → `total`) сверена по формуле в обе стороны: бэкенд
  (`_team_scores`: `total = points + captain_bonus - cost + adjustment`) и клиент
  (`RoundBreakdown.total = playerPoints + captainBonus - transferCost + adjustment`) —
  идентичны, обе стороны покрыты тестами на сведение (`test_the_breakdown_adds_up_to_the_
  round_total`, `client_total` в бэкенд-тесте, восемь кейсов в `round_breakdown_test.dart`).
- Путь «`reckoning` null → экран показывает ноль как настоящий итог» — не найден:
  `points_screen.dart` явно ветвится по `breakdown.isCounted` (`reckoning != null`) и до
  вычисления `RoundSummary` показывает `pointsNotCountedYet`, `RoundSummary`/`total` не
  строится вовсе. Тест `points_screen_test.dart` («неподведённый тур не показывает нулей
  вместо очков») и `round_breakdown_test.dart` («без расклада тур считается неподведённым»)
  это покрывают.
- Дедуп с накопленным инвентарём этапов 1–5: `Armband` вынесен из `squad_field.dart` в
  `core/widgets/armband.dart` и переиспользован расшифровкой (не копия — общий виджет);
  `round_strip.dart` перенесён `git mv` из `features/matches/widgets/` в `core/widgets/` и
  используется и в `matches_screen.dart`, и в `points_screen.dart` (не дубль); название фишки
  вынесено в общий `ChipLabel` (`enum_labels.dart`), `chips_sheet.dart` больше не хранит свой
  `switch` с названиями. Дублей не найдено.
- i18n: kk/ru/en содержат идентичный набор из 291 ключа (сверено скриптом), новые ключи
  (`ruleGoal`, `pointsCaptainBonus` и т.д.) добавлены во всех трёх; исключения в
  `arb_completeness_test.dart` (kk==ru для «гол», «60+ минут», «капитан ×N», «фишка сыграна»)
  обоснованы комментарием и не выглядят подделкой дубликата.
- Контракт: `docs/openapi.yaml` и Dart-модели (`reckoning.dart`, `substitution.dart`,
  `round_points.dart`, `fantasy_series.dart`) синхронны с сериализаторами — сгенерированы, не
  правлены руками (маркер `GENERATED CODE — DO NOT MODIFY BY HAND` на месте).

## Находки

Не найдено ни одного замечания уровня critical/major/minor. Ниже — единственный nit,
оставленный на усмотрение автора.

⚪ **Nit** `backend/apps/fantasy/recalculation.py:189` (`_groundless`) — докстрока говорит «это
вторая и последняя её запись [основания]», но метод не относится к этапу 6 (не изменён в этом
дифе) — упомянуто только потому, что читался в контексте инварианта; действия не требует.

## Вердикт

**Approve.**

Что сделано хорошо: инвариант «эффективный состав пересчитывается заново» сохранён и назван в
коде явно, включая отдельный тест на нечитение расклада как входа; арифметика клиент↔сервер
проверена дублирующим тестом в обе стороны, как и требовалось задачей; путь null-reckoning
корректно исключает показ нуля как честного итога; переиспользование виджетов (`Armband`,
`RoundStrip`, `ChipLabel`) вместо копирования; контракт и Dart-клиент перегенерированы в одном
этапе; локали полны на всех трёх языках; все прогоны (lint/type/test бэкенда и мобайла,
`makemigrations --check`) чисты в этой сессии, не только по журналу STAGES.md.

Главный риск на будущее (не блокер): `apply_adjustments` не трогает `counted_ids/captain/
substitutions` при правке очков зафиксированного тура без пересчёта начислений — это осознанное
и правильное поведение (корректировка не меняет, кто попал в зачёт), но стоит держать в уме на
этапе 7+, если корректировка когда-нибудь получит право менять состав/капитана.
