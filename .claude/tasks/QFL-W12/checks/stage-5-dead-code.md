# Dead-code — QFL-W12, этап 5 «XP-уровни»

База сравнения: `51e051e` → рабочее дерево (включая untracked: `backend/apps/fantasy/levels.py`,
`backend/apps/fantasy/management/commands/setup_fantasy_levels.py`,
`backend/apps/fantasy/migrations/0017_fantasylevel.py`, `backend/tests/test_fantasy_levels.py`,
`mobile/lib/api/models/account_level.dart`).

## Итог: 0 удалить / 0 под вопросом

Ничего не осиротело. Единственная зона реального риска — снос локальных фикстур `_me()` в
пяти mobile-тестах — сведена аккуратно: осиротевших хелперов, неиспользуемых импортов и
мёртвых параметров не найдено.

## Проверено (находок нет)

| # | Что смотрел | Как проверено | Результат |
|---|---|---|---|
| 1 | Локальные `Map<String, Object?> _me()` в `favorite_club_test.dart`, `leagues_test.dart`, `push_settings_test.dart` (удалены), инлайн-карта `/me/` в `sign_in_test.dart`, `profile_account_test.dart` (заменена) | `grep -rn "Map<String, Object?> _me" mobile/test --include="*.dart"` — 0 совпадений (единственный `_me`-паттерн в репо — не связанный `_meeting()` в `club_battle_screen_test.dart`, этап 2); `grep -rn "_me(" mobile/test` — вызовов не осталось | Хелперы удалены полностью, вызовов не осталось |
| 2 | Все call-сайты `_mePath: _me(...)` / инлайн-карта заменены на `me(...)` / `accountLevel(...)` из `fixtures.dart` | `grep -rn "\bme(" mobile/test --include="*.dart"` — все 7 вызовов (`sign_in_test.dart:20`, `leagues_test.dart:450`, `favorite_club_test.dart:44,50`×2, `push_settings_test.dart:60`, `profile_account_test.dart:13,119`) резолвятся к новому `me()` в `fixtures.dart:596`; `accountLevel(` — 2 вызова (тест + сам билдер) | Переезд полный, дублей не осталось |
| 3 | Импорт `fixtures.dart` в файлах, где раньше своей копии `_me()` не требовалось | Построчный `sed -n '1,20p'` по `favorite_club_test.dart`, `leagues_test.dart`, `push_settings_test.dart`, `profile_account_test.dart`, `sign_in_test.dart` — импорт присутствует везде, где вызывается `me()`/`accountLevel()` | Неиспользуемых/отсутствующих импортов нет |
| 4 | Параметр `favoriteTeam` у нового `me()` — использовался только в `leagues_test.dart`/`favorite_club_test.dart` до слияния, не стал ли мёртвым для остальных вызывающих | Все места собраны в общем `me({favoriteTeam, phone, displayName, level})` — сигнатура одна на всех потребителей, ни один параметр не остался без хотя бы одного вызывающего (`favoriteTeam` — `favorite_club_test.dart`; `displayName` — `sign_in_test.dart`, `profile_account_test.dart`; `level` — `profile_account_test.dart`) | Мёртвых параметров нет |
| 5 | Локали `profileLevelPoints`, `profileLevelToNext`, `profileLevelTop` (добавлены в три ARB) | `git diff 51e051e -- mobile/lib/l10n/arb/app_ru.arb` (аналогично kk/en) — все три ключа новые; `grep` по `profile_screen.dart` подтверждает вызовы `l10n.profileLevelPoints(...)`, `l10n.profileLevelToNext(...)`, `l10n.profileLevelTop` | Ключи новые и используемые, осиротевших нет |
| 6 | Новые backend-символы (`FantasyLevel`, `levels.py::total_points_of/level_for/level_of/AccountLevel`, `AccountLevelSerializer`, `setup_fantasy_levels`, миграция 0017) — только добавлены, не заменяют старый код | Прочитаны файлы целиком; `models.py` diff — единственное изменение существующего кода — добавленный импорт `localized_name` (используется в новом `FantasyLevel.name`), ничего не удалено | Файлы новые целиком — не могут осиротеть по определению скилла |
| 7 | Сгенерированный Dart-клиент (`account_level.dart`, `me.dart`, `patched_me.dart`, `export.dart`) — не осталось ли поля/экспорта без чтения после правки сериализатора | `grep -rn "\.level\b\|\.name\b\|nextPointsFrom\|totalPoints" mobile/lib/features/profile/profile_screen.dart` — `level.name`, `level.nextPointsFrom`, `level.totalPoints` читаются в `_LevelTile` | Поля контракта, нужные экрану, используются; см. «осознанно оставлено» по остальным |

## Осознанно оставлено

- `AccountLevel.nameKk / nameRu / nameEn` (`mobile/lib/api/models/account_level.dart`) и зеркальные `name_kk/name_ru/name_en` в `AccountLevelSerializer` (`backend/apps/accounts/serializers.py`) — экран профиля читает только локализованный `name` (`profile_screen.dart` → `_LevelTile.title: Text(level.name)`), тройка полей нигде в mobile-коде не читается (`grep -rn "nameKk\|nameRu\|nameEn" mobile/lib` вне `api/models/` — 0 совпадений). Не находка: ровно так же устроен прецедент `FixtureDifficultyLevelSerializer`/`fixture_difficulty_level.dart` (`name_kk/name_ru/name_en` там тоже не читаются виджетом `opponent_label.dart`, читается только `name`) — тройка полей это осознанный резерв смены языка в офлайне (§3.4), подтверждённый структурно идентичным прецедентом в этом же репозитории.
- `AccountLevel.level` (номер ступени, int) и `AccountLevel.pointsFrom` — не читаются в `profile_screen.dart` (виджет использует только `name`, `nextPointsFrom`, `totalPoints`), но это поля сгенерированного OpenAPI-клиента, зеркалящие серверный контракт 1:1 (§11: «Dart-модели и клиент только генерируются»); удалять вручную из `models.py`/сериализатора нельзя — источник правды контракта regenerates их всегда. Не дифф-мусор: поля добавлены самим этим этапом, а не осиротели из-за него.
- `level_for()` в `backend/apps/fantasy/levels.py` — публичная функция модуля, вызывается из `level_of()` того же файла и напрямую из `backend/tests/test_fantasy_levels.py` (не входит в scope пересборки этого отчёта дальше — тестовый файл целиком новый, не проверялся на живость по определению скилла: не может осиротеть, только что добавлен).

## Под вопросом

Пусто — все находки по границе дифа удалось подтвердить или опровергнуть за разумное время.
