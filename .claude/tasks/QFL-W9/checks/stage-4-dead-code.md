# Dead-code check — QFL-W9, этап 4 «Форма клуба»

База сравнения: `git diff 1201627` (коммит этапа 3) → рабочее дерево.

## Итог

Осиротевшего кода не найдено: **0 удалить / 0 под вопросом.**

## Что проверено (по пунктам ТЗ чекера)

1. **`SquadPlayerSerializer`: `ModelSerializer[FantasySquad]` → `Serializer[SquadRow]`.**
   - Импорт `FantasySquad` в `backend/apps/fantasy/serializers.py` удалён самим дифом — grep
     по файлу (`grep -n "FantasySquad" backend/apps/fantasy/serializers.py`) даёт 0 совпадений.
     Осиротевшего импорта нет.
   - Старая `class Meta` (модель + `fields`) убрана целиком вместе с классом — хвостов не
     осталось, т.к. заменяется весь сериализатор одним диффом.
   - `FantasySquad` как модель по-прежнему используется в `backend/apps/fantasy/teams.py`
     (`_squad_rows`, `has_existing_squad`) — не мертва, просто больше не сериализуется
     напрямую. Никаких других мест, ссылавшихся на старую форму `SquadPlayerSerializer`
     (`player`/`is_starter`/`bench_order`/`is_captain`/`is_vice_captain` как поля модели),
     не найдено — grep по `backend/` не даёт совпадений вне `teams.py`/`serializers.py`/тестов.

2. **Mobile: снятые `?? false` после того, как поля стали ненулевыми.**
   - `squad_draft.dart` и `squad_layout.dart`: `playerIdWhere(rows, (row) => row.isCaptain)` /
     `...isViceCaptain)` — единственные места в `mobile/lib`, где эти поля читались с `?? false`
     до диффа; оба обновлены.
   - Грепнул `isCaptain|isViceCaptain|benchOrder` по всему `mobile/lib` и `mobile/test`
     (см. вывод ниже) — других защит от null по этим же полям **того же типа** (`SquadPlayer`
     из `api/models/squad_player.dart`) не осталось.
   - Единственный оставшийся `?? false` на `isCaptain` — `mobile/lib/features/matches/widgets/match_lineups.dart:119`
     (`entry.slot.isCaptain ?? false`). Это поле другого типа — `LineupSlot.isCaptain`
     (`mobile/lib/api/models/lineup_slot.dart:26`, всё ещё `bool?` в дженериться клиенте),
     сериализатор для лайнапов матча этот этап не трогал (нет в `git diff 1201627 --stat`).
     Не осиротело — просто вне области этапа. Отмечено в «осознанно оставлено».
   - `squad_layout.dart:112` (`(a.benchOrder ?? benchSize).compareTo(...)`) — `benchOrder`
     остался `required int?` (нулевой для стартового состава), это не защита от
     ставшего-ненулевым поля, а обработка легитимного `null`. Не мёртвый код.
   - `playerIdWhere` (хелпер, `squad_layout.dart:116`) — по-прежнему вызывается в двух местах
     (`squad_draft.dart:105-106`, `squad_layout.dart:64-65`). Не осиротел.

3. **`backend/apps/catalog/kits.py`, `setup_team_kits`, `TeamAdmin`.**
   - `resolve_kit` (kits.py) — используется в `backend/apps/catalog/serializers.py`
     (`KitColorMixin.get_kit_primary_color/get_kit_secondary_color`) и в тестах
     `backend/tests/test_catalog_team_kits.py`. Не мёртв.
   - `setup_team_kits` (management command) — вызывается из
     `backend/apps/providers/management/commands/seed_mock.py:61` и напрямую из тестов
     (`call_command("setup_team_kits", ...)` в `test_catalog_team_kits.py`). Не мёртв.
   - `TeamAdmin` — зарегистрирован через `@admin.register(Team)` в
     `backend/apps/catalog/admin.py`; Django admin подхватывает регистрацию по декоратору
     (не по прямому импорту символа), это штатный механизм — не мёртвый код.
   - `kit_primary_color` / `kit_secondary_color` (поля модели + миграция `0007_...`) —
     используются в `kits.py`, `setup_team_kits.py`, `admin.py`, сериализаторах, тестах и
     мигрируют в `docs/openapi.yaml` / Dart-модели (`team.dart`, `team_short.dart`). Полный
     путь модель → команда/резолвер → сериализатор → схема → клиент подтверждён.

4. **Локали и ассеты** — этап их не трогал (нет строк в `git diff 1201627 --stat` по
   `mobile/lib/l10n/` или ассетам); соответствующей проверки не требовалось.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `mobile/lib/features/matches/widgets/match_lineups.dart:119` — `entry.slot.isCaptain ?? false`
  на `LineupSlot.isCaptain` (`bool?`, отдельная от `SquadPlayer` модель). Выглядит похоже на
  паттерн, который этап убрал в `SquadPlayer`, но это другой контракт (лайнапы матча), который
  этот этап не менял, — контракт там всё ещё честно nullable. Трогать не должен fix-loop.
- `mobile/lib/features/fantasy/data/squad_layout.dart:112` — `a.benchOrder ?? benchSize` —
  легитимная обработка `null` у стартового состава, не защита от типа, который стал
  ненулевым.
- `FantasySquad` (модель и её использование в `backend/apps/fantasy/teams.py`) — не мертва,
  этап убрал только её прямую сериализацию через `ModelSerializer`, не саму модель.
