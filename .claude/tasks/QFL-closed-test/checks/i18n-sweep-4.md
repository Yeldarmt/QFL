# i18n-sweep, QFL-closed-test, этап 4

Механизм: mobile ARB (`mobile/lib/l10n/arb/`, шаблон kk, gen-l10n, нехватка ключа в локали — ошибка сборки).
База: HEAD + неотслеживаемые apple_auth.dart, sign_in_apple_test.dart.

Вердикт AC-4.4: ВЫПОЛНЕН. Находок 0.

Замеры
- Ключей в каждой локали по 499 (kk/ru/en), симметричная разность kk^ru и kk^en пуста; `l10n_untranslated.json` = `{}` (файл в .gitignore).
- signInWithApple: kk:768, ru:180, en:180; signInAppleFailed: kk:772, ru:181, en:181. Оба ключа используются (sign_in_screen.dart:342, :334).
- @-описания в app_kk.arb: @signInWithApple (769), @signInAppleFailed (773), изменённое @signInOr (765-767) есть.
- Кнопка Apple: sign_in_screen.dart:341-342, `SignInWithAppleButton(text: l10n.signInWithApple)`. Умолчание плагина 'Sign in with Apple' (sign_in_with_apple 8.2.0, sign_in_with_apple_button.dart:15) перекрыто. Других строк и Semantics-подписей плагин не выводит: виджет рисует только переданный text и логотип CustomPaint.
- Ошибки: единственная пользовательская строка отказа Apple идёт через l10n.signInAppleFailed; AppleSignInFailed.message (apple_auth.dart:36) только в toString, на экран не попадает. Отмена человеком текста не показывает.
- Динамических ключей, склейки, плюрализации, Intl без локали в диффе нет. Ключи в switch (sign_in_screen.dart:333-336) явные.

| # | Находка | file:line | Класс | Фикс |
|---|---------|-----------|-------|------|
| - | нет | - | - | - |

Сводка по языкам: kk +2 ключа (+2 @-описания, изменено 1), ru +2, en +2; недостающих 0.

Осознанно не переводится
- Бренд «Apple» в самих строках и логотип плагина (по HIG).
- Тест sign_in_apple_test.dart:16,102 — тестовые ожидания kk-строк.
- Info.plist: схема `tg` — не копия.
- AppleSignInFailed('...') и 'identityToken is null' — технические сообщения для разработчика.

Замечание, не находка: kk-формулировка «Apple арқылы кіру» совпадает по паттерну с существующим «Telegram арқылы кіру»; текст кнопки Apple HIG локализует системно, но плагин рисует свой text, так что надпись берётся из ARB, как и требует AC. Шрифт кнопки у плагина `.SF Pro Text` (inherit: false): глифы казахских букв (ә, қ, ң, ү) на iOS системный SF поддерживает, но это стоит глазами увидеть на устройстве с kk-локалью.
