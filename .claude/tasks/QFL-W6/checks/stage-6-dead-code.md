# Dead code — QFL-W6, этап 6 «Экран очков с расшифровкой по игроку»

База сравнения: `git diff a3fe9ca` (рабочее дерево) + untracked-файлы (`git status`).
Область: backend (`fantasy/models.py`, `recalculation.py`, `serializers.py`, `series.py`),
mobile (перенос `round_strip.dart` в `core/widgets/`, замена `_Armband` на `core/widgets/armband.dart`,
замена `switch` в `chips_sheet.dart` на `ChipLabel` в `core/l10n/enum_labels.dart`, 38 ключей ARB
в трёх локалях, новые файлы `features/fantasy/data/round_breakdown.dart`, `round_choice.dart`,
`round_points_repository.dart`, `points_screen.dart`, `round_points_providers.dart`,
`widgets/player_points_tile.dart`, `widgets/round_summary.dart`, `core/football/points_format.dart`,
`core/l10n/rule_labels.dart`, `api/models/reckoning.dart`, `api/models/substitution.dart`).

## Итог

0 удалить / 0 под вопросом.

Ничего не осиротело. Оба явных переноса (`round_strip.dart`, `_Armband` → `Armband`, `switch` фишек →
`ChipLabel`) сделаны чисто: старые файл/класс/ветка удалены целиком, единственные вызовы
переключены на новое место, старых импортов не осталось. Все 37 новых ARB-ключей подключены
хотя бы одним вызовом `l10n.<key>`. Изменение типа `TeamScore.substitutions` (`int` → `tuple[Substitution, ...]`)
не оставило веток, ожидающих старый тип, — оба места записи (`FantasyRoundScore.objects.filter(...)`
без состава и обычный путь) и оба чтения (`_write_scores` bulk_create, возврат счётчика) обновлены
согласованно.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | — | — | — | — | — |

## Под вопросом

Пусто — всё, что вызывало сомнение, удалось подтвердить за разумное время (см. ниже).

## Осознанно оставлено

- **`round_strip.dart` перенесён `features/matches/widgets/` → `core/widgets/`** — `git status`
  показывает `RM` (rename), старого файла на диске нет
  (`ls mobile/lib/features/matches/widgets/round_strip.dart` → No such file). Оба вызова
  (`matches_screen.dart`, новый `points_screen.dart`) импортируют новый путь
  `package:qfl/core/widgets/round_strip.dart`; `grep -rn "features/matches/widgets/round_strip"` — 0
  совпадений. Комментарий в файле сам объясняет причину переноса (виджет используется двумя фичами).
- **`_Armband` в `squad_field.dart` заменён на `Armband` из `core/widgets/armband.dart`** —
  приватный класс удалён из диффа целиком (не осталось объявления `class _Armband`), оба места
  вызова (`isCaptain`/`isViceCaptain`) переведены на новые приватные обёртки `_CaptainArmband`/
  `_ViceCaptainArmband`, которые вызывают публичный `Armband`. `grep -rn "_Armband\b"` по всему
  `mobile/` — 0 совпадений. `Armband` используется вторым потребителем —
  `widgets/player_points_tile.dart` (расшифровка очков), ради чего вынос и делался.
- **`switch` названий фишек в `chips_sheet.dart` заменён на `chip.label(l10n)`** (extension
  `ChipLabel` в `core/l10n/enum_labels.dart`) — старый `switch` с ветками `title` вырезан целиком,
  остался только `switch` для `body` (у него нет общего аналога — пояснение нужно только в этом
  экране, поясняет комментарий в дифе). `ChipLabel.label` используется в двух местах:
  `chips_sheet.dart` (лист включения) и `round_summary.dart` (строка сыгранной фишки в
  расшифровке) — второе место и было причиной выноса.
- **38 новых ARB-ключей** (`ru`/`kk`/`en`, идентичный набор во всех трёх файлах) — фактически
  добавлено 37 ключей сообщений (плюс служебные `@`-метаданные `description`/`placeholders`/`type`,
  которые в счёт не идут): 14 `rule*`, 15 `points*`, 8 `fantasyRoundStatus*`. Каждый прогнан через
  `grep -rln "\.<key>\b" mobile/lib mobile/test` — у всех 37 нашлось использование в новых файлах
  `player_points_tile.dart`, `round_summary.dart`, `points_screen.dart`, `rule_labels.dart`,
  `enum_labels.dart` (`ChipLabel`, `FantasyRoundStatusLabel`) либо в тесте `arb_completeness_test.dart`
  (whitelist пропусков перевода для «Гол»/«60+ минут»/«капитан ×N»/«фишка»). Мёртвых ключей нет.
- **`TeamScore.substitutions: int` → `tuple[Substitution, ...]`** (и новые поля `counted`,
  `captain_id`, `captain_multiplier`) в `backend/apps/fantasy/recalculation.py` — прочитаны оба
  места построения `TeamScore` (обычная команда со составом и команда без состава с
  корректировкой) и оба чтения (`_write_scores.bulk_create` собирает JSON-поля модели,
  возврат функции суммирует `len(score.substitutions)` вместо старого `score.substitutions`
  напрямую). Старой ветки, ожидающей `int`, не осталось —
  `grep -n "score.substitutions" backend/apps/fantasy/recalculation.py` показывает оба места
  синхронно обновлёнными. Отдельно существующее поле `RecalculationResult.substitutions: int`
  (`tasks.py`, счётчик автозамен тура для лога) — другая, не переименованная сущность, не
  затронута этим изменением типа.
- **`RoundBreakdown.total` (computed getter, `round_breakdown.dart:193`)** — в продакшен-виджете
  (`round_summary.dart`) не вызывается: экран показывает серверный `round.total`, а не пересчитанный
  клиентом. Не мёртвый код: используется в `round_breakdown_test.dart` (7 обращений) как раз для
  проверки того, что клиентская сумма сходится с серверным итогом (`expect(breakdown.total,
  breakdown.round.total)`) — комментарий в файле прямо называет это назначением поля («Существует
  ради одного: сойтись с `round.total`»). Осознанно не выводится на экран.
- **Новые файлы `data/round_breakdown.dart`, `round_choice.dart`, `round_points_repository.dart`,
  `core/football/points_format.dart`, `core/l10n/rule_labels.dart`** — построчно проверен каждый
  публичный экспорт (`SubRole`, `PlayerBreakdown` + все геттеры, `RoundBreakdown` + `.of()`/`total`/
  `lines`, `roundToShow`, `RoundPointsRepository.fetchPoints`, `signedPoints`, `plainPoints`,
  `ruleCodeLabel`) — у каждого нашёлся вызов вне файла определения (`points_screen.dart`,
  `round_points_providers.dart`, `player_points_tile.dart`, `round_summary.dart` либо тесты).
  Маршрут `/fantasy/points` подключён в `app_router.dart`/`app_routes.dart`, вход — новая иконка в
  `fantasy_screen.dart` AppBar.
- **`flutter analyze`** (very_good_analysis) прогнан по всему `mobile/` — «No issues found!»
  (3.0s), включая `unused_element`/`unused_import`/`unused_field` — подтверждает отсутствие
  осиротевших приватных символов и неиспользуемых импортов во всём дереве, не только в дифе.
- **`api/models/reckoning.dart`, `substitution.dart`** — сгенерированные Freezed/JSON-модели,
  экспортированы из барреля `api/export.dart` (обе строки добавлены), используются в
  `round_points.dart` (поле `reckoning`) и `round_breakdown.dart` (`Substitution`, `Reckoning`).
  Не сироты.
