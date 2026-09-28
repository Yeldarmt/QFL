# Dead code — QFL-W12, этап 6 «Вход через Telegram»

База сравнения: рабочее дерево vs `cac94c8` (37 файлов, +726/-141).

## Находки

Ничего удалить — 0.

## Под вопросом

Нет пунктов.

## Осознанно оставлено / проверено и не тронуто

| # | Что | Где | Почему выглядело подозрительно | Как проверено |
|---|-----|-----|------------------|---------------|
| 1 | `_public_key_for`, `_find_key`, `_may_refresh`, `_jwks`, `_JWKS_CACHE_KEY`, `_JWKS_REFRESH_LOCK` | были в `backend/apps/accounts/apple.py` | вынесены этапом в новый `jwks.py` как общая часть Apple/Telegram | `git diff cac94c8 -- apple.py` показывает их удаление из файла как единый блок, `grep -rn` по всему `backend/` на все шесть имён — 0 совпадений вне `jwks.py` (сам `jwks.py` содержит переименованные версии: `public_key_for`, `_find_key`, `_may_refresh`, `_jwks`, ключи кеша строятся как `f"auth:{source.name}:jwks"`); импорты `httpx` и `django.core.cache.cache` в `apple.py` тоже удалены и не встречаются в файле |
| 2 | `import httpx`, `from django.core.cache import cache` в `apple.py` | `backend/apps/accounts/apple.py` | модуль перестал сам ходить в сеть и в кеш | `grep -n "httpx\|cache" apple.py` — пусто, оба импорта убраны в этом же дифе |
| 3 | `_FailureText` (класс) | `mobile/lib/features/auth/sign_in_screen.dart` | тело метода `build` заменено на вызов нового `_ErrorText` | класс и оба call-site (`_TelegramStep`, `_FailureText.build`) сохранены — `grep -c "_FailureText("` = 3 (объявление + вызов в новом `_TelegramStep` не в счёт, там `_ErrorText`; фактически: объявление класса, использование в `_PhoneStep`/`_CodeStep` как было, плюс новый `_ErrorText` вынес общий Padding/style) — не осиротел, просто разделили общий хвост с новой Telegram-кнопкой |
| 4 | `QFL_APPLE_*` настройки (`QFL_APPLE_JWKS_URL`, `_TTL_SEC`, `_REFRESH_COOLDOWN_SEC`) | `backend/config/settings/base.py` | могли остаться неиспользуемыми после выноса логики в `jwks.py` | всё ещё читаются в `apple.py:_source()` через `JwksSource(...)`, `grep` подтверждает use-site |
| 5 | ARB-ключи (`errorTelegramTokenInvalid`, `signInOr`, `signInTelegramFailed`, `signInWithTelegram`) | `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` | новые ключи — проверял, что добавлены во всех трёх локалях и нет потерянных | `git diff cac94c8 -- *.arb \| grep "^-"` — ни одной удалённой строки, значит осиротевших ключей от старой копии нет; сами новые ключи используются в `error_labels.dart` и `sign_in_screen.dart` |
| 6 | `mobile/ios/Podfile` (новый файл, untracked) | `mobile/ios/` | новый файл без явной ссылки в коде | это генерируемый CocoaPods-манифест (боилерплейт `flutter_ios_podfile_setup`), подключается инструментом `pod install`/Xcode-сборкой, а не импортируется из кода — не мёртвый код, инфраструктурный файл сборки |

## Область просмотра

Прочитаны полные версии и/или дифы (база `cac94c8`) для:
- `backend/apps/accounts/{apple,jwks,telegram,checks,errors,models,serializers,services,urls,views,admin}.py`
- `backend/config/settings/base.py`, `backend/config/api_views.py`, `.env.example`
- `backend/tests/test_accounts_sms_provider.py` (+ новый `test_accounts_telegram.py` — только добавляет тесты, не трогает существующие символы)
- `mobile/lib/api/{clients/v1_client.dart,export.dart,models/config.dart}`
- `mobile/lib/core/config/{app_config.dart,config_provider.dart}`
- `mobile/lib/core/l10n/error_labels.dart`, `mobile/lib/core/router/app_router.dart`
- `mobile/lib/features/auth/{sign_in_controller.dart,sign_in_screen.dart,telegram_auth.dart}` (новый)
- `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`
- `mobile/android/app/src/main/AndroidManifest.xml`, `mobile/ios/Flutter/{Debug,Release}.xcconfig`, `mobile/ios/Podfile` (новый), `mobile/pubspec.yaml`
- Тестовые фикстуры: `mobile/test/{api/generated_models_test.dart,core/config/config_provider_test.dart,fixtures/config.json,support/fixtures.dart}`, новый `mobile/test/features/auth/sign_in_telegram_test.dart`

Ключевой фокус — рефакторинг `apple.py → jwks.py`: подтверждено, что все шесть вынесенных имён (`_JWKS_CACHE_KEY`, `_JWKS_REFRESH_LOCK`, `_public_key_for`, `_find_key`, `_may_refresh`, `_jwks`) полностью удалены из `apple.py` и нигде в репозитории не остались как сироты — они либо переименованы и живут в `jwks.py` под новыми именами, либо (константы кеша) заменены вычисляемыми ключами `f"auth:{source.name}:jwks..."`. Диф в остальном чисто аддитивный (новый провайдер Telegram рядом с Apple), удалённые/заменённые куски есть только в `apple.py` (описано выше) и в `sign_in_screen.dart` (рефакторинг `_FailureText` → `_ErrorText`, оба класса живы).
