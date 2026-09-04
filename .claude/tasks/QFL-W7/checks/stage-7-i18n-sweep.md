# i18n sweep — QFL-W7, этап 7 «Настройки пушей в профиле»

База сравнения: `git diff 85bb026` + неотслеживаемые файлы этапа.
Механизм: mobile ARB `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` (kk — шаблон/дефолт), генерируемые `app_l10n*.dart` (gitignored, локально пересобраны и синхронны).

## Результат

Находок нет. Диф этапа чист: новый экран целиком идёт через `AppL10n`, все 15 новых ключей заведены во все три ARB одинаковым набором, время тихих часов форматируется через `MaterialLocalizations`, ключи категорий пушей — контрактные строки enum'а, а не пользовательский текст.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | находок нет | — | — | — |

## Что смотрел

- **Новый экран** `mobile/lib/features/profile/push_settings_screen.dart` (378 строк) — построчно: каждый `Text(...)` берёт строку из `AppL10n.of(context)` (`l10n.pushSettingsTitle`, `pushSettingsCategoriesTitle`, `pushCategoryDeadline[Note]`, `pushCategoryPoints`, `pushCategoryGoals`, `pushCategoryMatchStartEnd`, `pushCategoryLineups`, `pushQuietHoursTitle/From/To/Note`, `pushSettingsSaveFailed`, `pushSettingsSystemOffTitle/Body`) либо переиспользует существующий `accountRequiredTitle` (уже был в ARB до этапа, используется и в `core/auth/account_guard.dart` — дубликат ключа не заведён). Хардкода нет.
- **Новый виджет** `mobile/lib/features/profile/widgets/club_sheet.dart` — общий `ClubRow`/`_ClubSheet`, вынесенный из `favorite_club_selector.dart`. Использует только уже существующие ключи `profileFavoriteClubEmpty`, `profileFavoriteClubTitle`, `profileFavoriteClubClear` (искал дубликат перед тем, как считать нормальным — ключи те же самые, что были у инлайновой `_ClubSheet` в `favorite_club_selector.dart` до рефакторинга, новых строк не добавлено).
- **`mobile/lib/core/settings/push_preferences.dart`** (новый) — `apiTimeFromMinutes` / `minutesFromApiTime` работают со строкой контракта (`"22:00"`), это формат API (`quiet_hours_start/end`), а не пользовательская копия — не флагую как «формат без локали»: на экран это значение не идёт, идёт только в тело запроса.
- **Три ARB-файла**, диф `85bb026..HEAD`: добавлено ровно 15 ключей, идентичным списком, во все три файла (`pushSettingsTitle`, `pushSettingsCategoriesTitle`, `pushSettingsSystemOffTitle`, `pushSettingsSystemOffBody`, `pushCategoryDeadline`, `pushCategoryDeadlineNote`, `pushCategoryPoints`, `pushCategoryGoals`, `pushCategoryMatchStartEnd`, `pushCategoryLineups`, `pushQuietHoursTitle`, `pushQuietHoursNote`, `pushQuietHoursFrom`, `pushQuietHoursTo`, `pushSettingsSaveFailed`). Каждый ключ несёт `@description`. Пропусков нет ни в одном языке.
- **Генерируемые `app_l10n_{kk,ru,en}.dart` / `app_l10n.dart`** — не в git (см. `mobile/.gitignore`: `/lib/l10n/app_l10n.dart`, `/lib/l10n/app_l10n_*.dart`), локально пересобраны и содержат все 15 геттеров синхронно с ARB (`grep pushSettingsTitle` — нашёл во всех четырёх файлах) — не расхождение репозитория.
- **Тихие часы — форматирование времени**: `_QuietHours` берёт `MaterialLocalizations.of(context).formatTimeOfDay(...)` (строки 252, 282, 297), а не собирает строку руками (`'$hour:$minute'` — эта сборка есть только в `apiTimeFromMinutes`, для API, не для экрана). Это штатный механизм Flutter, locale-aware, — ровно то, что требовала спецификация этапа. `supportedLocales`/`localizationsDelegates` в `mobile/lib/app.dart` не менялись этим этапом (уже включают `GlobalMaterialLocalizations.delegate` до этапа) — вне дифа, не флагую.
- **Ключи категорий пушей** (`PushCategoryKey` в `push_preferences.dart`: `deadline_24h`, `deadline_1h`, `my_players_points`, `favorite_team_goals`, `match_start_end`, `lineups`) — это `.key` enum'а, зеркало реестра бэкенда `apps/devices/push_categories.py`, используются только как ключи карты `Device.push_settings` в JSON-теле запроса. На экран не попадают: заголовок тумблера всегда берётся из отдельного `l10n.pushCategory*`-геттера. Это контрактные идентификаторы, не пользовательская копия — не флагую.
- **Динамическая склейка ключей** — не встретилась: все обращения к `AppL10n` — прямые геттеры (`l10n.pushCategoryDeadline` и т.п.), ни одной конкатенации вида `'pushCategory' + code`.
- **Плюрализация руками** — не встретилась: шесть категорий и две границы тихих часов — фиксированный набор, количественных форм в этом дифе нет.
- **Склейка перевода из кусков** — не встретилась: тексты типа `pushCategoryDeadlineNote` («За сутки и за час» / «24 сағат және 1 сағат бұрын» / «A day before and an hour before») — цельные готовые строки в каждом ARB, не собраны через `+`.
- Остальные изменённые файлы дифа (`device_registry.dart`, `push_controller.dart`, `app_router.dart`, `app_routes.dart`, `settings_providers.dart`, `settings_store.dart`, `sign_in_controller.dart`, `profile_providers.dart`, `profile_screen.dart`) — проверены на предмет новых `Text`/`SnackBar`/`title:` с литералами: пользовательских строк не добавляют (только doc-комментарии на русском, что соответствует конвенции репозитория, и один новый `ListTile` в `profile_screen.dart`, использующий уже посчитанный `l10n.pushSettingsTitle`).

## Сводка по языкам

- kk (шаблон/дефолт): +15 ключей
- ru: +15 ключей
- en: +15 ключей
- Расхождений нет — три языка полностью синхронны по этому этапу.

## Осознанно не переводится

- `PushCategoryKey.key` (`deadline_24h`, `deadline_1h`, `my_players_points`, `favorite_team_goals`, `match_start_end`, `lineups`) — контрактные идентификаторы карты `Device.push_settings`, зеркалят бэкенд-реестр `apps/devices/push_categories.py`, на экране не показываются.
- `apiTimeFromMinutes`/`minutesFromApiTime` формат `"HH:MM"` — формат API-контракта (`quiet_hours_start/end`), не пользовательская копия.
- Doc-комментарии в коде (везде по-русски) — конвенция репозитория (CLAUDE.md, раздел «Язык»), не пользовательский текст.
