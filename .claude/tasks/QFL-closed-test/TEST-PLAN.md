# QFL-closed-test — план проверок на устройствах

Рецепт сборок (dart-define, подготовка аккаунта, env стенда) — `deploy/README.md`, раздел
«Сборки приложения для закрытого теста». Здесь — порядок живой проверки и что из неё уже закрыто.

Статусы: ✅ сделано · ⏳ в работе · ⏸ отложено · ✂ не нужен (заменён).
Team ID и адрес туннеля сюда не пишутся: Team ID живёт только в `mobile/ios/Flutter/Beta.local.xcconfig`
(вне git, AC-4.3), адрес quick-туннеля меняется при каждом запуске.

## Этап 4 — вход через Apple и Telegram на iPhone, пуш (AC-4.1, AC-4.2, AC-4.6)

Обновлено: 2026-10-09.

### 1. Аккаунт друга (один раз)

| # | Шаг | Статус |
|---|---|---|
| 1 | developer.apple.com → Identifiers → + → App ID `kz.qfl.qfl.beta` (Explicit), capabilities **Sign In with Apple** и **Push Notifications** | ✅ подпись `kz.qfl.qfl.beta` проходит |
| 2 | Keys → + → APNs-ключ: `.p8` (скачивается один раз, вне репо), Key ID; Team ID — Membership | ✅ |
| 3 | Xcode → Settings → Accounts → + Apple ID друга (без него Xcode не создаст профиль) | ✅ |
| 4 | iPhone: Настройки → Конфиденциальность и безопасность → Режим разработчика | ✅ |

### 2. Firebase и BotFather

| # | Шаг | Статус |
|---|---|---|
| 5 | Firebase `qfl-project-360d5` → Add app → iOS `kz.qfl.qfl.beta`; Cloud Messaging → APNs Authentication Key (`.p8`, Key ID, Team ID) | ✅ |
| 6 | Плист беты — в `mobile/ios/Runner/GoogleService-Info-dev.plist` (рядом с основным, оба вне git). Подменять основной **не нужно**: фаза сборки «Select Firebase Plist» (`mobile/ios/scripts/select_firebase_plist.sh`) кладёт в приложение плист, чей `BUNDLE_ID` совпал с bundle ID сборки; совпадения нет — сборка падает | ✅ ✂ (был ручной подменой) |
| 7 | @BotFather → `/mybots` → **`@qfl_login_bot`** (Client ID `8781021150`; не путать с ботом алертов, «Domain» в Bot Settings — старый виджет, не он) → Bot Settings → Login Widget → Native apps → **iOS**: bundle `kz.qfl.qfl.beta` + Team ID. Android-запись `kz.qfl.qfl` не трогать, Redirect URI `qfl://telegram-login` прежний | ✅ 2026-10-09: iOS `kz.qfl.qfl.beta` + Team ID рядом с Android `kz.qfl.qfl`, RS256 |

### 3. Бета-конфиг локально

| # | Шаг | Статус |
|---|---|---|
| 8 | `cp mobile/ios/Flutter/Beta.local.xcconfig.example mobile/ios/Flutter/Beta.local.xcconfig`, вписать Team ID. Файл есть — любая сборка (Debug и Release, устройство и симулятор) идёт как `kz.qfl.qfl.beta` с плистом беты; удалить файл — обратно `kz.qfl.qfl`. Team и Bundle Identifier в Xcode руками **не править**: Xcode запишет их в `project.pbxproj`, и Team ID уедет в git | ✅ |

Проверить, что включено: `cd mobile/ios && xcodebuild -workspace Runner.xcworkspace -scheme Runner -showBuildSettings 2>/dev/null | grep -E " (PRODUCT_BUNDLE_IDENTIFIER|DEVELOPMENT_TEAM) ="`.

### 4. Бэкенд и туннель

| # | Шаг | Статус |
|---|---|---|
| 9 | Локальный `.env`: `QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta`, `QFL_TELEGRAM_PLATFORMS=android,ios`, `DJANGO_ALLOWED_HOSTS=…,.trycloudflare.com`; `docker compose up -d web worker beat` | ✅ |
| 10 | `cloudflared tunnel --url http://localhost:8000` (не закрывать); проверка: `curl -s https://<туннель>/api/v1/config/ \| grep -o '"apple_sign_in_enabled":[a-z]*'` → `true` | ✅ |

### 5. Сборка на iPhone

| # | Шаг | Статус |
|---|---|---|
| 11 | `flutter devices` → `cd mobile && flutter run -d <id> --dart-define=QFL_API_BASE_URL=https://<туннель>`. «Ненадёжный разработчик» — Настройки → Основные → VPN и управление устройством → Доверять. Уведомления при первом запуске — разрешить | ✅ 2026-10-09, iPhone (2), Debug; устройство зарегистрировалось с FCM-токеном |

### 6. Проверки

