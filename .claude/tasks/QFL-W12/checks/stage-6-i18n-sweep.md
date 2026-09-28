# i18n-sweep — QFL-W12, этап 6 «Вход через Telegram»

База сравнения: рабочее дерево vs `cac94c8` (untracked: `mobile/lib/features/auth/telegram_auth.dart`,
`mobile/test/features/auth/sign_in_telegram_test.dart`).

Механизм: Flutter ARB (`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`), казахский — язык по умолчанию
(`.claude/pipeline.config.md`, поле `i18n`). Явный `switch` по машинному коду для подписей отказов
(`error_labels.dart`), без динамической склейки ключа — задокументированный паттерн проекта.

## Область просмотра

- `mobile/lib/features/auth/sign_in_screen.dart`, `sign_in_controller.dart`, `telegram_auth.dart`
- `mobile/lib/core/l10n/error_labels.dart`
- `mobile/lib/core/config/config_provider.dart`, `app_config.dart`
- `mobile/lib/core/router/app_router.dart`
- `mobile/lib/api/**` (сгенерированный клиент/модели, только на предмет строк)
- `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` (диф словарей отдельно от кода)
- `backend/apps/accounts/errors.py`, `telegram.py`, `jwks.py` (машинный код отказа → сверка с клиентом)

## Находки

Ничего не найдено. Диф чистый по всем шести классам.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | находок нет | — | — | — |

## Что именно проверено

1. **Хардкод.** `sign_in_screen.dart` — обе новые виджет-ветки (`_TelegramStep`, разделитель «или»,
   кнопка, текст отказа SDK) идут через `l10n.signInOr`, `l10n.signInWithTelegram`,
   `l10n.signInTelegramFailed`. Ни одного `Text('…')`/`Text("…")` с литералом не найдено (grep по
   файлу — пусто). SnackBar/AlertDialog в затронутых файлах нет.
2. **Полнота локалей.** Все 4 новых ключа (`signInOr`, `signInWithTelegram`, `signInTelegramFailed`,
   `errorTelegramTokenInvalid`) присутствуют во всех трёх ARB с одинаковым числом добавленных
   пользовательских ключей (kk/ru/en). Обратного случая (ключ есть, но не используется) нет — все
   четыре потребляются в `sign_in_screen.dart` / `error_labels.dart`. Дубликатов по тексту не
   найдено (`или`/`немесе`/`or` встречаются только в `signInOr`).
3. **Динамический ключ.** Не заведён. Новый машинный код `telegram_token_invalid` добавлен явной
   веткой `'telegram_token_invalid' => l10n.errorTelegramTokenInvalid` в существующем `switch`
   `error_labels.dart:80` — паттерн файла (докстрока прямо запрещает `'error_$code'`) соблюдён.
4. **Формат без локали.** Диф не добавляет `Intl.*`/`toLocaleDateString`/подобных вызовов.
5. **Склейка перевода из кусков.** Не найдена — ни одной конкатенации `t(...) + переменная`.
6. **Плюрализация руками.** Не добавлена.

## Осознанно не переводится (подтверждено, не находка)

- **`Telegram`** остаётся именем собственным во всех трёх ARB (`Telegram арқылы кіру` /
  `Войти через Telegram` / `Sign in with Telegram`) — соответствует правилу «бренды не
  переводятся», как уже сделано с `Apple` в существующих ключах.
- **`TelegramSignInFailed.message`** (`telegram_auth.dart:31-47`) — техническое описание отказа SDK
  (код/сообщение плагина), докстрока прямо говорит «пользователю не показывается»; используется
  только для точки `catch` в контроллере, наружу не идёт. Дев-факинг текст, не копия.
  Аналогично строка ошибки в `telegram.py:89` (`f"Токен Telegram не прошёл проверку: {error}"`) —
  это `raise` для лога/разбора инцидентов на бэкенде, тот же контракт, что у `AppleTokenInvalidError`
  по соседству; пользователю не показывается (клиент показывает подпись по машинному коду).
- **`'android'` / `'ios'`** в `config_provider.dart` (`telegramSignInAvailableProvider`) —
  внутренние идентификаторы платформы для сравнения со списком сервера, не копия.
- **Казахские глифы.** `signInWithTelegram` / `signInTelegramFailed` / `errorTelegramTokenInvalid` в
  kk-словаре используют ә, қ корректно («арқылы», «сәтсіз», «аяқталды», «қайталап», «кіріңіз»,
  «көріңіз») — рендерятся как связный казахский текст, не мусор/транслит.

## Бэкенд: код отказа ↔ подпись клиента

`backend/apps/accounts/errors.py:61-64` — `TelegramTokenInvalidError`, `default_code =
"telegram_token_invalid"`. Единственный потребитель на клиенте — `error_labels.dart:80`,
код совпадает посимвольно. Подтверждено тестом `backend/tests/test_accounts_telegram.py:306`
(`assert response.json()["code"] == "telegram_token_invalid"`) и мобильным
`mobile/test/features/auth/sign_in_telegram_test.dart:248-253` (комментарий и фикстура на тот же
код). Расхождений нет.

## Сводка по языкам

- kk: +4 пользовательских ключа (язык по умолчанию, глифы в порядке)
- ru: +4 пользовательских ключа
- en: +4 пользовательских ключа
- Расхождений между языками нет, недостающих ключей нет.
