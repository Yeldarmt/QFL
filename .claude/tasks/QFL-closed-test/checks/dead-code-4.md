# dead-code, QFL-closed-test, этап 4

Итог: 0 удалить / 0 под вопросом / 6 minor (устаревшие комментарии). `unused_code` в конфиге не объявлен — работа грепом.

Сирот нет. Смотрел: `_TelegramStep` и `telegramFailed` (grep по mobile/lib, mobile/test, всему репо: 0 упоминаний); ключи ARB signInOr (sign_in_screen.dart:326), signInWithTelegram (:372), signInTelegramFailed (:335) — все живые; Telegram-ветка `_signInExternally` и `_externalFailed` достижимы; apple_auth.dart используется контроллером.

## Minor: устаревшие утверждения в комментариях
| # | Где | Что устарело |
|---|-----|--------------|
| 1 | backend/tests/test_accounts_telegram.py:370-373 | докстринг «на iPhone кнопки нет / нужен Team ID, которого нет»; на закрытом тесте iOS идёт через бета-bundle |
| 2 | backend/tests/test_accounts_telegram.py:396 | «Когда Team ID появится» — условие уже иное (бета-bundle) |
| 3 | backend/config/settings/base.py:403-405 | «для iOS нужен Team ID ... у заказчика нет»; «тот же блокер, что у кнопки Apple с недели 6» — кнопка Apple теперь есть |
| 4 | backend/config/api_views.py:90 | «сегодня только Android — для iOS нужен Team ID, которого у заказчика нет» |
| 5 | mobile/lib/core/config/app_config.dart:27 | «без Apple Team ID ... которых у проекта пока нет» (выжимка про схему qfl://; формально ещё верно для релиза, проверить по факту) |
| 6 | mobile/ios/Runner/Info.plist:28-30 | «нет ни домена, ни Apple Team ID (QFL_APPLE_CLIENT_IDS на бэкенде пуст)» — домен qflkz.xyz уже есть, QFL_APPLE_CLIENT_IDS на тесте будет задан |

Также: mobile/lib/core/config/app_config.dart:20 «обратно решению недели 6 про apple_sign_in_enabled» — ок, поле теперь есть, смысл сохранён.
api_views.py:74-79 и config_provider.dart:103-134 актуальны.

## Осознанно оставлено
Ключ signInOr — общий разделитель, теперь для обоих входов; description в kk обновлён. Поле telegram_sign_in_platforms и тесты платформ — живой контракт.
