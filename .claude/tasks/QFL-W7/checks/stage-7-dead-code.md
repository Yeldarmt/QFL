# QFL-W7 · этап 7 «Настройки пушей в профиле» — dead-code

База сравнения: `git diff 85bb026` (working tree, этап не закоммичен).

## Итог

0 удалить / 0 под вопросом.

Осиротевших символов, файлов, ключей локалей и ассетов из-за этого дифа не найдено.

## Что проверено

**`favorite_club_selector.dart` после выноса листа в `club_sheet.dart`:**
- `_Choice` и `_ClubSheet` (старые приватные классы) физически удалены из файла и не всплывают больше нигде: `grep -rn "_Choice\b|_ClubSheet\b" lib test` — 0 совпадений вне `club_sheet.dart` (там они пережили ренейм в публичные `ClubChoice`/остались приватным `_ClubSheet`, но уже в новом файле).
- Импорты `core/theme/app_spacing.dart` и `core/widgets/club_logo.dart`, убранные из `favorite_club_selector.dart` — не осиротевшие модули: `app_spacing.dart` используется в 18+ других файлах (`app_theme.dart`, виджеты профиля/каталога/лиг и т.д.), `club_logo.dart` — в 9 других экранах/виджетах (`team_screen.dart`, `player_screen.dart`, `standings_table.dart`, `match_card.dart` и др.), плюс оба теперь используются в самом `club_sheet.dart`. Файлы живые, просто переехала точка использования.
- Локали `profileFavoriteClubEmpty/Title/Clear/Failed`, которые раньше читались прямо в `favorite_club_selector.dart` — переехали в `club_sheet.dart` (Title/Empty/Clear) и остались в `favorite_club_selector.dart` (Failed), нигде не потеряны: все 4 ключа находятся `grep -rn "l10n\.profileFavoriteClub"` в живом коде.

**Новые 15 ключей ARB (`app_kk/ru/en.arb`):** diff по каждому файлу — чистые вставки (`+60 −0` в каждом из трёх, итого `+180 −0`, ни одной удалённой строки). Проверены все 15 ключей `grep -rl "l10n\.<key>" lib` — у каждого ≥1 живой call-site в `push_settings_screen.dart` (`pushSettingsTitle` встречается дважды — экран и строка перехода в `profile_screen.dart`).

**`AppRoutes` / роутер:** новая константа `AppRoutes.pushSettings` используется в `profile_screen.dart` (переход) и матчится вложенным `GoRoute(path: 'push', ...)` в `app_router.dart`. Не осиротевшая.

**Переиспользованные символы после рефакторинга `device_registry.dart`/`push_controller.dart`:**
- `DeviceRegistry.register` сменил сигнатуру `Future<void>` → `Future<Device>`; единственный вызывающий — `push_controller.dart:198` (`grep -rn "\.register(" lib test`), обновлён в том же дифе.
- `apiTimeFromMinutes`/`minutesFromApiTime` (новые хелперы в `push_preferences.dart`) используются оба в `device_registry.dart`, других определений/дублей нет.
- Старый развёрнутый doc-комментарий про «два следствия» в `deviceRegistration` заменён более коротким — это правка документации, не код; хвостов не оставляет.

**Недостижимый код в изменённых функциях:** просмотрены все гит-хунки дифа (`push_controller.dart`, `device_registry.dart`, `settings_store.dart`, `settings_providers.dart`, `sign_in_controller.dart`, `profile_providers.dart`) — новые `return`/ранние выходы (`if (token == null) return false;`, `if (club == null) return;` и т.п.) не оставляют мёртвых хвостов: в каждом случае это единственная точка выхода из соответствующей ветки, код после неё — новый, не осиротевший.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `_ClubSheet` в `club_sheet.dart` остаётся приватным (не публичный API модуля) — используется только через `chooseClub()` внутри того же файла; это ожидаемая инкапсуляция, не мёртвый код.
- `mobile/test/features/profile/favorite_club_test.dart` не тронут этим дифом и не входит в область проверки (файл не в `git diff 85bb026 --stat`); поверхностно сверен — тестирует `FavoriteClubSelector` через публичное поведение экрана (текст "Таңдалмаған" → выбор клуба), которое рефакторинг листа не поменял, так что тест не осиротел.
