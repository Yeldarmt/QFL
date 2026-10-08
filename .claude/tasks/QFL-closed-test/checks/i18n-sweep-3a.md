# i18n-sweep, QFL-closed-test, этап 3a (AC-3a.9)

Механизм: Flutter gen-l10n, ARB kk (шаблон) / ru / en в `mobile/lib/l10n/arb`, `AppL10n.of(context)`.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| 1 | Англоязычный литерал-фолбэк имени канала «Match events» (ARB-имя из Dart подменяется при `null`) | mobile/android/app/src/main/kotlin/kz/qfl/qfl/MainActivity.kt:17 | хардкод | убрать `?: "Match events"`; при отсутствии аргумента `result.error(...)` и канал не создавать (имя всегда шлёт Dart из `pushChannelMatchName`) |
| 2 | То же для «Fantasy» | mobile/android/app/src/main/kotlin/kz/qfl/qfl/MainActivity.kt:18 | хардкод | убрать `?: "Fantasy"`, как в п.1 (`pushChannelFantasyName`) |

Находки 1-2 малозначимы (Dart всегда шлёт оба аргумента, до экрана строка не дойдёт), но нарушают букву AC-3a.9: пользовательская строка вне ARB.

## Что проверено, замечаний нет
- ARB: все 4 ключа есть в kk, ru, en. Тексты сверены с «Копия» в STAGES.md посимвольно: timelineEmptyLiveBody (kk/ru/en) и pushChannelMatchName/FantasyName (kk «Матч оқиғалары»/«Фэнтези», ru «События матчей»/«Фэнтези», en «Match events»/«Fantasy») совпадают.
- matchLiveStatusLine: `"{minute}′ · {status}"` во всех трёх; плейсхолдеры (int, String) и description описаны в шаблоне kk. Склейки пунктуации в Dart нет: match_header.dart:33-37 вызывает `l10n.matchLiveStatusLine(minute, status.label(l10n))`; вне live — `status.label(l10n)`. Прежняя Wrap-склейка удалена.
- Полнота: kk +4, ru +4, en +4, недостающих нет. Исключения в `arb_completeness_test.dart` (matchLiveStatusLine, pushChannelFantasyName одинаковы в локалях) обоснованы; en/ru у matchLiveStatusLine совпадают с kk намеренно (минута и разделитель интернациональны).
- Динамических ключей, ручной плюрализации, форматирования без локали в диффе нет (`formatDayAndTime` получает `l10n.localeName`).
- match_screen.dart: `timelineEmptyLiveBody` / `timelineEmptyBody` выбираются явной веткой по `detail.isLive`.
- push_host.dart: имена каналов берутся из `AppL10n.of(context)` в `didChangeDependencies`, пересоздаются при смене локали.
- notification_channels.dart, push_navigation.dart, squad_field.dart: пользовательских строк нет.
- Дубликаты: новых ключей-двойников нет; `matchMinute` по-прежнему используется (match_card, match_timeline, match_lineups).

## Сводка по языкам
kk: +4 ключа, ru: +4, en: +4, расхождений нет.

## Осознанно не переводится
- Идентификаторы каналов `qfl_match`, `qfl_fantasy`, имя MethodChannel `kz.qfl.qfl/notification_channels`, метод `sync`.
- Символ `′` и разделитель `·` внутри ARB-сообщения.
- «Фэнтези» одинаково в kk и ru (заимствование).
- Комментарии в коде и манифесте.
