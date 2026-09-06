# Dead code — QFL-W7, финальный проход перед PR

База сравнения: `git diff 38207df...HEAD` — вся ветка, десять этапов (`backend/`, `mobile/`, `landing/`).

Цель — не то, что уже поймали поэтапные прогоны (они это видели), а то, что могло осиротеть
**между** этапами: символ, живой в момент своего этапа, но потерявший смысл после переработки
позже (классический случай — `PushAnalytics`, снятый на этапе 9).

## Итог

**0 удалить / 0 под вопросом.**

Ни одной новой находки поверх того, что уже поймали и закрыли поэтапные `dead-code`-прогоны.
Специально прослежены оба переходных шва, которые по конструкции недоступны поэтапному
чекеру, — оба разрешились чисто к концу ветки.

## Прослеженные межэтапные швы

| # | Что | Как менялось по этапам | Итог на HEAD | Как проверено |
|---|-----|------------------------|--------------|----------------|
| 1 | Шов `PushAnalytics` (`abstract interface class PushAnalytics`, `SilentPushAnalytics`, `pushAnalyticsProvider`, `RecordingPushAnalytics`) | Заведён этапом 6 как временная заглушка до аналитики (докстрока файла: «Заглушка до этапа 9»); снесён этапом 9 (`c569f3c`) целиком — `mobile/lib/core/push/push_analytics.dart` удалён, замена — общий `Analytics`/`analyticsProvider` | Файла нет, символов нет | `grep -rn "PushAnalytics" mobile/ --include="*.dart"` — 0 совпадений в `lib/` и `test/`; `push_providers.dart` и `fake_push.dart` (единственные два импортёра) содержат заменяющий код без старого импорта — сверено по `git show c569f3c^:...` (что было) и текущему файлу (что осталось) |
| 2 | `quiet_hours.describe()` (`backend/apps/devices/quiet_hours.py`) | Заведена этапом 3 «под потребителя из этапов 4-5» (сам этап 3 пометил как «под вопросом», не как находку — файл был новым, сиротой по определению дифа не являлся) | Функции в файле больше нет вовсе (ни в `quiet_hours.py`, ни в `test_devices_quiet_hours.py`) | `grep -rn "describe" backend/apps/devices` и полное чтение `quiet_hours.py` (43 строки) — функции нет; предсказанный потребитель (`delivery.py._report`) так и не стал её звать — по-видимому, убрана до HEAD как неоправдавшаяся заготовка. Ничего осиротевшего не осталось, т.к. осиротевать нечему |
| 3 | `Team.name_kk_genitive` / параметр `team_genitive` в `FAVORITE_TEAM_GOAL` (`push_events.py`) | Этап 3 отметил «осознанно оставлено — потребитель придёт на этапах 4-5» | Потребитель пришёл: `backend/apps/matches/notifications.py:259` передаёт `"team_genitive": scorer.name_kk_genitive` в `deliver()` | `grep -rn "team_genitive\|name_kk_genitive" backend/` — читается в `matches/notifications.py`, пишется `setup_team_genitives`, покрыто `test_matches_notifications.py:239-240` и `test_catalog_team_genitives.py` |
| 4 | Ключ локали лендинга `site.tagline` | Этап 10 (`.claude/tasks/QFL-W7/checks/stage-10-dead-code.md`) сам поймал как находку на удаление («1 удалить / 0 под вопросом») | Ключа нет ни в одном из трёх словарей | `grep -rn "tagline" landing/ --include="*.ts" --include="*.vue"` — 0 совпадений; фикс уже применён до HEAD |

## Дополнительно прослежено по зонам, указанным в задании

