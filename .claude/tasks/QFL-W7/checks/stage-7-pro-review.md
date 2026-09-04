# QFL-W7 · Этап 7 «Настройки пушей в профиле» — pro-review

База сравнения: `git diff 85bb026` + untracked (mobile/lib, mobile/test). Бэкенд, landing не тронуты.
Проверено: полное чтение всех изменённых/новых файлов (не только хунков), сверка с backend
(`push_categories.py`, `serializers.py`, `services.py`) на предмет ключевого требования этапа
(тело регистрации несёт `quiet_hours_*`/`favorite_team`/`push_settings` при каждой регистрации),
дедуп-сверка новых символов со списком существующих `core/push/*`, живой прогон
`flutter analyze` (0 issues) и `flutter test` (483 passed, 1 skipped — совпадает с STAGES.md),
проверка ARB на всех трёх языках (15 новых ключей × kk/ru/en, JSON валиден).

## Итог по severity
- 🔴 critical: 0
- 🟠 major: 0
- 🟡 minor: 0
- ⚪ nit: 2

## Находки
- ⚪ nit — `mobile/lib/features/profile/push_settings_screen.dart:205` (комментарий у `_CategoryTile`): доккомментарий утверждает «Гостю тумблер показывает „включено“» безусловно, но код не форсирует `value=true` для заблокированных категорий — он показывает реальное `preferences.isOn(...)`, которое может быть `false`, если устройство раньше было привязано к аккаунту, там категорию выключили, а потом вышли (push_settings при detach не чистится, `services.py::detach_device`). Поведение при этом корректно (отражает реальное состояние на бэкенде), только комментарий вводит в заблуждение. Фикс: смягчить формулировку («обычно включена, если категорию не выключали заранее») или явно решить, форсировать ли `true` визуально для заблокированных тумблеров.
- ⚪ nit — `mobile/lib/features/profile/push_settings_screen.dart:154-171` (`_save`): `status` читается до `await savePreferences(...)`, поэтому в теоретическом окне между открытием экрана и завершением `PushController.start()` (`status == PushStatus.idle`, разрешение ещё не запрошено) неудачная попытка сохранить покажет снек «не сохранилось», хотя реальная причина — пуш-слой ещё не поднят, а не отказ сети. Не воспроизводится в текущих тестах и маловероятно на практике (профиль открывается заметно позже первого кадра), но стоит держать в уме, если экран станет достижим раньше `start()`.

## Что проверено
Диф этапа 7 (`core/settings/push_preferences.dart`, `settings_store.dart`/`settings_providers.dart`,
`push_settings_screen.dart`, `widgets/club_sheet.dart`, `device_registry.dart`, `push_controller.dart`,
`profile_providers.dart`/`profile_screen.dart`, `favorite_club_selector.dart`, `sign_in_controller.dart`,
роутер, ARB kk/ru/en, все тестовые файлы) прочитан целиком; ключевой контракт «зеркало → тело
регистрации → бэкенд-мердж» сверен построчно с `push_categories.py`/`serializers.py`/`services.py` и
подтверждается модульным и виджет-тестом-регрессией; сценарий переноса клуба гостя при входе
(решение 4 kickoff) покрыт end-to-end виджет-тестом полного флоу входа; дедуп новых символов
(`PushPreferences`, `PushCategoryKey`, `pushPreferencesFrom`, `ClubRow`/`ClubSheet`/`chooseClub`) —
конфликтов и почти-дублей с существующими `core/push/*` не найдено, дублирование `_ClubSheet`/`_Choice`
у `favorite_club_selector.dart`, наоборот, устранено (перенесено в общий виджет); `flutter analyze` и
`flutter test` прогнаны локально и подтверждают заявленное в STAGES.md (0 issues, 483 passed).

## Вердикт
**Approve**
