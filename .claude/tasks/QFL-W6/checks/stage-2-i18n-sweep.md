# i18n sweep — QFL-W6, этап 2

База сравнения: `84a9908`. Диф: `git diff 84a9908 -- mobile/` + неотслеживаемые
`mobile/lib/core/auth/`, `mobile/lib/core/api/interceptors/auth_interceptor.dart`,
`mobile/lib/features/auth/sign_in_screen.dart`, тесты `mobile/test/core/auth/`,
`mobile/test/features/auth/`, `mobile/test/core/api/auth_interceptor_test.dart`.

Механизм (из `.claude/pipeline.config.md`, поле `i18n`): ARB
`mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, шаблон — казахский
(`mobile/l10n.yaml`, `template-arb-file: app_kk.arb`), недостающий ключ —
ошибка сборки, отчёт `mobile/l10n_untranslated.json`.

## Находки

Ничего не найдено. Класс за классом:

1. **Хардкод пользовательского текста** — не найден. Новые виджеты
   (`AccountGuard`/`_AccountRequiredView` в `mobile/lib/core/auth/account_guard.dart:27-49`,
   `SignInScreen` в `mobile/lib/features/auth/sign_in_screen.dart`) берут все
   строки через `AppL10n.of(context)` (`accountRequiredTitle/Body/Action`,
   `signInTitle`). Второй таб-заглушка (`ComingSoonView`) переиспользуется как
   есть, без своих строк. `TokenStore`, `AuthInterceptor`, `protected_paths.dart`,
   `session_providers.dart` — чисто доменный слой, текста на экран не отдают.
2. **Неполные локали** — не найдено. Все 4 новых ключа (`accountRequiredTitle`,
   `accountRequiredBody`, `accountRequiredAction`, `signInTitle`) присутствуют
   во всех трёх ARB и совпадают со сгенерированными `app_l10n_{kk,ru,en}.dart`.
   Обратный случай (ключ есть, нигде не используется) тоже не найден — все
   четыре читаются из `account_guard.dart` и `sign_in_screen.dart`.
   `mobile/l10n_untranslated.json` — пуст, подтверждает отсутствие пробелов.
3. **Динамические ключи** — не найдено. Обращения к `l10n.*` везде статические
   геттеры, склейки имени ключа из переменной нет.
4. **Формат без локали** — неприменимо: этап не добавляет форматирование дат/
   чисел/валют.
5. **Склейка перевода из кусков** — не найдено. `accountRequiredBody` — цельная
   фраза на каждом языке, а не `t(a) + var + t(b)`.
6. **Плюрализация руками** — неприменимо: новых текстов с числом нет.

## Казахские формулировки — смысловая проверка

Прошлый этап поймал подмену «ауыспалы» (переменный ток) вместо «қосалқы»
(запасной) — этот риск проверен построчно, сверкой с ru/en, а не только
наличием перевода:

- `accountRequiredTitle`: **«Аккаунт қажет»** — «нужен аккаунт», ровно
  соответствует ru «Нужен аккаунт» / en «Account required». Проблем нет.
- `accountRequiredBody`: **«Фэнтези мен лигалар кіргеннен кейін ашылады.
  Матчтар мен кесте аккаунтсыз да қолжетімді.»** — «Фэнтези и лиги
  открываются после входа. Матчи и таблица доступны и без аккаунта» —
  смысл совпадает с ru/en дословно, включая ключевую для §4.5 мысль, что
  справочная часть остаётся открытой («аккаунтсыз да қолжетімді» = «доступны
  и без аккаунта», не потеряно и не смягчено). Проблем нет.
- `accountRequiredAction` / `signInTitle`: оба — **«Кіру»** («войти» /
  «вход»). В ru/en это разные части речи (глагол «Войти» / существительное
  «Вход»; en у обоих одинаково «Sign in»), в kk «Кіру» — отглагольное имя,
  естественно работающее и как подпись кнопки, и как заголовок экрана;
  смысловой подмены нет, это осознанное совпадение форм, а не ошибка
  перевода.

Отдельно проверено по `mobile/test/features/auth/account_guard_test.dart`:
тест `кнопка ведёт на вход...` ищет кнопку строго по типу
(`find.widgetWithText(FilledButton, 'Кіру')`) до того, как на экране
появляется второй «Кіру» (заголовок `SignInScreen`) — коллизии текста в
рантайме нет, полное совпадение подписи кнопки и заголовка экрана осознанно.

## Сводка по языкам

- kk (шаблон): +4 ключа, у всех четырёх есть `@key`-описание (`description`).
- ru: +4 ключа, полный охват.
- en: +4 ключа, полный охват.
- `l10n_untranslated.json`: `{}` — пусто, расхождений нет.

## Осознанно не переводится

Ничего нового не добавлено. Использование бренда `QFL` и названий языков
(`languageNameKk/Ru/En` — не переводятся, подписаны на себе самом) в этот
диф не входит, поведение унаследовано с предыдущих этапов без изменений.

## Что смотрел

- Полный `git diff 84a9908 -- mobile/` (код, ARB, `pubspec.yaml/.lock`).
- Все новые файлы: `mobile/lib/core/auth/{account_guard,protected_paths,
  session_providers,token_store}.dart`,
  `mobile/lib/core/api/interceptors/auth_interceptor.dart`,
  `mobile/lib/features/auth/sign_in_screen.dart`.
- Изменённые `fantasy_screen.dart`, `leagues_screen.dart`, `app_router.dart`,
  `app_routes.dart`, `api_client.dart`, `api_providers.dart`, `main.dart`.
- Все три ARB целиком + сгенерированные `app_l10n_{kk,ru,en}.dart` (сверка
  текста ключ-в-ключ) + `l10n.yaml` + `l10n_untranslated.json`.
- Тестовую обвязку `test/support/{app_harness,fake_backend}.dart` и новые
  тесты `test/core/auth/*`, `test/core/api/auth_interceptor_test.dart`,
  `test/features/auth/account_guard_test.dart` — на предмет текста,
  оставшегося мимо ARB, и коллизий литералов в проверках.
