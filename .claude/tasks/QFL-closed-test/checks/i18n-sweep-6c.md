# i18n-sweep, QFL-closed-test, этап 6c (иконка и заставка)

Механизм: Flutter gen-l10n, ARB в mobile/lib/l10n/arb/ (kk — шаблон с @-описаниями, ru, en).

## Находки

Нет.

## Что смотрел
- launch_screen.dart: оба Text берут строки из AppL10n (appTitle, launchTagline); других литералов на экране нет (CustomPaint без текста).
- app.dart: только подключение StartupGate, текста нет.
- ARB: launchTagline есть в kk (с @-описанием), ru, en. Ключ используется (launch_screen.dart:82). Сгенерированные app_l10n*.dart содержат геттер во всех трёх языках.
- arb_completeness_test.dart: исключение launchTagline (kk=ru) обосновано: «ФЭНТЕЗИ-ФУТБОЛ» в ru и kk совпадает, en отличается («FANTASY FOOTBALL»), комментарий в тесте есть.
- Нативные ресурсы: iOS LaunchScreen.storyboard — только imageView и цвет, ни label, ни строк. Android drawable (launch_background, splash_*, ic_launcher_*), values/colors.xml, values-v31/styles.xml — без текста и string-ресурсов; strings.xml в проекте нет.
- Дубликатов ключа с тем же текстом нет.

## Сводка по языкам
kk: +1 (launchTagline), ru: +1, en: +1. Недостающих нет.

## Осознанно не переводится
- android:label="QFL" в AndroidManifest.xml и CFBundleName/CFBundleDisplayName в Info.plist — бренд, этапом не менялся (вне диффа); при желании локализовать имя приложения — отдельная задача, сейчас бренд одинаков во всех локалях.
- «QFL» на заставке идёт через appTitle (бренд, во всех локалях одинаков).
- Нативная заставка (до старта Flutter) намеренно без текста: система не знает локали приложения, подпись показывает уже Flutter-экран.

Замечание (не находка): подпись набрана капсом прямо в строке ARB (описание в kk это фиксирует); для будущих языков капс придётся задавать вручную.
