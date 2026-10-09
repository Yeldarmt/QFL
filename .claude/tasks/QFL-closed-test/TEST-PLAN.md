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
| 15 | App Store Connect → My Apps → + → `kz.qfl.qfl.beta`; TestFlight → Internal Testing → добавить себя | ⏸ отложено пользователем |
| 16 | `cd mobile && flutter build ipa --release --build-number=<N> --dart-define=QFL_API_BASE_URL=<адрес> …` (номер сборки Xcode поднимает сам — `manageAppVersionAndBuildNumber`); загрузка — Transporter | ✅ ipa собрана 2026-10-09 (1.0.0 (2), туннель); ⏸ загрузка отложена |
| 17 | Проверка ipa: `unzip -oq build/ios/ipa/*.ipa -d <tmp>`; `CFBundleIdentifier` и `BUNDLE_ID` плиста = `kz.qfl.qfl.beta`; `codesign -d --entitlements :- <tmp>/Payload/Runner.app \| grep -A1 aps-environment` → `production` | ✅ beta / beta / `production`, applesignin `Default`, `get-task-allow` false |
| 17a | Поставить из TestFlight, повторить пуш шага 14 | ⏸ |

Ограничение: ipa с адресом quick-туннеля работает, только пока туннель запущен на Mac; для тестеров — стенд `qflkz.xyz` (этап 6).

### 8. После проверки

| # | Шаг | Статус |
|---|---|---|
| 18 | Возвращать плист не нужно — он не подменялся (шаг 6). `Beta.local.xcconfig` можно оставить; для сборки `kz.qfl.qfl` — удалить его. Локальный `.env` до шага 9: `QFL_APPLE_CLIENT_IDS` не было, `QFL_TELEGRAM_PLATFORMS=android`, `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,10.0.2.2` — вернуть, когда проверка iOS больше не нужна | ✂ |