- **`core/` виджеты и утилиты, заведённые ради одного экрана** (`NoticeCard`, `PointsLine`, `ClubLogo`/`ClubMonogram`, `CardRenderer`, `ShareChannel`, весь `core/push/*`, `core/update/*`, `core/analytics/*`, `core/monitoring/*`) — каждый символ имеет ≥2 живых call-site либо ровно один продакшн-потребитель плюс собственный тест; `ClubMonogram` (из W3, не этой недели) остаётся внутренним фолбэком `ClubLogo`, не мёртв.
- **ARB-ключи всех трёх локалей** (`app_kk.arb`/`app_ru.arb`/`app_en.arb`, 366 ключей) — автоматическая сверка: (а) `ru`↔`kk`↔`en` дают идентичные множества ключей (0 расхождений), (б) все 366 ключей находят хотя бы одно обращение `.<key>` в `mobile/lib/` (не только в тестах). Два ключа старой копии (`leagueCopyInvite`, `leagueInviteCopied`), убранные этой веткой при замене копирования на полноценный шеринг, корректно удалены из всех трёх файлов — не осиротевший хвост.
- **Ассеты** — 4 новых `landing/public/screens/*.webp` подставляются вычисляемым путём `` `/screens/${screen.file}.webp` `` в `pages/[[lang]]/index.vue`; список `screen.file` (squad/points/matches/standings) совпадает 1:1 с файлами на диске. Новых mobile-ассетов неделя не добавляла (`pubspec.yaml` без секции `assets:`).
- **Экспорты и приватные классы Flutter** — `mobile/lib/api/export.dart` (сгенерированный барель) содержит 4 новых экспорта (`device.dart`, `device_registration.dart`, `device_token.dart`, `platform_enum.dart`), все используются в `core/push/device_registry.dart` и `features/profile/push_settings_screen.dart`. Автоматический скан топ-уровневых публичных классов/enum во всех 75 изменённых `.dart`-файлов на предмет ≤1 упоминания в репо дал 8 кандидатов — все оказались Riverpod-контроллерами (видны в коде только через `providerName.notifier`, не по имени класса) либо приватными хелперами файла (`SlotHighlight`, `ClubChoice`) с живым внутренним использованием; ложных срабатываний без объяснения не осталось.
- **`backend/apps/devices/` — поля моделей и сериализаторов** — `Device` (12 полей) и `PushDelivery` (7 полей): каждое поле прочитано/записано хотя бы одним продакшн-модулем (`services.py`, `delivery.py`, `quiet_hours.py`) и покрыто тестом; `push/base.py` — все 3 класса исключений (`PushUnavailableError`, `PushRejectedError`, `PushTokenInvalidError`) возбуждаются в `push/fcm.py` и перехватываются в `delivery.py`/`services.py`.
- **Словари и CSS-классы лендинга** — из 30 «классов», извлечённых регэкспом из `main.css`, 3 (`config`, `dart`, `md`) оказались ложными совпадениями внутри doc-комментария (`app_colors.dart`, `pipeline.config.md`), не CSS-селекторами; из оставшихся 27 каждый встречен минимум один раз в `landing/app.vue` или `landing/components/*.vue`/`landing/pages/**/*.vue` (`.skip-link` — единственный, отсутствующий в `components/`, найден в `app.vue`, который не входил в первый проход по `components/`+`pages/`). Утечек не найдено.
- **`backend/config/alerts.py` / `backend/apps/ingest/alerts.py`** — консолидация телеграм-канала (этап 3) не оставила дублей: `TELEGRAM_API`/`SEND_TIMEOUT_SEC` существуют только в `config/alerts.py`, `apps/ingest/alerts.py` — тонкая обёртка с живыми потребителями (`ingest/tasks.py`, `ingest/mappers.py`, тесты).

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- **`SilentAnalytics` (`core/analytics/analytics.dart`)** — не вызывается прод-провайдером напрямую (`analyticsProvider` отдаёт `FirebaseAnalyticsSender`), но это симметричная заглушка для сборок/окружений без Firebase (веб/тесты) — часть публичного контракта модуля.
- **Упоминания `push_analytics.dart`/`PushAnalytics` в `.claude/tasks/QFL-W7/STAGES.md` и `STAGES-ARCHIVE.md`** — исторический журнал решений, не код; удаление стёрло бы след принятого на этапе 6 компромисса.
- **`ClubMonogram` (`core/widgets/club_monogram.dart`, заведён на W3)** — выглядит заменённым `ClubLogo` в `standings_table.dart`, но остаётся внутренним фолбэком `ClubLogo` (нет логотипа/отключён рубильником/сеть недоступна) и имеет собственные вызовы в 6 других местах (`team_screen`, `player_screen`, `match_card`, `match_header`, `league_card`, `player_picker_sheet`, `squad_share_card`) — не в объёме этой недели, живой.
- **`landing/public/favicon.ico`, `landing/public/robots.txt`** — не тронуты этой веткой, существуют с момента закладки монорепо; подключаются неявной конвенцией Nuxt (`public/` → корень раздачи).
- **`landing/error.vue`** — не импортируется явно нигде; Nuxt подхватывает файл на корневом уровне как страницу ошибки автоматически — не мёртвый код.
- **`mobile/lib/api/export.dart` — весь барель целиком** — генерируется `make gen-api` из OpenAPI-схемы; не подлежит ручной чистке, источник правды — `docs/openapi.yaml`.
