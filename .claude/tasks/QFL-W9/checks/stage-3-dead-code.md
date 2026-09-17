# Dead code — QFL-W9, этап 3 «Фото и силуэт игрока в приложении»

База сравнения: `ff4e30b..HEAD` (working tree) + untracked-файлы этапа, перечисленные в задаче.

## Итог

0 удалить / 0 под вопросом.

Ничего не осиротело. Диф этапа заменил `ClubLogo`/номер-в-`leading` на `PlayerAvatar`/номер-в-`trailing`
в двух местах, но во всех случаях замещённые символы остались с живыми вызовами в других местах кода —
проверено ниже по каждому пункту из задания.

## Проверено по пунктам задания

| # | Символ | Где смотрел | Результат | Как проверено |
|---|---|---|---|---|
| 1a | `ClubLogo` (виджет) | `mobile/lib/features/fantasy/widgets/player_picker_sheet.dart` — импорт и вызов убраны из `leading` | **живой** | `grep -rn "ClubLogo("` по `mobile/lib` — 10 живых call-site вне класса-определения: `standings_table.dart:127`, `player_screen.dart:125` (лого команды, не игрока — не путать с новым `PlayerAvatar` в том же файле), `team_screen.dart:134`, `team_list.dart:30`, `match_card.dart:65`, `league_card.dart:81`, `match_header.dart:114`, `club_sheet.dart:53,98`, `squad_share_card.dart:145`. Импорт `club_logo.dart` держат 10 файлов lib + тесты. |
| 1b | `ClubMonogram` | тот же диф не трогает его напрямую, но он внутри `ClubLogo` | **живой** | `ClubMonogram` используется внутри `club_logo.dart:60` (`ClubLogo` рисует его как фолбэк) — раз `ClubLogo` жив, жив и он; плюс отдельные прямые упоминания в тестах (`club_monogram_test.dart` и др.). |
| 1c | `AppSizes.clubLogoRow` | убран из `player_picker_sheet.dart` (был `size: AppSizes.clubLogoRow` в `ClubLogo`) | **живой** | `grep -rn "clubLogoRow"` — используется в `league_card.dart:85` и дважды в `club_sheet.dart:57,102`. |
| 2 | `AppSpacing.xxl` | убран из `squad_list.dart` (был `SizedBox(width: AppSpacing.xxl)` в `leading`) | **живой** | `grep -rn "AppSpacing.xxl"` по `mobile/lib` и `mobile/test` — 10 живых мест: `status_view.dart`, `team_screen.dart`, `join_league_screen.dart`, `match_header.dart`, `match_lineups.dart`, `match_timeline.dart` (×2), `points_screen.dart`, `team_creation_form.dart`, плюс `test/core/update/update_gate_test.dart`. |
| 3a | `AppSizes.playerAvatarRow` | новый токен | **используется** | Единственный явный референс — дефолтное значение параметра `size` в `player_avatar.dart:27`. `squad_list.dart` и `player_picker_sheet.dart` вызывают `PlayerAvatar(photoUrl: ...)` без явного `size` → берут дефолт, то есть токен реально работает в обоих новых call-site, просто неявно. Не «мёртвый», но неочевидный путь использования отмечаю отдельно ниже. |
| 3b | `AppSizes.playerPhotoLarge` | новый токен | **живой** | `grep -rn "playerPhotoLarge"` — используется в `player_screen.dart:120` (`PlayerAvatar(size: AppSizes.playerPhotoLarge)` в шапке карточки). |
| 4a | `stand_media.LARGE_SIZE` | новый модуль | **живой** | `grep -rn "LARGE_SIZE"` — потребитель: `seed_mock_media.py:51` (продакшн-код команды), не только тест. |
| 4b | `stand_media.AVATAR_SIZE` | новый модуль | **живой** | Потребитель: `seed_mock_media.py:50` (продакшн-код). Тесты (`test_stand_media.py:113,117,126`) используют его дополнительно, не единственно. |
| 4c | `stand_media.SUBDIR` | новый модуль | **живой** | Потребитель: `seed_mock_media.py:44,56` (продакшн-код, создание директории и сообщение команды). Тест `test_stand_media.py:98` использует его же дополнительно. |
| 4d | `stand_media.photo_paths` | новый модуль | **живой** | Два продакшн-потребителя: `mock.py:128` (`_with_stand_photos`) и `seed_mock_media.py:48`. Тест использует дополнительно. |
| 4e | `_png` (приватная, `seed_mock_media.py`) | новый модуль | **живой, но потребитель кроме команды — только тест** | Внутри модуля вызывается продакшн-кодом (`seed_mock_media.py:50-51`). Тест `test_stand_media.py` импортирует и вызывает её напрямую (`_png(...)` строки 113, 126) в обход команды — это ожидаемо для проверки формата PNG побайтово, не сигнал сиротства: функция уже используется production-веткой команды. |
| 4f | `_chunk` (приватная, `seed_mock_media.py`) | новый модуль | **живой, только внутренний** | Вызывается только из `_png` (строки 83-85), извне модуля (включая тест) не импортируется — но `_png` жива продакшн-веткой, значит и `_chunk` достижима из продакшна. Не сирота. |
| 4g | `_color_for` (приватная, `seed_mock_media.py`) | новый модуль | **живой, но потребитель кроме команды — только тест** | Продакшн: `seed_mock_media.py:49` внутри `handle()`. Тест импортирует и вызывает её же напрямую (`test_stand_media.py:19,126`) — дополнительная, не единственная точка использования. |
| 4h | `_with_stand_photos` (приватная, `mock.py`) | новый модуль | **живой** | Вызывается из `MockProvider.get_squad` (`mock.py:99`), которая сама вызывается провайдер-протоколом и косвенно тестами (`test_stand_media.py`, `test_mock.py` — не проверял отдельно, но `get_squad` — публичный метод ABC `DataProvider`). |

## Осознанно оставлено

- `ClubLogo` / `ClubMonogram` / `AppSizes.clubLogoRow` — не мёртвый код, а публичный виджет и токен дизайн-системы: этап убрал ровно два call-site (`player_picker_sheet.dart`, косвенно нигде в `squad_list.dart` — там `ClubLogo` и не стоял), остальные 8+ вызовов принадлежат другим экранам (составы команд, турнирная таблица, матчи, лига), которые эта задача не трогает.
- `AppSpacing.xxl` — остался нужен как токен отступа сам по себе (используется в отступах `status_view`, `join_league_screen` и т.д.), не только как «ширина колонки номера», которой он был в `squad_list.dart` до этого этапа.
- `_png`/`_color_for`/`_chunk` в `seed_mock_media.py` — приватные хелперы одной команды; то, что тест дополнительно дёргает их напрямую для побайтовой проверки PNG, это осознанный выбор теста (задача формата: проверить IHDR/IDAT без Pillow), а не признак того, что продакшн-путь ими не пользуется — пользуется, см. `_png` в `handle()`.

## Под вопросом

Нет пунктов под вопросом — по каждому символу из задания найден однозначный ответ (живой call-site в продакшн-коде или тестах, либо явно отсутствующий).