| # | Критерий | Шаги | Статус |
|---|---|---|---|
| 12 | **AC-4.1** Apple | Фэнтези → «Кіру»: под номером «немесе», ниже чёрная «Apple арқылы кіру», под ней Telegram. Глифы «қ», «і» на кнопке — нормальные (шрифт SF Pro Text плагина). Нажать → закрыть окно крестиком: ошибки нет. Нажать → Face ID: вход, экран закрылся. В админке у пользователя `apple_sub`. Выключение: `QFL_APPLE_CLIENT_IDS=` → `docker compose up -d web` → перезапуск приложения → кнопки нет; вернуть значение | ✅ кнопки и порядок, глифы «қ»/«і» в норме (тёмная тема — белая кнопка), отмена без ошибки, вход Face ID → `auth/apple/` 200, user 148 с `apple_sub`; выключение: `QFL_APPLE_CLIENT_IDS=` → hot restart → кнопки нет, только Telegram; флаг возвращён |
| 13 | **AC-4.2** Telegram | Telegram установлен и залогинен. Выйти → «Кіру» → «Telegram арқылы кіру»: открывается **приложение** Telegram, не браузер; подтвердить → возврат в QFL залогиненным, без «адрес не найден» | ✅ 2026-10-09: открылось приложение Telegram, подтверждение → возврат в QFL залогиненным; `auth/telegram/` 200, user 149 |
| 14 | **AC-4.6** пуш (Debug) | В админке Devices есть `platform=ios`. Пуш: `docker compose exec -T web python manage.py shell -c "from apps.devices.models import Device; from apps.devices.push.base import PushMessage; from apps.devices.push.factory import get_push_sender; d = Device.objects.filter(platform='ios').order_by('-pk').first(); get_push_sender().send(PushMessage(token=d.push_token, title='QFL', body='Тест пуша', urgent=True)); print('ok', d.pk)"`. iPhone заблокирован — уведомление пришло | ✅ 2026-10-09: FCM `send` ok, уведомление на заблокированном iPhone |

### 7. Вторая часть AC-4.6: TestFlight

| # | Шаг | Статус |
|---|---|---|
| 15 | App Store Connect → My Apps → + → `kz.qfl.qfl.beta`; TestFlight → Internal Testing → добавить себя | ✂ W14 — тестерам сборка по шнуру (kickoff 7) |
| 16 | `cd mobile && flutter build ipa --release --build-number=<N> --dart-define=QFL_API_BASE_URL=<адрес> …` (номер сборки Xcode поднимает сам — `manageAppVersionAndBuildNumber`); загрузка — Transporter | ✅ ipa собрана 2026-10-09 (1.0.0 (2), туннель); ⏸ загрузка отложена |
| 17 | Проверка ipa: `unzip -oq build/ios/ipa/*.ipa -d <tmp>`; `CFBundleIdentifier` и `BUNDLE_ID` плиста = `kz.qfl.qfl.beta`; `codesign -d --entitlements :- <tmp>/Payload/Runner.app \| grep -A1 aps-environment` → `production` | ✅ beta / beta / `production`, applesignin `Default`, `get-task-allow` false |
| 17a | Поставить из TestFlight, повторить пуш шага 14 | ✂ W14 (kickoff 7) |

Ограничение: ipa с адресом quick-туннеля работает, только пока туннель запущен на Mac; для тестеров — стенд `qflkz.xyz` (этап 6).

### 8. После проверки

