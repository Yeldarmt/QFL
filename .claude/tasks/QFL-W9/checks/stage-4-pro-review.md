# QFL-W9 · Этап 4 «Форма клуба» — pro-review

База сравнения: `git diff 1201627` (коммит этапа 3) vs рабочее дерево. 31 файл, +423/−45.
Область: backend (модели/сериализаторы/админка/команда/тесты) + сгенерированный Dart-клиент
и его фолбэки в mobile-тестах. `logic-only`.

## Прогон команд (по `pipeline.config.md`)
- `ruff check . && ruff format --check .` — чисто (217 файлов).
- `mypy .` — чисто (217 файлов, strict).
- `python manage.py makemigrations --check --dry-run` — `No changes detected`.
- `pytest` (backend) — всё зелено (100%, локально дублирует baseline 877).
- `flutter analyze` (mobile) — `No issues found!`.
- `flutter test` (mobile) — `All tests passed!` (547, 1 skip — `live`-сьют, как и в baseline).

## Разобранное и адверсариально перепроверенное

- `backend/apps/catalog/kits.py` (`resolve_kit`): цепочка «форма → фирменный цвет →
  нейтральный» плюс защита «отделка не совпадает с заливкой» (регистронезависимо через
  `.upper()`) и отдельный разбор случая двух белых. Прогнал руками все ветки
  (`test_the_trim_never_equals_the_shirt`, включая белый-на-белом) — сходится.
- `setup_team_kits.py`: идемпотентность через `if team.kit_primary_color: continue` —
  не отличает «заполнено прогоном» от «поправлено админкой», что и требуется (не трогает
  ручную правку). Разрыв ничьей `_most_common` — детерминированный (min по алфавиту).
  Сезон по умолчанию — последний в базе, тем же приёмом что `setup_standing_zones`.
- `ingest/mappers.py` — не тронут; `kit_*` не проникли в `_apply_updates` (проверено
  `test_ingest_does_not_repaint_the_kit` и прямым grep).
- `fantasy/teams.py`: `SquadRow`/`_squad_rows` берут клуб из замороженного `PlayerPrice.club`
  одним доп. запросом на весь состав (не N+1), `.get()` вместо индекса — корректно переживает
  снятую цену игрока (тест `test_a_player_without_a_price_keeps_his_place_in_the_squad`).
  Клуб берётся именно из `PlayerPrice` (unique `series+player`), а не из `Player.team` —
  подтверждено тестом на перешедшем игроке.
- Контракт: `SquadPlayerSerializer` → `Serializer[SquadRow]`, `club`/`is_captain`/
  `is_vice_captain`/`bench_order` стали `required` в схеме — `docs/openapi.yaml` и
  Dart-модели (`squad_player.dart`, `team.dart`, `team_short.dart`) перегенерированы в этом
  же дифе, поля `required` совпадают по всем трём местам. Фолбэки на `?? false` убраны в
  `squad_draft.dart`/`squad_layout.dart` (стали безусловными `bool`), что и требовалось —
  не оставлено мёртвых `??` веток.
  Все mobile-тесты, где раньше собирался `SquadPlayer` без `club`, поправлены (12 файлов) —
  проверил, что не осталось мест, ломающих сборку из-за нового `required` поля.
- Админка `TeamAdmin`: `has_add_permission`/`has_delete_permission` запрещены (клуб заводит
  только ingest), `readonly_fields` запирает имя и фирменные цвета, редактируется только
  пара `kit_*`. Дедуп с `setup_team_genitives`/аналогичным паттерном подтверждён — обходит
  `DataProvider`/`ingest` тем же приёмом.
- Дедуп с остальными этапами недели (`stand_media.py`, `seed_mock_media.py`, `audit_media.py`,
  `PlayerAvatar`) — пересечений нет: этап 4 работает с цветом клуба (`Team.kit_*`, `kits.py`),
  а не с фото/аватарами игроков; общих имён/паттернов не нашёл.

## Находки

Ни одного подтверждённого замечания после адверсариальной проверки. Рассмотренные и
отброшенные кандидаты:
- «`_squad_rows` тянет `select_related("player__team")`, которым `SquadPlayerSerializer`
  больше не пользуется (клуб теперь из `PlayerPrice`)» — не введено этим дифом: строка
  `select_related` не менялась, а `player__team` не читался и до этапа (старый
  `ModelSerializer[FantasySquad]` тоже не отдавал `Player.team`). Вне области этапа —
  оставляю на дальнейший dead-code проход, не флагую как finding этого этапа.
- «Белая форма при `kit_primary_color == secondary_color == NEUTRAL_KIT_PRIMARY` (серый
  на серый)» — комбинация данных, которую заготовка `setup_team_kits` и реальные протоколы
  не производят (нейтральный серый не встречается как цвет комплекта КПЛ, по замеру этапа 1);
  сценарий вход→дефект не строится на реальных данных, выкинул.

## Вердикт

**Approve.**

Хорошо сделано: разрешение цвета вынесено в один серверный модуль с явной защитой от
«отделка = заливка» и «оба белые»; идемпотентность заготовки и неприкосновенность ручной
правки покрыты тестами напрямую под критерии приёмки; расширение скоупа на
`SquadPlayerSerializer` сделано без N+1 и с явным тестом на замороженный клуб; контракт и
Dart-клиент перегенерированы синхронно, фолбэки на клиенте почищены от `??`.

Что проверено: все изменённые файлы прочитаны целиком; `ruff`/`mypy`/`makemigrations --check`/
`pytest` (backend) и `flutter analyze`/`flutter test` (mobile) прогнаны и зелены; сверка с
`reuse_baseline` (медиа-модули этапов 1–3) — дублей не найдено; критерии приёмки этапа 4 из
`STAGES.md` пройдены по каждому пункту тестами.
