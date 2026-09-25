# pro-review — QFL-W12, этап 5 «XP-уровни»

База: `51e051e` (конец этапа 4) → рабочее дерево (включая untracked).
Файлы: `backend/apps/fantasy/levels.py` (new), `backend/apps/fantasy/management/commands/setup_fantasy_levels.py` (new),
`backend/apps/fantasy/migrations/0017_fantasylevel.py` (new), `backend/tests/test_fantasy_levels.py` (new),
`backend/apps/fantasy/models.py`, `backend/apps/fantasy/admin.py`, `backend/apps/accounts/serializers.py`,
`docs/openapi.yaml`, `mobile/lib/api/{export.dart,models/me.dart,models/patched_me.dart}` (сгенерировано, не ревьюилось детально),
`mobile/lib/features/profile/profile_screen.dart`, ARB (kk/ru/en), мобильные тесты + `mobile/test/support/fixtures.dart`.

## Прогнано
- `docker compose exec web pytest tests/test_fantasy_levels.py` — 18 passed.
- `docker compose exec web pytest tests/test_accounts_auth_api.py tests/test_accounts_admin.py tests/test_api_contract.py tests/test_api_reference.py tests/test_fantasy_models.py` — 104 passed (регрессий на /me/ и контракте OpenAPI нет).
- `docker compose exec web sh -c "ruff check ... && ruff format --check ..."` на всех тронутых backend-файлах — чисто.
- `docker compose exec web mypy` на тех же файлах — чисто, strict.
- `docker compose exec web python manage.py makemigrations --check --dry-run` — no changes detected (миграция 0017 полная).
- `flutter analyze` — 0 issues.
- `flutter test` по пяти тронутым mobile-тестовым файлам (включая `profile_account_test.dart`) — 53 passed.

## Находки

Критических, мажорных и минорных находок нет. Адверсариальная проверка (сумма по всем сериям,
отрицательный итог, пустая шкала, верхняя ступень, правка порога без релиза, локализация имени,
дедуп с `FixtureDifficultyLevel`/`reuse_baseline`, радиус изменения `models.py`/`serializers.py`,
консолидация фикстур `me()`/`accountLevel()`) не вскрыла воспроизводимых сценариев — конкретно:

- `levels.py`: `total_points_of` агрегирует `Sum("total")` по `team__user_id` без фильтра по серии — соответствует критерию «сумма за ВСЕ серии», подтверждено тестом `test_level_counted_from_sum_over_all_series` (две серии, сумма 55). `level_for` — «наибольший достигнутый порог, иначе первая ступень» — корректно даёт первый уровень и на нуле, и в минусе (штраф трансферов), и когда админ поднял нижний порог выше нуля; все три сценария есть в тестах.
- `next_points_from` у верхней ступени гарантированно `None`, а не «следующий, который меньше текущего» — проверено конструкцией (`ahead = [l for l in scale if l.points_from > current.points_from]`) и тестом `test_top_level_has_no_next`; на клиенте `next - level.totalPoints` в `_LevelTile` поэтому не может уйти в отрицательное/ноль.
- `FantasyLevel.clean()` (инвариант «номер уровня растёт вместе с порогом») не вызывается на голом `save()`/`update_or_create` — осознанно, по прецеденту `ScoringRules`/`FantasyPhase`: путь редактирования человеком — админ-форма (`full_clean()` вызывается Django ModelForm), у команды заполнения по построению нет способа их переставить. `UniqueConstraint(points_from, deferrable=DEFERRED)` корректно допускает промежуточное состояние при пересборке шкалы командой — подтверждено `test_setup_command_restores_thresholds_shifted_down`.
- Контракт аддитивный: `Me`/`PatchedMe` в `docs/openapi.yaml` получили `level` как `readOnly`, `PATCH .../me/` с полем `level` в теле не падает и не пишет его (`test_patch_me_ignores_the_level_it_was_given`) — SerializerMethodField на запись не читается, отдельного write-пути нет.
- Дедуп: сверено с `FixtureDifficultyLevel` (образец из задания) и с инвентарём прошлых этапов W12 (`battle.py`, `setup_fantasy_phases`, club-battle виджеты) — новый код не пересекается ни с тем, ни с другим; `localized_name`/паттерн «нельзя наследовать `LocalizedNameModel`» переиспользован, а не продублирован.
- Радиус изменения: `models.py` — только аддитивный класс в конце файла, импорт `localized_name` уже использовался в модуле условно (был доступен через `models_base`), новых импортёров вне области задачи нет (`grep` на `AccountLevel`/`level_of`/`total_points_of` — только `levels.py` и `serializers.py`). `serializers.py` меняет `MeSerializer` — единственный потребитель `Me`/`PatchedMe` в мобильном коде читает поля по имени (`me?.phone`, `me?.level`), новое поле не ломает существующие обращения.
- i18n: `profileLevelPoints`/`profileLevelToNext`/`profileLevelTop` добавлены во все три ARB (kk — шаблон с полными `@`-метаданными и корректной казахской плюрализацией one=other; ru — three-way plural one/few/many/other; en — one/other); хардкода строк в `_LevelTile`/`profile_screen.dart` нет.
- Консолидация фикстур `me()`/`accountLevel()` в `mobile/test/support/fixtures.dart` действительно заменила локальные `_me()` в пяти файлах (`sign_in_test.dart`, `leagues_test.dart`, `favorite_club_test.dart`, `push_settings_test.dart`, `profile_account_test.dart`) без потери покрытия — все пять файлов прогнаны и зелёные.

## Вердикт

**Approve.**

Что сделано хорошо: уровень действительно нигде не материализуется (только `Sum` + сравнение со шкалой), что и требует критерий «правка порога — без релиза» — и это прямо покрыто тестом, а не декларируется в докстроке; шкала по образцу `FixtureDifficultyLevel`, но без слепого копирования (глобальность, отсутствие цвета — оба решения обоснованы и соответствуют §11); тесты покрывают все четыре формулировки критериев приёмки дословно, включая стыковые случаи (минус, верхняя ступень, пустая шкала, PATCH с чужеродным полем); фикстура-рефакторинг мобильных тестов сделан в этом же этапе, а не отложен.

Главный риск — не в этом дифе: калибровка порогов (0/40/120/260/450) основана на одном туре одного стенда (31 аккаунт), что осознанно зафиксировано в докстроке/STAGES.md как временное — это продуктовый, не инженерный риск.

Проверено: backend-логика уровня и её тесты (pytest, ruff, mypy, migrations --check), сериализация `/me/` и синхронность `docs/openapi.yaml`, мобильный экран профиля и его локали (flutter analyze + flutter test), консолидация тестовых фикстур, дедуп с `FixtureDifficultyLevel` и с инвентарём прошлых этапов W12.