| # | Шаг | Статус |
|---|---|---|
| 18 | Возвращать плист не нужно — он не подменялся (шаг 6). `Beta.local.xcconfig` можно оставить; для сборки `kz.qfl.qfl` — удалить его. Локальный `.env` до шага 9: `QFL_APPLE_CLIENT_IDS` не было, `QFL_TELEGRAM_PLATFORMS=android`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,10.0.2.2` — вернуть, когда проверка iOS больше не нужна | ✂ |

## Этап 7 — закрытый тест (понедельник 2026-10-12)

Команды на VPS — из корня репозитория, через IAP-туннель (долгое — `nohup`). Порядок важен: раскладка
стенда стирает команды и аккаунты серии, поэтому она идёт ДО установки на телефоны.

### 1. Утро, до тестеров — стенд

| # | Шаг | Статус |
|---|---|---|
| 1 | `git pull` на VPS (ветка `feature/QFL-closed-test`), если с прошлого деплоя были коммиты бэкенда; `docker compose ps` — все `Up`, `RestartCount` 0 |✅ `ca26b93`, worker пересобран |
| 2 | **AC-7.5** `docker exec qfl-worker-1 python manage.py create_backup && docker exec qfl-worker-1 python manage.py verify_backup` — имя дампа в журнал |✅ `daily/qfl-20261012T051656Z.dump` |
| 3 | `docker exec qfl-worker-1 python manage.py setup_replay_stand --restart --round-1-start <пн или вт, заведомо позже, напр. 2026-10-13T20:00> --speed 12 --skip-checks` — время тура ещё неизвестно, ставим с запасом и потом сдвигаем |✅ серия id 7, 13.10 20:00, ×12 |
| 4 | Формы клубов (раскладка их не ставит) — три команды из `deploy/README.md`, «Раскладка и сверка» (`/tmp/kits` → `seed_team_kit_images`) |✅ 16 форм |
| 5 | Админка → «Настройки проигрывателя туров»: шаг между слотами `3`, множитель `12` |✅ |
| 6 | Ускоренное расписание (`--fast`) **не включать** утром: без матчей оно держит очередь у порога алерта — только перед дедлайном (п. 3.1) |✅ не включено |

### 2. Установка на телефоны (каждый тестер)

| # | Шаг | Статус |
|---|---|---|
| 7 | **iPhone.** Первый раз: подключить к Mac, «Доверять этому компьютеру»; Xcode сам регистрирует устройство в команде друга. Настройки → Конфиденциальность и безопасность → Режим разработчика → вкл, перезагрузка | |
| 8 | `cd mobile && flutter run --profile -d <id> --dart-define=QFL_API_BASE_URL=https://qflkz.xyz --dart-define=QFL_APP_VERSION=1.0.0 --dart-define=QFL_CLIENT_KEY="$QFL_KEY"` (`Beta.local.xcconfig` на месте → бандл `kz.qfl.qfl.beta`). Только Profile: Release по шнуру не подписывается. После установки отключить шнур — приложение открывается само | |
| 9 | **Android.** Настройки → О телефоне → 7 тапов по «Номер сборки» → Для разработчиков → Отладка по USB. `flutter run --release -d <id>` с теми же `--dart-define` | |
| 10 | **AC-6.1** на каждом телефоне: вход (iOS — Apple или Telegram, Android — Telegram), открывается «Басты» без ошибок, разрешение на уведомления — «Разрешить» |✅ пользователь, Нурлан |
| 11 | Любимый клуб — обязательно: пуши о матчах уходят только болельщикам играющих клубов |✅ |
| 12 | Тестовый пуш на каждый телефон — команда шага 14 этапа 4 через `docker exec qfl-worker-1 python manage.py shell -c …`, вместо `.order_by('-pk').first()` — устройство тестера по `pk` из админки Devices; доходит, со звуком |✅ пользователь (pk 5); Нурлан — не слали |

### 3. До тура 1

| # | Шаг | Статус |
|---|---|---|
| 13 | Тестеры собирают состав, капитан, сохраняют. Один создаёт мини-лигу, код — в общий чат, остальные вступают (**AC-7.4**) |✅ двое |
| 14 | Когда известно время: админка → «Настройки проигрывателя туров» → «старт тура 1» = время первого матча. Дедлайн — за **час** до старта: составы должны быть готовы к нему |✅ 12:40, дедлайн 11:40 (F1) |
| 3.1 | За ~10 мин до дедлайна: `docker exec qfl-worker-1 python manage.py setup_replay_schedule --fast --skip-checks` |✅ |

### 4. Тур 1 (~45 мин матчей)

| # | Шаг | Статус |
|---|---|---|
| 15 | Пуш «Құрамдар жарияланды» → «Ашу» из баннера при открытом приложении: составы видны без свайпа (**AC-6a.4**) |✅ |
| 16 | **VAR**: после гола с ассистом, автор которого есть у тестера, — админка → событие матча → отмена по VAR. Тестеров не предупреждать; после итога тура — пуш «Жаңа нәтиже» |✅ после тура, event 1056 |
| 17 | Находки — сразу в `checks/closed-test-findings.md` (время, телефон, экран, что ожидали). Деплой во время тура — только блокер | |
| 18 | Тур → `provisional`: СНАЧАЛА `setup_replay_schedule --normal --skip-checks`, затем `nohup docker exec qfl-worker-1 python -m scripts.verify_fantasy_round --round 1 > ~/anchor.log 2>&1 &` → 0 расхождений (**AC-7.1**); ручной расчёт команд тестеров по расшифровке |✅ 0 расхождений |
| 19 | Админка: тур 1 → `final`; одна ручная корректировка очков (чек-лист) |✅ +2 Yeldar FC |

### 5. Трансферы и тур 2

| # | Шаг | Статус |
|---|---|---|
| 20 | Тестеры делают трансферы: хотя бы один — сверх бесплатного (штраф), одна попытка сверх бюджета и сверх лимита клуба (ошибка), один — wildcard (**AC-7.2**) |✅ со слов пользователя |
| 21 | Админка → «старт тура 2» (или хук `schedule_round_2`); за ~10 мин до дедлайна — `--fast` |✅ 17:30, дедлайн 16:30 |
| 22 | После тура: `--normal`, `verify_fantasy_round --round 2` → 0, `final`; `PushDelivery` за тур — 0 ошибок (**AC-7.3**) |✅ 0 расхождений, 85 sent / 0 failed |

Если стенд пришлось разложить заново (`--restart`) после установки: Android — «Очистить данные»,
iPhone — удалить приложение и поставить по шнуру заново (кнопки очистки нет).
